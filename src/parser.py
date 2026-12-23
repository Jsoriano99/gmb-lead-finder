"""Apify Web Harvester JSON parser for GMB listings.

Convierte exportaciones JSON de Apify (Google My Business Web Harvester)
en modelos Pydantic `GmbListing`. Maneja campos nulos, normalización de
`categories`, y camelCase/snake_case indistintamente.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .models import GmbListing

logger = logging.getLogger(__name__)


# ── Public API ─────────────────────────────────────────────────────────────────


def parse_apify_json(filepath: str | Path) -> list[GmbListing]:
    """Carga un archivo JSON de Apify y lo convierte a lista de GmbListing.

    Args:
        filepath: Ruta al archivo JSON exportado por Apify Web Harvester.

    Returns:
        Lista de `GmbListing` validados. Los registros que no pasan
        validación Pydantic se omiten (con warning).

    Raises:
        FileNotFoundError: Si el archivo no existe.
        json.JSONDecodeError: Si el archivo no es JSON válido.
        ValueError: Si *ningún* registro del archivo es válido.
    """
    path = Path(filepath)

    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")

    with open(path, encoding="utf-8") as fh:
        raw_data: list[dict[str, Any]] = json.load(fh)

    return parse_apify_data(raw_data)


def parse_apify_data(data: list[dict[str, Any]]) -> list[GmbListing]:
    """Convierte una lista de dicts (Apify JSON ya cargado) a lista de GmbListing.

    Args:
        data: Lista de diccionarios crudos, uno por ficha GMB.

    Returns:
        Lista de `GmbListing` validados. Los registros que no pasan
        validación Pydantic se omiten (con warning).

    Raises:
        ValueError: Si *ningún* registro del input es válido.
    """
    if not isinstance(data, list):
        raise TypeError(f"Se esperaba una lista de dicts, se recibió {type(data).__name__}")

    listings: list[GmbListing] = []
    skipped = 0

    for idx, raw in enumerate(data):
        try:
            record = _build_clean_record(raw)
            listing = GmbListing.model_validate(record)
            listings.append(listing)
        except Exception:
            title_preview = str(raw.get("title", ""))[:40] if isinstance(raw, dict) else "—"
            logger.warning(
                "Registro #%d omitido — no pasó validación Pydantic (title=%r)",
                idx,
                title_preview,
            )
            skipped += 1

    if not listings:
        raise ValueError(
            f"Ninguno de los {len(data)} registros pasó la validación. "
            f"Comprueba que el JSON sea una exportación de Apify Web Harvester."
        )

    logger.info("Parse completado: %d válidos, %d omitidos.", len(listings), skipped)
    return listings


# ── Internal helpers ───────────────────────────────────────────────────────────


def _build_clean_record(raw: dict[str, Any]) -> dict[str, Any]:
    """Construye un dict limpio a partir de un registro crudo de Apify.

    Normaliza campos (str → list para categories, null → defaults para
    numéricos), maneja alias de nombres (ej. ``website`` → ``web_site``)
    y descarta claves que no pertenecen al modelo.
    """
    record: dict[str, Any] = {}

    # ── title (requerido) ──────────────────────────────────────────────────
    record["title"] = raw.get("title")

    # ── category (requerido, acepta alias "categoryName" de Compass) ───────
    record["category"] = raw.get("category") or raw.get("categoryName") or ""

    # ── categories → normalizar a list ─────────────────────────────────────
    cats = raw.get("categories")
    if cats is None:
        cats = []
    elif isinstance(cats, str):
        cats = [cats] if cats.strip() else []
    elif not isinstance(cats, list):
        cats = []
    record["categories"] = cats

    # ── is_claimed (null → False) ──────────────────────────────────────────
    record["is_claimed"] = raw.get("is_claimed") or False

    # ── web_site (acepta alias "website") ──────────────────────────────────
    ws = raw.get("web_site") or raw.get("website")
    record["web_site"] = ws if ws else None

    # ── phone ──────────────────────────────────────────────────────────────
    record["phone"] = raw.get("phone")

    # ── address simple ─────────────────────────────────────────────────────
    record["address"] = raw.get("address")

    # ── complete_address (objeto anidado o campos sueltos de Compass) ──────
    ca = raw.get("complete_address")
    if ca is None:
        # Actor Compass: street/city/state vienen como keys de primer nivel
        ca_parts: dict[str, str] = {}
        for field in ("street", "city", "state"):
            val = raw.get(field)
            if val:
                ca_parts[field] = str(val)
        ca = ca_parts if ca_parts else None
    record["complete_address"] = ca

    # ── review_count (null → 0, acepta alias "reviewsCount" de Compass) ───
    rc = raw.get("review_count") or raw.get("reviewsCount")
    if rc is not None:
        try:
            record["review_count"] = int(rc)
        except (ValueError, TypeError):
            record["review_count"] = 0
    else:
        record["review_count"] = 0

    # ── review_rating (null → 0.0, acepta alias "rating" y "totalScore") ───
    rr = raw.get("review_rating") or raw.get("rating") or raw.get("totalScore")
    if rr is not None:
        try:
            record["review_rating"] = float(rr)
        except (ValueError, TypeError):
            record["review_rating"] = 0.0
    else:
        record["review_rating"] = 0.0

    # ── reviews_per_rating ─────────────────────────────────────────────────
    record["reviews_per_rating"] = raw.get("reviews_per_rating")

    # ── owner_response_stats (puede ser null si enableEmails=false) ────────
    record["owner_response_stats"] = raw.get("owner_response_stats")

    # ── images (ausente → []) ──────────────────────────────────────────────
    imgs = raw.get("images")
    record["images"] = imgs if imgs else []

    # ── open_hours ─────────────────────────────────────────────────────────
    record["open_hours"] = raw.get("open_hours")

    # ── status ─────────────────────────────────────────────────────────────
    record["status"] = raw.get("status")

    # ── description ────────────────────────────────────────────────────────
    record["description"] = raw.get("description")

    # ── price_range ────────────────────────────────────────────────────────
    record["price_range"] = raw.get("price_range")

    # ── link ───────────────────────────────────────────────────────────────
    record["link"] = raw.get("link")

    # ── place_id ───────────────────────────────────────────────────────────
    record["place_id"] = raw.get("place_id")

    # ── latitude / longitude ───────────────────────────────────────────────
    record["latitude"] = raw.get("latitude")
    record["longitude"] = raw.get("longitude")

    # ── timezone ───────────────────────────────────────────────────────────
    record["timezone"] = raw.get("timezone")

    # ── is_recently_opened ─────────────────────────────────────────────────
    record["is_recently_opened"] = raw.get("is_recently_opened")

    # ── digital_presence (puede ser null si enableEmails=false) ────────────
    record["digital_presence"] = raw.get("digital_presence")

    # ── website_tech (puede ser null si enableEmails=false) ────────────────
    record["website_tech"] = raw.get("website_tech")

    # ── social_media ───────────────────────────────────────────────────────
    record["social_media"] = raw.get("social_media")

    # ── emails ─────────────────────────────────────────────────────────────
    record["emails"] = raw.get("emails")

    # ── lead_score ─────────────────────────────────────────────────────────
    record["lead_score"] = raw.get("lead_score")

    # ── review_keywords ────────────────────────────────────────────────────
    record["review_keywords"] = raw.get("review_keywords")

    return record
