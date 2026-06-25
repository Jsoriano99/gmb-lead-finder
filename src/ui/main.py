"""Entry point for the GMB Leads Streamlit dashboard.

Run with::

    streamlit run src/ui/main.py

from the project root directory (``gmb-leads-tool/``).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is in Python path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import json

import pandas as pd
import streamlit as st

from src.scorer import classify_full
from src.export import results_to_dataframe
from src.parser import parse_apify_data
from src.rules.generic import GenericRules
from src.rules.immigration import ImmigrationRules
from src.ui.dashboard import (
    render_config,
    render_detail,
    render_filterable_table,
    render_summary,
)
from src.validator import validate_batch


# ═══════════════════════════════════════════════════════════════════════════════
# Cached pipeline helpers
# ═══════════════════════════════════════════════════════════════════════════════


@st.cache_data(show_spinner="Parseando JSON…")
def _cached_parse(file_bytes: bytes) -> list[dict]:
    """Parse uploaded bytes into raw dict list (cacheable)."""
    return json.loads(file_bytes)


@st.cache_data(show_spinner="Clasificando fichas…")
def _cached_classify(
    listings_tuple: tuple,
    rubric_name: str,
) -> list:
    """Classify listings — tuple for hashability, Pydantic for results."""
    listings = list(listings_tuple)
    rules = (
        ImmigrationRules()
        if rubric_name == "Inmigración"
        else GenericRules()
    )
    return [classify_full(l, rules) for l in listings]


# ═══════════════════════════════════════════════════════════════════════════════
# Layout helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _render_welcome() -> None:
    """Show welcome screen when no file is uploaded."""
    st.markdown(
        """
        ## 🏢 GMB Leads Tool

        Cargá un archivo **JSON exportado desde Apify Web Harvester**
        para clasificar fichas de Google My Business.

        ### ¿Cómo funciona?

        1. **Cargá** el JSON en la barra lateral
        2. **Seleccioná** el rubro (Inmigración o Genérico)
        3. **Revisá** el resumen, la tabla y los detalles
        4. **Exportá** los resultados en CSV o Excel

        ### Niveles de clasificación

        | Nivel | Significado |
        |-------|-------------|
        | 🔴 | **Descartado** — no pasó los filtros eliminatorios |
        | 🟡 | **Mejorable** — pasa filtros pero no alcanza el umbral de calidad |
        | 🟢 | **Optimizada** — supera el umbral, ficha de alta calidad |
        """
    )


def _render_sidebar_upload() -> tuple[str, bytes | None]:
    """Render sidebar uploader and rubric selector.

    Returns:
        Tuple of ``(rubric_name, None)`` when no file, or ``(rubric_name, file_bytes)``.
        ``rubric_name`` is always returned.
    """
    with st.sidebar:
        st.header("📂 Carga de datos")
        uploaded_file = st.file_uploader(
            "JSON de Apify",
            type=["json"],
            help="Arrastrá o seleccioná el archivo JSON exportado por Apify.",
        )

        st.header("⚙️ Configuración")
        rubric = st.selectbox(
            "Rubro",
            ["Inmigración", "Genérico"],
            key="sidebar_rubric",
        )

        if uploaded_file is not None:
            file_bytes = uploaded_file.read()
            return rubric, file_bytes

    return rubric, None


# ═══════════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════════


def main() -> None:
    """Streamlit entry point."""
    st.set_page_config(
        page_title="GMB Leads Tool",
        page_icon="🏢",
        layout="wide",
    )

    st.title("🏢 GMB Leads Tool")
    st.markdown("Clasifica fichas de Google My Business en 🔴🟡🟢")

    rubric, file_bytes = _render_sidebar_upload()

    if file_bytes is None:
        _render_welcome()
        return

    # ── Parse ────────────────────────────────────────────────────────────────
    try:
        raw_data = _cached_parse(file_bytes)
    except json.JSONDecodeError:
        st.error("❌ El archivo no es un JSON válido. Verificá el formato.")
        return

    try:
        listings = parse_apify_data(raw_data)
    except (TypeError, ValueError) as exc:
        st.error(f"❌ Error al parsear los datos: {exc}")
        return

    # ── Validate ─────────────────────────────────────────────────────────────
    valid_listings, report = validate_batch(listings)

    if report["invalid"] > 0:
        st.warning(
            f"⚠️ {report['invalid']} de {report['total']} fichas fueron "
            f"rechazadas en la validación (datos incompletos o inválidos)."
        )
        with st.expander("Ver detalle de rechazos"):
            for err in report["errors"]:
                issues = ", ".join(err["issues"])
                st.markdown(f"- **#{err['index']}** «{err['title']}»: {issues}")

    if not valid_listings:
        st.error("❌ Ninguna ficha pasó la validación. Revisá el archivo de entrada.")
        return

    # ── Classify ─────────────────────────────────────────────────────────────
    listings_tuple = tuple(valid_listings)  # hashable for cache
    results = _cached_classify(listings_tuple, rubric)

    # ── Build DataFrame ──────────────────────────────────────────────────────
    df = results_to_dataframe(valid_listings, results)

    # ── Tabs ─────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs(
        ["📊 Resumen", "📋 Tabla", "🔍 Detalle", "📥 Exportar"]
    )

    with tab1:
        st.markdown("### Resumen de clasificación")
        render_summary(df)

        # Quick stats
        st.markdown("---")
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.metric("Fichas válidas", len(valid_listings))
        with col_b:
            avg_reviews = df["Review Count"].mean() if not df.empty else 0.0
            st.metric("Promedio de reviews", f"{avg_reviews:.1f}")
        with col_c:
            avg_rating = df["Review Rating"].mean() if not df.empty else 0.0
            st.metric("Rating promedio", f"{avg_rating:.1f} ⭐")

    with tab2:
        st.markdown("### Tabla de fichas clasificadas")
        filtered_df = render_filterable_table(df)

    with tab3:
        st.markdown("### Detalle de ficha")

        if filtered_df.empty:
            st.info("Seleccioná fichas en la pestaña **Tabla** para ver el detalle.")
        else:
            titles = filtered_df["Title"].tolist()
            selected_title = st.selectbox(
                "Seleccionar ficha",
                titles,
                key="detail_selector",
            )

            if selected_title:
                # Find the original index in the full dataset
                match_mask = df["Title"] == selected_title
                if match_mask.any():
                    original_idx = int(match_mask.idxmax())
                    render_detail(valid_listings[original_idx], results[original_idx])

    with tab4:
        st.markdown("### Exportar resultados")

        col_x, col_y = st.columns(2)

        with col_x:
            csv_data = filtered_df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 Descargar CSV",
                data=csv_data,
                file_name="gmb-leads-clasificados.csv",
                mime="text/csv",
                use_container_width=True,
            )

        with col_y:
            from io import BytesIO

            # Write Excel to buffer
            excel_buffer = BytesIO()
            with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                filtered_df.to_excel(writer, index=False, sheet_name="Leads")

            # Apply formatting via export helper (re-opens the file)
            # For streamlit we apply basic formatting inline
            from openpyxl import load_workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

            excel_buffer.seek(0)
            wb = load_workbook(excel_buffer)
            ws = wb["Leads"]

            header_font = Font(bold=True)
            header_fill = PatternFill(
                start_color="D9D9D9", end_color="D9D9D9", fill_type="solid"
            )
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )
            green_fill = PatternFill(
                start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"
            )
            yellow_fill = PatternFill(
                start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"
            )
            red_fill = PatternFill(
                start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"
            )

            for col_idx in range(1, len(filtered_df.columns) + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.border = thin_border
                cell.alignment = Alignment(horizontal="center")

            # Color code Classification column
            classification_col = None
            for col_idx, col_name in enumerate(filtered_df.columns, start=1):
                if col_name == "Classification":
                    classification_col = col_idx
                # Auto-width
                max_len = len(str(col_name))
                for row_idx in range(2, len(filtered_df) + 2):
                    cv = ws.cell(row=row_idx, column=col_idx).value
                    if cv is not None:
                        max_len = max(max_len, len(str(cv)))
                ws.column_dimensions[
                    ws.cell(row=1, column=col_idx).column_letter
                ].width = min(max_len + 2, 50)

            if classification_col is not None:
                for row_idx in range(2, len(filtered_df) + 2):
                    cell = ws.cell(row=row_idx, column=classification_col)
                    val = str(cell.value) if cell.value is not None else ""
                    if "🟢" in val:
                        cell.fill = green_fill
                    elif "🟡" in val:
                        cell.fill = yellow_fill
                    elif "🔴" in val:
                        cell.fill = red_fill

            # Borders for data cells
            for row_idx in range(2, len(filtered_df) + 2):
                for col_idx in range(1, len(filtered_df.columns) + 1):
                    ws.cell(row=row_idx, column=col_idx).border = thin_border

            excel_buffer_final = BytesIO()
            wb.save(excel_buffer_final)
            excel_bytes = excel_buffer_final.getvalue()

            st.download_button(
                label="📥 Descargar Excel",
                data=excel_bytes,
                file_name="gmb-leads-clasificados.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        # Also show a config section in the export tab for convenience
        st.markdown("---")
        with st.expander("⚙️ Ajustes de clasificación"):
            config = render_config()
            st.json(config)


if __name__ == "__main__":
    main()
