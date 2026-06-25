"""Scoring Nivel 2 — puntuación acumulativa 0-100.

Calcula el score de un listing que ya pasó los filtros N1 usando los
``level2_criteria`` del rubro. Determina el nivel final (🟡 o 🟢).
"""

from __future__ import annotations

from src.models import GmbListing, ClassificationScore, ClassificationResult
from src.rules.base import RubricRules
from src.classifier import apply_level1_filters
import src.config as cfg


def calculate_score(
    listing: GmbListing, rules: RubricRules
) -> ClassificationScore:
    """Calcula score 0-100 basado en los criterios N2 del rubro.

    Cada criterio se evalúa de forma aislada. Los puntos se acumulan
    y se redondean a 2 decimales. El total se clampa a 100.0.
    Si un criterio lanza excepción, aporta 0 puntos para ese criterio.

    Args:
        listing: Ficha GMB a puntuar.
        rules: Conjunto de reglas del rubro (incluye ``level2_criteria``).

    Returns:
        ``ClassificationScore`` con ``total`` (0-100) y ``breakdown``
        (dict criterio → puntos).
    """
    breakdown: dict[str, float] = {}
    total = 0.0

    for criterion in rules.level2_criteria:
        try:
            points = criterion.calculate(listing)
        except Exception:
            points = 0.0

        # Clamp to [0, weight]
        points = max(0.0, min(points, criterion.weight))
        breakdown[criterion.name] = round(points, 2)
        total += points

    total = round(min(total, 100.0), 2)

    return ClassificationScore(total=total, breakdown=breakdown)


def get_level_from_score(score: float) -> str:
    """Determina el nivel a partir del score.

    - ``< SCORE_THRESHOLD_YELLOW`` → 🟡 (MEJORABLE)
    - ``>= SCORE_THRESHOLD_YELLOW`` → 🟢 (OPTIMIZADA)
    """
    if score >= cfg.SCORE_THRESHOLD_YELLOW:
        return "🟢"
    return "🟡"


def classify_full(
    listing: GmbListing, rules: RubricRules
) -> ClassificationResult:
    """Pipeline completo: N1 (filtros) + N2 (scoring).

    Args:
        listing: Ficha GMB a clasificar.
        rules: Conjunto de reglas del rubro.

    Returns:
        ``ClassificationResult`` con nivel final (🔴, 🟡 o 🟢),
        resultados de filtros y score (si aplica).
    """
    passed, filter_results = apply_level1_filters(listing, rules)

    if not passed:
        return ClassificationResult(
            level="🔴",
            passed_filters=False,
            filter_results=filter_results,
            score=None,
            enriched=False,
        )

    score = calculate_score(listing, rules)
    level = get_level_from_score(score.total)

    return ClassificationResult(
        level=level,
        passed_filters=True,
        filter_results=filter_results,
        score=score,
        enriched=False,
    )
