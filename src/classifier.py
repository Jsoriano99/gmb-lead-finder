"""Clasificador Nivel 1 — filtros eliminatorios.

Aplica los ``level1_filters`` de un ``RubricRules`` contra un ``GmbListing``.
Si *cualquier* filtro falla, el listing se clasifica como 🔴.
"""

from __future__ import annotations

from src.models import GmbListing, FilterResult, ClassificationResult
from src.rules.base import RubricRules


def apply_level1_filters(
    listing: GmbListing, rules: RubricRules
) -> tuple[bool, list[FilterResult]]:
    """Aplica TODOS los filtros N1. Retorna ``(passed, filter_results)``.

    Si ALGUNO falla → ``passed=False``. Cada filtro se ejecuta de forma
    aislada: un error en un chequeo individual se trata como fallo de ese
    filtro, sin interrumpir la ejecución de los restantes.

    Args:
        listing: Ficha GMB a evaluar.
        rules: Conjunto de reglas del rubro (incluye ``level1_filters``).

    Returns:
        Tupla ``(passed, filter_results)`` donde ``passed`` es ``True``
        solo si TODOS los filtros pasaron.
    """
    results: list[FilterResult] = []
    all_passed = True

    for rule in rules.level1_filters:
        try:
            passed = rule.check(listing)
        except Exception:
            passed = False

        results.append(
            FilterResult(
                name=rule.name,
                passed=passed,
                description=rule.description,
            )
        )
        if not passed:
            all_passed = False

    return all_passed, results


def classify_level1(
    listing: GmbListing, rules: RubricRules
) -> ClassificationResult:
    """Clasificación N1. Si falla algún filtro → 🔴.

    Args:
        listing: Ficha GMB a clasificar.
        rules: Conjunto de reglas del rubro.

    Returns:
        ``ClassificationResult`` con ``level="🔴"`` si no pasó los filtros,
        o ``level=""`` (pendiente N2) si los pasó todos.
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

    return ClassificationResult(
        level="",
        passed_filters=True,
        filter_results=filter_results,
        score=None,
        enriched=False,
    )
