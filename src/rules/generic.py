"""Reglas de clasificación genéricas — fallback para cualquier rubro.

Sin filtro de categorías ni título: solo evalúa calidad de ficha GMB.
Los criterios N2 son idénticos a los de inmigración.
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


class GenericRules(RubricRules):
    """Reglas genéricas — sin filtro de rubro, solo calidad de ficha.

    N1 — 2 filtros eliminatorios:
        1. ``is_claimed`` — la ficha está reclamada.
        2. ``has_schema_or_noweb`` — tiene schema en la web o no tiene web.

    N2 — 7 criterios acumulativos (0-100 pts), mismos que inmigración.
    """

    @property
    def rubric_name(self) -> str:
        return "genérico"

    @property
    def level1_filters(self) -> list[RubricRule]:
        return [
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
