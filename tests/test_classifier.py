"""Tests para el clasificador N1 (filtros eliminatorios)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.classifier import apply_level1_filters, classify_level1
from src.models import ClassificationResult, GmbListing, DigitalPresence
from src.parser import parse_apify_data
from src.rules.immigration import ImmigrationRules


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def rules():
    """Reglas de inmigración — 4 filtros N1."""
    return ImmigrationRules()


@pytest.fixture
def sample_data():
    """Datos crudos de los 4 listings de muestra."""
    raw = Path("tests/fixtures/sample_apify.json").read_text(encoding="utf-8")
    return json.loads(raw)


@pytest.fixture
def sample_listings(sample_data):
    """Lista parseada de los 4 listings."""
    return parse_apify_data(sample_data)


@pytest.fixture
def all_pass_listing():
    """Ficha que pasa los 4 filtros de inmigración."""
    return GmbListing(
        title="Martínez Immigration Law",
        category="Immigration attorney",
        categories=["Immigration attorney", "Law firm"],
        is_claimed=True,
        web_site="https://martinezlaw.com",
        digital_presence=DigitalPresence(has_structured_data=True),
    )


# ── Categorías OK → pasa ─────────────────────────────────────────────────────


def test_categories_match_passes(all_pass_listing, rules):
    """Una ficha con categorías de inmigración debe pasar el filtro de categorías."""
    passed, results = apply_level1_filters(all_pass_listing, rules)

    cat_result = next(r for r in results if r.name == "categories_match")
    assert cat_result.passed is True


def test_categories_match_fails_without_immigration_category():
    """Una ficha sin categorías de inmigración debe fallar."""
    listing = GmbListing(
        title="Pizzería Luigi",
        category="Pizza restaurant",
        categories=["Pizza restaurant", "Italian restaurant"],
        is_claimed=True,
        web_site="https://luigi.pizza",
        digital_presence=DigitalPresence(has_structured_data=True),
    )

    passed, results = apply_level1_filters(listing, ImmigrationRules())

    cat_result = next(r for r in results if r.name == "categories_match")
    assert cat_result.passed is False


# ── Title keyword ─────────────────────────────────────────────────────────────


def test_title_keyword_passes(all_pass_listing, rules):
    """El título contiene 'immigration' → debe pasar."""
    passed, results = apply_level1_filters(all_pass_listing, rules)

    tk_result = next(r for r in results if r.name == "title_keyword")
    assert tk_result.passed is True


def test_title_keyword_fails_without_keyword():
    """Un título sin keywords de inmigración debe fallar."""
    listing = GmbListing(
        title="Servicios Generales S.L.",
        category="Immigration attorney",
        categories=["Immigration attorney"],
        is_claimed=True,
        web_site="https://general.es",
        digital_presence=DigitalPresence(has_structured_data=True),
    )

    passed, results = apply_level1_filters(listing, ImmigrationRules())

    tk_result = next(r for r in results if r.name == "title_keyword")
    assert tk_result.passed is False


# ── is_claimed ────────────────────────────────────────────────────────────────


def test_is_claimed_passes(all_pass_listing, rules):
    """is_claimed=True → debe pasar."""
    passed, results = apply_level1_filters(all_pass_listing, rules)

    ic_result = next(r for r in results if r.name == "is_claimed")
    assert ic_result.passed is True


def test_not_claimed_fails(sample_listings, rules):
    """La ficha de Bufete García (index 1) no está reclamada → debe fallar is_claimed."""
    listing = sample_listings[1]  # Bufete García
    passed, results = apply_level1_filters(listing, rules)

    ic_result = next(r for r in results if r.name == "is_claimed")
    assert ic_result.passed is False


# ── has_schema_or_noweb ───────────────────────────────────────────────────────


def test_has_schema_passes(all_pass_listing, rules):
    """Tiene web + structured_data → debe pasar."""
    passed, results = apply_level1_filters(all_pass_listing, rules)

    hs_result = next(r for r in results if r.name == "has_schema_or_noweb")
    assert hs_result.passed is True


def test_has_web_but_no_schema_fails(sample_listings, rules):
    """La ficha de López Abogados (index 2) tiene web pero no schema → debe fallar."""
    listing = sample_listings[2]  # López Abogados de Extranjería
    passed, results = apply_level1_filters(listing, rules)

    hs_result = next(r for r in results if r.name == "has_schema_or_noweb")
    assert hs_result.passed is False


def test_no_web_passes_has_schema(sample_listings, rules):
    """Sin web → has_schema_or_noweb pasa (no penaliza)."""
    listing = sample_listings[3]  # Abogados sin Fronteras — web_site=null
    passed, results = apply_level1_filters(listing, rules)

    hs_result = next(r for r in results if r.name == "has_schema_or_noweb")
    assert hs_result.passed is True


# ── Todos los filtros juntos ──────────────────────────────────────────────────


def test_all_filters_pass_for_optimal_listing(sample_listings, rules):
    """La ficha óptima (index 0) debe pasar los 4 filtros."""
    listing = sample_listings[0]  # Martínez Immigration Law
    passed, results = apply_level1_filters(listing, rules)

    assert passed is True
    assert len(results) == 4
    for r in results:
        assert r.passed is True, f"Filtro {r.name!r} falló inesperadamente"


def test_all_filters_fail_for_bad_listing(sample_listings, rules):
    """La ficha mala (index 1) falla is_claimed (y posiblemente otros)."""
    listing = sample_listings[1]  # Bufete García
    passed, results = apply_level1_filters(listing, rules)

    assert passed is False
    # Al menos is_claimed debe fallar
    ic_result = next(r for r in results if r.name == "is_claimed")
    assert ic_result.passed is False


# ── classify_level1 (integración) ────────────────────────────────────────────


def test_classify_level1_passed_is_not_red(sample_listings, rules):
    """Si pasa N1, level debe ser '' (pendiente N2), no '🔴'."""
    listing = sample_listings[0]  # pasa todo
    result = classify_level1(listing, rules)

    assert result.level != "🔴"
    assert result.passed_filters is True
    assert result.score is None  # aún no hay score N2
    assert len(result.filter_results) == 4


def test_classify_level1_failed_is_red(sample_listings, rules):
    """Si falla N1, level debe ser '🔴'."""
    listing = sample_listings[1]  # no reclamado
    result = classify_level1(listing, rules)

    assert result.level == "🔴"
    assert result.passed_filters is False
    assert result.score is None


# ── Caso borde: sin web, sin digital_presence ─────────────────────────────────


def test_no_web_no_digital_presence_still_passes():
    """Listing sin web y con digital_presence=None → has_schema_or_noweb debe pasar."""
    listing = GmbListing(
        title="Abogado López Inmigración",
        category="Immigration attorney",
        categories=["Immigration attorney"],
        is_claimed=True,
        web_site=None,
        digital_presence=None,
    )

    passed, results = apply_level1_filters(listing, ImmigrationRules())

    assert passed is True

    hs_result = next(r for r in results if r.name == "has_schema_or_noweb")
    assert hs_result.passed is True
