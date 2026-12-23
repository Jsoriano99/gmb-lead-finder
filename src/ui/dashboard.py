"""Streamlit UI components for the GMB Leads dashboard.

Every function is pure — it receives what it needs as arguments and
avoids hidden state dependencies. Designed for `streamlit run src/ui/main.py`.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

import src.config as cfg

# ── Colour constants ────────────────────────────────────────────────────────────

_COLOR_RED = "#ffcccc"
_COLOR_YELLOW = "#fff3cd"
_COLOR_GREEN = "#d4edda"
_COLOR_RED_DARK = "#e74c3c"
_COLOR_YELLOW_DARK = "#f1c40f"
_COLOR_GREEN_DARK = "#27ae60"
_COLOR_GREY = "#f0f0f0"


# ── Helper ─────────────────────────────────────────────────────────────────────


def _colored_metric_card(emoji: str, value: int, label: str, bg_color: str) -> None:
    """Render a single coloured HTML metric card."""
    st.markdown(
        f"""
        <div style="
            background-color:{bg_color};
            padding: 16px 12px;
            border-radius: 12px;
            text-align: center;
            margin: 4px 0;
        ">
            <div style="font-size: 2rem;">{emoji}</div>
            <div style="font-size: 2.2rem; font-weight: 700; color: #222;">{value}</div>
            <div style="font-size: 0.8rem; color: #555; margin-top: 4px;">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Public components
# ═══════════════════════════════════════════════════════════════════════════════


def render_summary(df: pd.DataFrame) -> None:
    """Tarjetas con conteos 🔴🟡🟢 + gráfico de torta.

    Args:
        df: DataFrame con columna ``Classification`` (🔴/🟡/🟢).
    """
    if "Classification" not in df.columns:
        st.warning("No hay columna 'Classification' en el DataFrame.")
        return

    red_count = int((df["Classification"] == "🔴").sum())
    yellow_count = int((df["Classification"] == "🟡").sum())
    green_count = int((df["Classification"] == "🟢").sum())
    total = len(df)

    # ── Metric cards ────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        _colored_metric_card("🔴", red_count, "Descartados", _COLOR_RED)
    with col2:
        _colored_metric_card("🟡", yellow_count, "Mejorables", _COLOR_YELLOW)
    with col3:
        _colored_metric_card("🟢", green_count, "Optimizadas", _COLOR_GREEN)
    with col4:
        _colored_metric_card("📋", total, "Total", _COLOR_GREY)

    if total == 0:
        st.info("No hay fichas para mostrar.")
        return

    # ── Pie chart ───────────────────────────────────────────────────────────
    pie_df = pd.DataFrame(
        {
            "Nivel": ["🔴 Descartado", "🟡 Mejorable", "🟢 Optimizada"],
            "Cantidad": [red_count, yellow_count, green_count],
        }
    ).query("Cantidad > 0")

    if pie_df.empty:
        return

    fig = px.pie(
        pie_df,
        values="Cantidad",
        names="Nivel",
        color="Nivel",
        color_discrete_map={
            "🔴 Descartado": _COLOR_RED_DARK,
            "🟡 Mejorable": _COLOR_YELLOW_DARK,
            "🟢 Optimizada": _COLOR_GREEN_DARK,
        },
        title="Distribución de clasificación",
    )
    fig.update_traces(textinfo="label+percent", textfont_size=13)
    fig.update_layout(margin=dict(t=40, b=0, l=0, r=0), height=380)
    st.plotly_chart(fig, use_container_width=True)


def render_filterable_table(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla filtrable con ``st.dataframe``, filtros de búsqueda y color coding.

    Args:
        df: DataFrame con columnas ``Title``, ``Category``, ``Claimed``,
            ``Review Count``, ``Review Rating``, ``Classification``, ``Score``.

    Returns:
        El DataFrame filtrado, para usar en export o vista de detalle.
    """
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔍 Filtros de tabla")

    # ── Filtro de texto ─────────────────────────────────────────────────────
    search = st.sidebar.text_input(
        "Buscar por título",
        placeholder="Escribe para filtrar…",
        key="table_search",
    )

    # ── Filtro por clasificación ────────────────────────────────────────────
    level_filter = st.sidebar.selectbox(
        "Clasificación",
        ["Todas", "🔴", "🟡", "🟢"],
        key="table_level",
    )

    # ── Filtro por rango de reviews ─────────────────────────────────────────
    min_val = int(df["Review Count"].min()) if not df.empty else 0
    max_val = max(int(df["Review Count"].max()), 1) if not df.empty else 100
    review_range = st.sidebar.slider(
        "Rango de reviews",
        min_value=min_val,
        max_value=max_val,
        value=(min_val, max_val),
        key="table_review_range",
    )

    # ── Apply filters ───────────────────────────────────────────────────────
    filtered = df.copy()

    if search:
        mask = filtered["Title"].str.contains(search, case=False, na=False)
        filtered = filtered.loc[mask]

    if level_filter != "Todas":
        filtered = filtered.loc[filtered["Classification"] == level_filter]

    filtered = filtered.loc[
        (filtered["Review Count"] >= review_range[0])
        & (filtered["Review Count"] <= review_range[1])
    ]

    # ── Colour legend ───────────────────────────────────────────────────────
    st.sidebar.markdown(
        "<span style='color:#e74c3c;'>🔴</span> Descartado  &nbsp;"
        "<span style='color:#f1c40f;'>🟡</span> Mejorable  &nbsp;"
        "<span style='color:#27ae60;'>🟢</span> Optimizada",
        unsafe_allow_html=True,
    )

    # ── Display table ───────────────────────────────────────────────────────
    st.dataframe(
        filtered,
        column_config={
            "Title": st.column_config.TextColumn("Title", width="large"),
            "Category": st.column_config.TextColumn("Category", width="medium"),
            "Claimed": st.column_config.CheckboxColumn("Claimed", width="small"),
            "Review Rating": st.column_config.NumberColumn(
                "Rating", format="%.1f ⭐", width="small"
            ),
            "Review Count": st.column_config.NumberColumn(
                "Reviews", width="small"
            ),
            "Classification": st.column_config.TextColumn(
                "Classification", width="small"
            ),
            "Score": st.column_config.TextColumn("Score", width="small"),
        },
        use_container_width=True,
        hide_index=True,
        height=450,
    )

    st.caption(f"Mostrando {len(filtered)} de {len(df)} fichas")
    return filtered


def render_detail(listing, result) -> None:
    """Vista de detalle: datos GMB + desglose de clasificación.

    Args:
        listing: Instancia de ``GmbListing`` (Pydantic) o dict equivalente.
        result: Instancia de ``ClassificationResult`` (Pydantic) o dict.
    """
    col_left, col_right = st.columns(2, gap="large")

    # ── Left: GMB data ──────────────────────────────────────────────────────
    with col_left:
        st.subheader("📋 Datos de la ficha")

        title = _get(listing, "title")
        st.markdown(f"**Título:** {title or 'N/A'}")

        category = _get(listing, "category")
        st.markdown(f"**Categoría:** {category or 'N/A'}")

        is_claimed = _get(listing, "is_claimed")
        st.markdown(f"**Reclamado:** {'✅' if is_claimed else '❌'}")

        review_count = _get(listing, "review_count", 0)
        review_rating = _get(listing, "review_rating", 0.0)
        st.markdown(f"**Reviews:** {review_count}")
        st.markdown(f"**Rating:** {review_rating:.1f} ⭐")

        website = _get(listing, "web_site")
        st.markdown(f"**Web:** {website if website else '—'}")

        phone = _get(listing, "phone")
        st.markdown(f"**Teléfono:** {phone if phone else '—'}")

        address = _get(listing, "address")
        if address:
            st.markdown(f"**Dirección:** {address}")

        place_id = _get(listing, "place_id")
        if place_id:
            st.caption(f"Place ID: `{place_id}`")

    # ── Right: classification result ────────────────────────────────────────
    with col_right:
        st.subheader("🏷️ Clasificación")

        level = _get(result, "level", "")

        if level == "🔴":
            st.error("🔴 DESCARTADO — No pasó los filtros eliminatorios")
        elif level == "🟢":
            st.success("🟢 OPTIMIZADA — Supera el umbral de calidad")
        elif level == "🟡":
            st.warning("🟡 MEJORABLE — Pasa filtros pero no alcanza el umbral")
        else:
            st.info("Sin clasificar")

        # ── Failed filters ───────────────────────────────────────────────
        filter_results = _get(result, "filter_results", [])
        failed = [f for f in filter_results if not _get(f, "passed", True)]
        passed = [f for f in filter_results if _get(f, "passed", False)]

        if failed:
            st.markdown("#### ❌ Filtros fallados")
            for f in failed:
                name = _get(f, "name", "???")
                desc = _get(f, "description", "")
                st.markdown(f"- **{name}**: {desc}")

        if passed:
            with st.expander(f"✅ {len(passed)} filtros superados"):
                for f in passed:
                    name = _get(f, "name", "???")
                    desc = _get(f, "description", "")
                    st.markdown(f"- {name}: {desc}")

        # ── Score breakdown (only for 🟡 / 🟢) ───────────────────────────
        score = _get(result, "score")
        if score is not None:
            total = _get(score, "total", 0.0)
            st.markdown(f"#### 📊 Score: {total:.0f} / 100")
            st.progress(min(total / 100.0, 1.0))

            breakdown = _get(score, "breakdown", {})
            if breakdown:
                st.markdown("**Desglose por criterio:**")
                for criterion, points in sorted(
                    breakdown.items(), key=lambda x: x[1], reverse=True
                ):
                    criterion_max = _criterion_max(criterion)
                    pct = (
                        min(points / criterion_max, 1.0)
                        if criterion_max > 0
                        else 0.0
                    )
                    st.progress(
                        pct,
                        text=f"{criterion}: {points:.0f} pts",
                    )
        else:
            st.caption("Sin score — no pasó los filtros N1.")


# ── Internal helpers ───────────────────────────────────────────────────────────


def _get(obj, attr: str, default: Any = None) -> Any:
    """Safe attribute/dict access for Pydantic models and plain dicts."""
    try:
        if isinstance(obj, dict):
            return obj.get(attr, default)
        return getattr(obj, attr, default)
    except Exception:
        return default


def _criterion_max(name: str) -> float:
    """Approximate max points for a given criterion label."""
    mapping = {
        "reviews": float(cfg.WEIGHT_REVIEWS),
        "response_rate": float(cfg.WEIGHT_RESPONSE_RATE),
        "photos": float(cfg.WEIGHT_PHOTOS),
        "schema": float(cfg.WEIGHT_SCHEMA),
        "address": float(cfg.WEIGHT_ADDRESS),
        "cms_analytics": float(cfg.WEIGHT_CMS_ANALYTICS),
        "social": float(cfg.WEIGHT_SOCIAL),
    }
    return mapping.get(name, 25.0)
