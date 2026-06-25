"""Validación de datos de entrada para listings GMB.

Funciones de utilidad que verifican la integridad de cada `GmbListing`
después del parseo. Pensado para correr como paso previo a la clasificación,
no para reemplazar la validación de Pydantic (que ya ocurre en el parser).
"""

from __future__ import annotations

import logging
from typing import Any

from .models import GmbListing

logger = logging.getLogger(__name__)


# ── Public API ─────────────────────────────────────────────────────────────────


def validate_listing(listing: GmbListing) -> tuple[bool, list[str]]:
    """Valida un listing individual contra reglas de negocio.

    Las validaciones van *más allá* del schema de Pydantic — chequean
    reglas semánticas que Pydantic no puede expresar con anotaciones.

    Args:
        listing: Una instancia de `GmbListing` ya parseada.

    Returns:
        Tupla ``(is_valid, errors)`` donde ``errors`` es una lista de
        mensajes descriptivos (vacía si ``is_valid=True``).
    """
    errors: list[str] = []

    # 1. title no puede ser vacío
    if not listing.title or not listing.title.strip():
        errors.append("title está vacío o solo contiene espacios")

    # 2. category no puede ser vacío
    if not listing.category or not listing.category.strip():
        errors.append("category está vacío o solo contiene espacios")

    # 3. review_rating debe estar entre 0 y 5 (si se proporcionó)
    if listing.review_rating < 0.0 or listing.review_rating > 5.0:
        errors.append(
            f"review_rating fuera de rango [0, 5]: {listing.review_rating}"
        )

    # 4. review_count no puede ser negativo
    if listing.review_count < 0:
        errors.append(
            f"review_count negativo: {listing.review_count}"
        )

    return (len(errors) == 0, errors)


def validate_batch(listings: list[GmbListing]) -> tuple[list[GmbListing], dict[str, Any]]:
    """Valida un batch de listings y retorna solo los válidos junto con un reporte.

    Args:
        listings: Lista de `GmbListing` a validar.

    Returns:
        Tupla ``(valid_listings, report)`` donde ``report`` es un
        diccionario con la forma::

            {
                "total": int,
                "valid": int,
                "invalid": int,
                "errors": [
                    {"index": int, "title": str, "issues": [str, ...]},
                    ...
                ],
            }
    """
    valid: list[GmbListing] = []
    error_details: list[dict[str, Any]] = []

    for idx, listing in enumerate(listings):
        is_valid, issues = validate_listing(listing)
        if is_valid:
            valid.append(listing)
        else:
            error_details.append({
                "index": idx,
                "title": listing.title or "(sin título)",
                "issues": issues,
            })
            logger.warning(
                "Listing #%d («%s») rechazado en validación: %s",
                idx,
                listing.title or "?",
                "; ".join(issues),
            )

    total = len(listings)
    valid_count = len(valid)
    invalid_count = total - valid_count

    logger.info(
        "Validación batch: %d/%d válidos, %d rechazados.",
        valid_count,
        total,
        invalid_count,
    )

    report: dict[str, Any] = {
        "total": total,
        "valid": valid_count,
        "invalid": invalid_count,
        "errors": error_details,
    }

    return valid, report


def get_field_defaults() -> dict[str, Any]:
    """Retorna defaults para campos opcionales que Apify puede omitir.

    Útil para documentación y para pre-popular valores antes del parseo.
    Los valores reflejan lo que el parser ya aplica automáticamente.

    Returns:
        Diccionario con los defaults que aplica el parser::

            {
                "is_claimed": False,
                "web_site": None,
                "review_count": 0,
                "review_rating": 0.0,
                "images": [],
                "categories": [],
            }
    """
    return {
        "is_claimed": False,
        "web_site": None,
        "review_count": 0,
        "review_rating": 0.0,
        "images": [],
        "categories": [],
    }
