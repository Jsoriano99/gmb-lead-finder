"""Reglas de clasificación para abogados de extranjería.

Filtros N1 específicos del rubro (categorías, keywords en título)
más los filtros genéricos de calidad de ficha.
"""

from __future__ import annotations

from src.models import GmbListing
from src.rules.base import (
    RubricRule,
    ScoringCriterion,
    RubricRules,
    check_is_claimed,
    check_has_schema_or_noweb,
    calc_reviews,
    calc_response_rate,
    calc_photos,
    calc_schema,
    calc_address,
    calc_cms_analytics,
    calc_social,
)
import src.config as cfg


# ── Immigration-specific N1 helpers ────────────────────────────────────────────


def _check_categories(listing: GmbListing) -> bool:
    """Verifica que al menos una categoría contenga un keyword esperado.

    Comparación case-insensitive: cada categoría del listing se normaliza
    a minúsculas y se busca si contiene alguno de los keywords de
    ``IMMIGRATION_EXPECTED_CATEGORIES``.
    """
    if not listing.categories:
        return False
    cats_lower = [c.lower() for c in listing.categories]
    return any(
        kw.lower() in cat
        for cat in cats_lower
        for kw in cfg.IMMIGRATION_EXPECTED_CATEGORIES
    )


def _check_title_keyword(listing: GmbListing) -> bool:
    """Verifica que el título contenga al menos un keyword de inmigración.

    Fuzzy matching: se normaliza todo a minúsculas y se usa ``in``
    para detectar el keyword como subcadena del título.
    """
    title_lower = listing.title.lower()
    return any(
        kw.lower() in title_lower
        for kw in cfg.IMMIGRATION_TITLE_KEYWORDS
    )


# ── Rubric implementation ──────────────────────────────────────────────────────


class ImmigrationRules(RubricRules):
    """Reglas de clasificación para el rubro inmigración.

    N1 — 4 filtros eliminatorios:
        1. ``categories_match`` — la ficha pertenece a una categoría de inmigración.
        2. ``title_keyword`` — el título contiene palabras clave del rubro.
        3. ``is_claimed`` — la ficha está reclamada.
        4. ``has_schema_or_noweb`` — tiene schema en la web o no tiene web.

    N2 — 7 criterios acumulativos (0-100 pts).
    """

    @property
    def rubric_name(self) -> str:
        return "inmigración"

    @property
    def level1_filters(self) -> list[RubricRule]:
        return [
            RubricRule(
                name="categories_match",
                description="Al menos una categoría coincide con las esperadas para inmigración",
                check=_check_categories,
            ),
            RubricRule(
                name="title_keyword",
                description="El título contiene al menos un keyword de inmigración",
                check=_check_title_keyword,
            ),
            RubricRule(
                name="is_claimed",
                description="La ficha está reclamada por el propietario",
                check=check_is_claimed,
            ),
            RubricRule(
                name="has_schema_or_noweb",
                description="Tiene structured data en la web o no tiene página web",
                check=check_has_schema_or_noweb,
            ),
        ]

    @property
    def level2_criteria(self) -> list[ScoringCriterion]:
        return [
            ScoringCriterion(
                name="reviews",
                weight=float(cfg.WEIGHT_REVIEWS),
                calculate=calc_reviews,
            ),
            ScoringCriterion(
                name="response_rate",
                weight=float(cfg.WEIGHT_RESPONSE_RATE),
                calculate=calc_response_rate,
            ),
            ScoringCriterion(
                name="photos",
                weight=float(cfg.WEIGHT_PHOTOS),
                calculate=calc_photos,
            ),
            ScoringCriterion(
                name="schema",
                weight=float(cfg.WEIGHT_SCHEMA),
                calculate=calc_schema,
            ),
            ScoringCriterion(
                name="address",
                weight=float(cfg.WEIGHT_ADDRESS),
                calculate=calc_address,
            ),
            ScoringCriterion(
                name="cms_analytics",
                weight=float(cfg.WEIGHT_CMS_ANALYTICS),
                calculate=calc_cms_analytics,
            ),
            ScoringCriterion(
                name="social",
                weight=float(cfg.WEIGHT_SOCIAL),
                calculate=calc_social,
            ),
        ]
