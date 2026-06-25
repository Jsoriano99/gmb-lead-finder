"""Tests para el scorer N2 (puntuación acumulativa 0-100)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.config import SCORE_THRESHOLD_YELLOW
from src.models import (
    GmbListing,
    ClassificationScore,
    ClassificationResult,
    DigitalPresence,
    OwnerResponseStats,
)
from src.parser import parse_apify_data
from src.rules.immigration import ImmigrationRules
from src.scorer import calculate_score, get_level_from_score, classify_full


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def rules():
    """Reglas de inmigración con 7 criterios N2 (suma 100 pts)."""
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


# ── Helper: construir listing ─────────────────────────────────────────────────


def _make_listing(**overrides) -> GmbListing:
    """Construye un GmbListing mínimo con overrides.

    Por defecto: pasa N1 (ImmigrationRules) — title="Abogado Test",
    category="Immigration attorney", categories=["Immigration attorney"],
    is_claimed=True, web_site=None (sin web para evitar schema fail).
    """
    defaults = {
        "title": "Abogado Test",
        "category": "Immigration attorney",
        "categories": ["Immigration attorney"],
        "is_claimed": True,
        "web_site": None,
        "review_count": 0,
        "review_rating": 0.0,
        "images": [],
        "address": None,
        "digital_presence": None,
        "owner_response_stats": None,
    }
    defaults.update(overrides)
    return GmbListing(**defaults)


# ── calculate_score ───────────────────────────────────────────────────────────


def test_optimal_listing_scores_above_40(sample_listings, rules):
    """La ficha óptima (index 0) debe tener score >= 40 → 🟢."""
    listing = sample_listings[0]  # Martínez Immigration Law
    score = calculate_score(listing, rules)

    assert score.total >= 40
    level = get_level_from_score(score.total)
    assert level == "🟢"


def test_barebones_listing_scores_below_40(rules):
    """Una ficha que pasa N1 pero con mínimos datos debe score < 40 → 🟡."""
    listing = _make_listing(
        review_count=2,
        review_rating=3.0,
    )

    score = calculate_score(listing, rules)

    assert score.total < 40
    level = get_level_from_score(score.total)
    assert level == "🟡"


def test_no_web_scores_zero_schema(sample_listings, rules):
    """Sin web → schema debe ser 0 y el score debe calcularse sin crashear."""
    listing = sample_listings[3]  # Abogados sin Fronteras — web_site=None
    score = calculate_score(listing, rules)

    assert "schema" in score.breakdown
    assert score.breakdown["schema"] == 0.0
    assert score.total > 0  # otros criterios sí suman
    assert score.total < 100


def test_null_fields_do_not_crash(rules):
    """Un listing con campos nulos (digital_presence, owner_response_stats) no debe crashear."""
    listing = _make_listing(
        review_count=0,
        review_rating=0.0,
        digital_presence=None,
        owner_response_stats=None,
        images=[],
        address=None,
        web_site=None,
    )

    score = calculate_score(listing, rules)

    assert isinstance(score, ClassificationScore)
    assert score.total == 0.0
    assert all(v == 0.0 for v in score.breakdown.values())


# ── get_level_from_score (thresholds) ─────────────────────────────────────────


def test_score_39_is_yellow():
    """Score 39 → por debajo del threshold → 🟡."""
    assert get_level_from_score(39.0) == "🟡"


def test_score_40_is_green():
    """Score 40 → justo en el threshold → 🟢."""
    assert get_level_from_score(40.0) == "🟢"


def test_score_0_is_yellow():
    """Score 0 → muy por debajo → 🟡."""
    assert get_level_from_score(0.0) == "🟡"


def test_score_100_is_green():
    """Score máximo → 🟢."""
    assert get_level_from_score(100.0) == "🟢"


def test_threshold_boundary_float():
    """39.99 → 🟡, 40.00 → 🟢."""
    assert get_level_from_score(39.99) == "🟡"
    assert get_level_from_score(40.00) == "🟢"


# ── Desglose (breakdown) ──────────────────────────────────────────────────────


def test_breakdown_sums_to_total(sample_listings, rules):
    """La suma de los componentes del breakdown debe coincidir con el total."""
    listing = sample_listings[0]
    score = calculate_score(listing, rules)

    breakdown_sum = round(sum(score.breakdown.values()), 2)
    assert breakdown_sum == score.total, (
        f"Breakdown suma {breakdown_sum}, total es {score.total}"
    )


def test_breakdown_has_all_criteria(sample_listings, rules):
    """El breakdown debe contener exactamente los 7 criterios."""
    listing = sample_listings[0]
    score = calculate_score(listing, rules)

    expected_keys = {
        "reviews", "response_rate", "photos", "schema",
        "address", "cms_analytics", "social",
    }
    assert set(score.breakdown.keys()) == expected_keys


def test_breakdown_each_criterion_non_negative(sample_listings, rules):
    """Ningún criterio puede tener puntuación negativa."""
    listing = sample_listings[0]
    score = calculate_score(listing, rules)

    for name, pts in score.breakdown.items():
        assert pts >= 0.0, f"Criterio {name!r} tiene puntuación negativa: {pts}"


def test_breakdown_each_criterion_within_weight(rules):
    """Cada criterio debe estar en [0, su weight]."""
    listing = _make_listing(
        review_count=100,
        review_rating=5.0,
        images=["img"] * 20,
        web_site="https://example.com",
        address="Calle Test 1",
        digital_presence=DigitalPresence(
            has_structured_data=True,
            has_analytics=True,
            cms_detected=True,
            social_platforms_count=10,
        ),
        owner_response_stats=OwnerResponseStats(response_rate=1.0),
    )

    score = calculate_score(listing, rules)

    # Cada criterio tiene un weight máximo (definido en config)
    max_weights = {
        "reviews": 25,
        "response_rate": 20,
        "photos": 15,
        "schema": 15,
        "address": 10,
        "cms_analytics": 10,
        "social": 5,
    }

    for name, pts in score.breakdown.items():
        max_w = max_weights[name]
        assert 0.0 <= pts <= max_w, (
            f"Criterio {name!r}: {pts} fuera del rango [0, {max_w}]"
        )


# ── classify_full (pipeline completo) ─────────────────────────────────────────


def test_optimal_is_green(sample_listings, rules):
    """Pipeline completo: ficha óptima → pasa N1 + score alto → 🟢."""
    listing = sample_listings[0]
    result = classify_full(listing, rules)

    assert result.level == "🟢"
    assert result.passed_filters is True
    assert result.score is not None
    assert result.score.total >= 40


def test_bad_is_red(sample_listings, rules):
    """Pipeline completo: ficha mala (no reclamada) → 🔴."""
    listing = sample_listings[1]
    result = classify_full(listing, rules)

    assert result.level == "🔴"
    assert result.passed_filters is False
    assert result.score is None


def test_mejorable_is_yellow(rules):
    """Pipeline completo: ficha que pasa N1 pero score bajo → 🟡."""
    listing = _make_listing(
        review_count=5,
        review_rating=3.5,
        images=["img1.jpg"],
        address="Test St",
    )

    result = classify_full(listing, rules)

    assert result.level == "🟡"
    assert result.passed_filters is True
    assert result.score is not None
    assert result.score.total < 40


# ── Score clamping ────────────────────────────────────────────────────────────


def test_total_clamped_to_100(rules):
    """El total del score no debe superar 100 aunque los inputs sean enormes."""
    listing = _make_listing(
        review_count=9999,
        review_rating=5.0,
        images=["img"] * 9999,
        web_site="https://example.com",
        address="Test",
        digital_presence=DigitalPresence(
            has_structured_data=True,
            has_analytics=True,
            cms_detected=True,
            social_platforms_count=9999,
        ),
        owner_response_stats=OwnerResponseStats(response_rate=1.0),
    )

    score = calculate_score(listing, rules)

    assert score.total <= 100.0
    assert round(score.total, 2) <= 100.0


# ── Score con schema (tiene web) ──────────────────────────────────────────────


def test_score_with_schema_on_web(rules):
    """Listing con web y schema → schema debe aportar puntos."""
    listing = _make_listing(
        web_site="https://example.com",
        digital_presence=DigitalPresence(has_structured_data=True),
        review_count=50,
        review_rating=5.0,
    )

    score = calculate_score(listing, rules)

    assert score.breakdown["schema"] > 0
    assert score.breakdown["schema"] == 15.0  # WEIGHT_SCHEMA completo


def test_score_with_web_but_no_schema(rules):
    """Listing con web pero sin structured_data → schema = 0."""
    listing = _make_listing(
        web_site="https://example.com",
        digital_presence=DigitalPresence(has_structured_data=False),
        review_count=50,
        review_rating=5.0,
    )

    score = calculate_score(listing, rules)

    assert score.breakdown["schema"] == 0.0


def test_score_with_web_null_digital_presence(rules):
    """Listing con web pero digital_presence=None → schema = 0."""
    listing = _make_listing(
        web_site="https://example.com",
        digital_presence=None,
        review_count=10,
        review_rating=4.0,
    )

    score = calculate_score(listing, rules)

    assert score.breakdown["schema"] == 0.0
