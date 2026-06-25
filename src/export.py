"""Exportación de resultados de clasificación a CSV y Excel.

Genera DataFrames combinando listings y sus clasificaciones, y exporta
a formatos CSV y Excel con columnas pensadas para revisión humana / ventas.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from .models import ClassificationResult, ClassificationScore, FilterResult, GmbListing

logger = logging.getLogger(__name__)


# ── Constants ─────────────────────────────────────────────────────────────────

_EXPORT_COLUMNS = [
    "Title",
    "Category",
    "Categories",
    "Claimed",
    "Review Rating",
    "Review Count",
    "Classification",
    "Score",
    "Filter Failures",
    "Score Breakdown",
    "Website",
    "Phone",
    "Address",
    "Lead Score",
]


# ── Public API ─────────────────────────────────────────────────────────────────


def results_to_dataframe(
    listings: list[GmbListing],
    results: list[ClassificationResult],
) -> pd.DataFrame:
    """Combina listados y resultados de clasificación en un DataFrame para export.

    Args:
        listings: Lista de ``GmbListing`` (salida del parser).
        results: Lista de ``ClassificationResult`` (salida del clasificador),
                 en el mismo orden que ``listings``.

    Returns:
        DataFrame con las columnas definidas en ``_EXPORT_COLUMNS``, listo
        para exportar a CSV o Excel.

    Raises:
        ValueError: Si ``listings`` y ``results`` tienen distinta longitud.
    """
    if len(listings) != len(results):
        raise ValueError(
            f"listings ({len(listings)}) y results ({len(results)}) "
            f"deben tener la misma longitud"
        )

    rows: list[dict[str, object]] = []

    for listing, result in zip(listings, results):
        row = _build_export_row(listing, result)
        rows.append(row)

    df = pd.DataFrame(rows, columns=_EXPORT_COLUMNS)
    logger.info("DataFrame generado: %d filas × %d columnas", len(df), len(df.columns))
    return df


def export_csv(df: pd.DataFrame, filepath: str | Path) -> str:
    """Exporta un DataFrame a CSV.

    Args:
        df: DataFrame a exportar (típicamente salida de ``results_to_dataframe``).
        filepath: Ruta de destino. Si los directorios padres no existen se crean.

    Returns:
        Ruta absoluta del archivo generado.
    """
    path = Path(filepath).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info("CSV exportado: %s (%d filas)", path, len(df))
    return str(path)


def export_excel(df: pd.DataFrame, filepath: str | Path) -> str:
    """Exporta un DataFrame a Excel con formato condicional y columnas auto-ajustadas.

    Aplica:
    - Auto-ancho de columnas (basado en el contenido más largo).
    - Encabezados en negrita con fondo gris claro.
    - La columna ``Classification`` coloreada: verde para 🟢, amarillo para 🟡, rojo para 🔴.

    Args:
        df: DataFrame a exportar.
        filepath: Ruta de destino. Si los directorios padres no existen se crean.

    Returns:
        Ruta absoluta del archivo generado.
    """
    path = Path(filepath).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    # ── Escribir datos crudos ────────────────────────────────────────────────
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Leads")

    # ── Re-abrir con openpyxl para aplicar formatos ────────────────────────
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = load_workbook(path)
    ws = wb["Leads"]

    # Estilos
    header_font = Font(bold=True)
    header_fill = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )
    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    yellow_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

    # Aplicar estilos de encabezados
    for col_idx in range(1, len(df.columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center")

    # Auto-ajustar ancho de columnas
    for col_idx, col_name in enumerate(df.columns, start=1):
        max_len = len(str(col_name))
        for row_idx in range(2, len(df) + 2):
            cell_val = ws.cell(row=row_idx, column=col_idx).value
            if cell_val is not None:
                max_len = max(max_len, len(str(cell_val)))
        # Cap razonable
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(max_len + 2, 50)

    # Colorear columna Classification — se busca por nombre para ser robusto
    classification_col_idx: Optional[int] = None
    for col_idx, col_name in enumerate(df.columns, start=1):
        if col_name == "Classification":
            classification_col_idx = col_idx
            break

    if classification_col_idx is not None:
        for row_idx in range(2, len(df) + 2):
            cell = ws.cell(row=row_idx, column=classification_col_idx)
            val = str(cell.value) if cell.value is not None else ""
            if "🟢" in val:
                cell.fill = green_fill
            elif "🟡" in val:
                cell.fill = yellow_fill
            elif "🔴" in val:
                cell.fill = red_fill

    # Aplicar bordes a todas las celdas de datos
    for row_idx in range(2, len(df) + 2):
        for col_idx in range(1, len(df.columns) + 1):
            ws.cell(row=row_idx, column=col_idx).border = thin_border

    wb.save(path)
    logger.info("Excel exportado: %s (%d filas)", path, len(df))
    return str(path)


def generate_filename(prefix: str = "gmb-leads", ext: str = "csv") -> str:
    """Genera un nombre de archivo con timestamp UTC.

    Args:
        prefix: Prefijo del nombre (default ``"gmb-leads"``).
        ext: Extensión del archivo, sin punto (default ``"csv"``).

    Returns:
        Nombre con formato ``{prefix}-{YYYYMMDD_HHMMSS}.{ext}``, ej.
        ``gmb-leads-20260624_153000.csv``.
    """
    timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{prefix}-{timestamp}.{ext}"


# ── Internal helpers ───────────────────────────────────────────────────────────


def _build_export_row(
    listing: GmbListing,
    result: ClassificationResult,
) -> dict[str, object]:
    """Construye una fila (dict) a partir de un listing y su clasificación.

    Args:
        listing: La ficha GMB.
        result: Su resultado de clasificación.

    Returns:
        Diccionario con las claves de ``_EXPORT_COLUMNS``.
    """
    # ── Datos del listing ──────────────────────────────────────────────────
    categories_joined = ", ".join(listing.categories) if listing.categories else ""

    # ── Clasificación ──────────────────────────────────────────────────────
    level = result.level

    # Score — N/A para 🔴
    if result.score is not None:
        score_str: str = f"{result.score.total:.0f}"
    else:
        score_str = "N/A"

    # Filter failures — nombres de filtros que NO pasaron
    filter_failures = _format_filter_failures(result.filter_results)

    # Score breakdown — solo para 🟡 y 🟢 (tienen score)
    score_breakdown = _format_score_breakdown(result.score)

    return {
        "Title": listing.title,
        "Category": listing.category,
        "Categories": categories_joined,
        "Claimed": listing.is_claimed,
        "Review Rating": listing.review_rating,
        "Review Count": listing.review_count,
        "Classification": level,
        "Score": score_str,
        "Filter Failures": filter_failures,
        "Score Breakdown": score_breakdown,
        "Website": listing.web_site or "",
        "Phone": listing.phone or "",
        "Address": listing.address or "",
        "Lead Score": listing.lead_score if listing.lead_score is not None else "",
    }


def _format_filter_failures(filter_results: list[FilterResult]) -> str:
    """Formatea los filtros que NO pasaron como string legible.

    Args:
        filter_results: Lista de resultados de filtros N1.

    Returns:
        String con los nombres de filtros fallidos separados por ``" | "``,
        o cadena vacía si todos pasaron o no hay resultados.
    """
    failed = [f.name for f in filter_results if not f.passed]
    if not failed:
        return ""
    return " | ".join(failed)


def _format_score_breakdown(score: Optional[ClassificationScore]) -> str:
    """Formatea el breakdown de scoring N2 como string.

    Args:
        score: El ``ClassificationScore`` del listing, o ``None`` para 🔴.

    Returns:
        String del tipo ``"reviews:18, response_rate:15, photos:10"``,
        o cadena vacía si ``score`` es ``None`` (🔴).
    """
    if score is None:
        return ""

    parts = [f"{criterion}:{points:.0f}" for criterion, points in score.breakdown.items()]
    return ", ".join(parts)
