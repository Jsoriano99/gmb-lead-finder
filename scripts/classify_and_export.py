"""Script temporal: clasifica y exporta resultados desde JSON Apify Compass."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import json

import pandas as pd

from src.parser import parse_apify_json
from src.scorer import calculate_score
from src.rules.generic import GenericRules
from src.rules.base import ScoringCriterion
from src.models import ClassificationResult, FilterResult, GmbListing


# ── Reglas temporales para actor Compass ─────────────────────────────────────
#
# El actor Compass de Apify NO devuelve: is_claimed, digital_presence,
# owner_response_stats, images, website_tech, social_media.
#
# Estrategia: sin filtros N1 (todo pasa a scoring). N2 adaptado a los
# 4 datos que SÍ tenemos: reviews, dirección, web (sí/no), categorías.
# Threshold: 35+ → 🟢, < 35 → 🟡.


def _calc_compass_reviews(listing: GmbListing) -> float:
    """Reviews: review_count/50 * 40 + review_rating/5 * 20 (max 60)."""
    count_pts = min(listing.review_count / 50.0, 1.0) * 40.0
    rating_pts = min(listing.review_rating / 5.0, 1.0) * 20.0
    return count_pts + rating_pts


def _calc_compass_address(listing: GmbListing) -> float:
    """Dirección: 20 si street, city o state están presentes (actor Compass)."""
    ca = listing.complete_address
    has_address = bool(ca and (ca.street or ca.city or ca.state))
    return 20.0 if has_address else 0.0


def _calc_compass_website(listing: GmbListing) -> float:
    """Web: 10 si web_site no vacío."""
    return 10.0 if listing.web_site else 0.0


def _calc_compass_categories(listing: GmbListing) -> float:
    """Categorías: min(len(categories) * 2, 10)."""
    return min(len(listing.categories) * 2.0, 10.0)


class CompassGenericRules(GenericRules):
    """Reglas adaptadas al actor Compass de Apify (prueba temporal).

    Sin filtros N1: todo pasa a scoring porque Compass no devuelve
    ``is_claimed`` ni ``digital_presence``.

    N2: solo 4 criterios basados en los datos disponibles.
    """

    @property
    def level1_filters(self):
        return []  # Sin filtros — todo pasa a scoring

    @property
    def level2_criteria(self):
        return [
            ScoringCriterion(
                name="reviews",
                weight=60.0,
                calculate=_calc_compass_reviews,
            ),
            ScoringCriterion(
                name="address",
                weight=20.0,
                calculate=_calc_compass_address,
            ),
            ScoringCriterion(
                name="website",
                weight=10.0,
                calculate=_calc_compass_website,
            ),
            ScoringCriterion(
                name="categories",
                weight=10.0,
                calculate=_calc_compass_categories,
            ),
        ]


# ── Main ────────────────────────────────────────────────────────────────────────


def main() -> None:
    input_path = (
        "/home/coke/dev/sLocal/pruebas0/docs/"
        "dataset_crawler-google-places_2026-06-19_10-55-09-271.json"
    )
    output_path = "/home/coke/dev/sLocal/pruebas0/docs/resultados_clasificacion.csv"

    # 1. Parse
    listings = parse_apify_json(input_path)
    rules = CompassGenericRules()

    # 2. Classify
    results: list[ClassificationResult] = []
    for listing in listings:
        # ── N1: filtros ────────────────────────────────────────────────────
        passed = True
        filter_entries: list[FilterResult] = []
        for rule in rules.level1_filters:
            try:
                ok = rule.check(listing)
            except Exception:
                ok = False
            passed = passed and ok
            filter_entries.append(
                FilterResult(
                    name=rule.name,
                    passed=ok,
                    description=rule.description,
                )
            )

        if not passed:
            results.append(
                ClassificationResult(
                    level="🔴",
                    passed_filters=False,
                    filter_results=filter_entries,
                    score=None,
                )
            )
            continue

        # ── N2: scoring ────────────────────────────────────────────────────
        score = calculate_score(listing, rules)
        # Umbral local para Compass (35 en vez de 40 del config global)
        level = "🟢" if score.total >= 35.0 else "🟡"
        results.append(
            ClassificationResult(
                level=level,
                passed_filters=True,
                filter_results=filter_entries,
                score=score,
            )
        )

    # 3. Build DataFrame
    rows: list[dict] = []
    for listing, r in zip(listings, results):
        failures = [f.name for f in r.filter_results if not f.passed]
        failures_str = ", ".join(failures) if failures else ""
        score_str = f"{r.score.total:.1f}" if r.score else "N/A"
        breakdown_str = json.dumps(r.score.breakdown) if r.score else "N/A"

        rows.append(
            {
                "Title": listing.title,
                "Category": listing.category,
                "Categories": ", ".join(listing.categories) if listing.categories else "",
                "Verified": listing.is_claimed,
                "Reviews": listing.review_count,
                "Rating": listing.review_rating,
                "Website": listing.web_site or "",
                "Classification": r.level,
                "Score": score_str,
                "FilterFailures": failures_str,
                "ScoreBreakdown": breakdown_str,
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    # 4. Summary
    red = sum(1 for r in results if r.level == "🔴")
    yellow = sum(1 for r in results if r.level == "🟡")
    green = sum(1 for r in results if r.level == "🟢")

    print(f"✅ {len(results)} fichas clasificadas")
    print(f"   🔴: {red}")
    print(f"   🟡: {yellow}")
    print(f"   🟢: {green}")
    print(f"📁 Exportado a: {output_path}")


if __name__ == "__main__":
    main()
