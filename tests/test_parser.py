"""Tests para el parser de JSON de Apify Web Harvester."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.parser import parse_apify_data, parse_apify_json


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def sample_data():
    """Carga los 4 listings del fixture JSON."""
    raw = Path("tests/fixtures/sample_apify.json").read_text(encoding="utf-8")
    return json.loads(raw)


@pytest.fixture
def sample_listings(sample_data):
    """Lista parseada de los 4 listings de muestra."""
    return parse_apify_data(sample_data)


# ── Carga desde JSON (parse_apify_data) ───────────────────────────────────────


def test_parse_all_listings(sample_listings):
    """Las 4 fichas del fixture deben parsearse correctamente."""
    assert len(sample_listings) == 4


def test_parse_fields_optimal_listing(sample_listings):
    """La ficha óptima (index 0) debe tener todos los campos correctos."""
    listing = sample_listings[0]

    assert listing.title == "Martínez Immigration Law"
    assert listing.category == "Immigration attorney"
    assert listing.categories == ["Immigration attorney", "Law firm", "Legal services"]
    assert listing.is_claimed is True
    assert listing.review_count == 85
    assert listing.review_rating == 4.7
    assert len(listing.images) == 15
    assert listing.web_site == "https://martinezlaw.com"
    assert listing.phone == "+1-555-0100"
    assert listing.address == "123 Main St, Miami, FL 33101"


def test_parse_nested_objects(sample_listings):
    """Los objetos anidados (digital_presence, owner_response_stats, complete_address)
    deben parsearse como modelos Pydantic."""
    listing = sample_listings[0]

    dp = listing.digital_presence
    assert dp is not None
    assert dp.has_structured_data is True
    assert dp.has_ssl is True
    assert dp.has_analytics is True
    assert dp.cms_detected is True
    assert dp.social_platforms_count == 3

    ors = listing.owner_response_stats
    assert ors is not None
    assert ors.response_rate == 0.85
    assert ors.total_responses == 72

    addr = listing.complete_address
    assert addr is not None
    assert addr.city == "Miami"
    assert addr.country == "US"


def test_parse_fields_bad_listing(sample_listings):
    """La ficha mala (index 1) debe tener sus campos correctos."""
    listing = sample_listings[1]

    assert listing.title == "Bufete García"
    assert listing.category == "Law firm"
    assert listing.categories == ["Law firm"]
    assert listing.is_claimed is False
    assert listing.review_count == 3
    assert listing.review_rating == 2.5
    assert len(listing.images) == 2
    assert listing.web_site == "https://garciabufete.com"

    # owner_response_stats es null en el JSON → debe ser None
    assert listing.owner_response_stats is None


def test_parse_fields_no_web_listing(sample_listings):
    """La ficha sin web (index 3) debe tener web_site=None."""
    listing = sample_listings[3]

    assert listing.title == "Abogados sin Fronteras"
    assert listing.web_site is None
    assert listing.review_count == 30
    assert listing.review_rating == 4.5


# ── Manejo de campos null / defaults ──────────────────────────────────────────


def test_null_fields_default_to_safe_values():
    """Campos nulos deben convertirse a sus defaults: review_count=0, rating=0.0,
    images=[], categories=[], is_claimed=False."""
    raw = [
        {
            "title": "Negocio Test",
            "category": "Test category",
            "review_count": None,
            "review_rating": None,
            "images": None,
            "categories": None,
            "is_claimed": None,
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.review_count == 0
    assert listing.review_rating == 0.0
    assert listing.images == []
    assert listing.categories == []
    assert listing.is_claimed is False


# ── Normalización de categories ───────────────────────────────────────────────


def test_categories_string_becomes_list():
    """Un string único en 'categories' debe convertirse a lista de un elemento."""
    raw = [
        {
            "title": "Test Lawyer",
            "category": "Law firm",
            "categories": "Law firm",
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.categories == ["Law firm"]


def test_categories_empty_string_becomes_empty_list():
    """Un string vacío en 'categories' debe convertirse a lista vacía."""
    raw = [
        {
            "title": "Test Lawyer",
            "category": "Law firm",
            "categories": "",
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.categories == []


def test_categories_non_list_non_string_becomes_empty_list():
    """Un valor inesperado (ej. int) en 'categories' debe convertirse a []."""
    raw = [
        {
            "title": "Test Lawyer",
            "category": "Law firm",
            "categories": 42,
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.categories == []


# ── Manejo de errores ─────────────────────────────────────────────────────────


def test_no_valid_listings_raises_valueerror():
    """Si ningún registro del input es válido, debe lanzar ValueError."""
    # Ambos registros deben fallar validación Pydantic. title="" sí pasa
    # porque str acepta vacío, así que usamos campos que no pueden ser str.
    raw = [
        {"title": None, "category": None},
        {"title": False, "category": None},
    ]

    with pytest.raises(ValueError, match="Ninguno"):
        parse_apify_data(raw)


def test_non_list_input_raises_typeerror():
    """Si el input no es una lista, debe lanzar TypeError."""
    with pytest.raises(TypeError, match="Se esperaba una lista"):
        parse_apify_data("not a list")


def test_missing_required_fields_skipped():
    """Un registro sin 'title' (campo requerido) debe omitirse con warning."""
    raw = [
        {"title": "Ficha OK", "category": "Service"},
        {"category": "Service"},  # sin title
        {"title": "Otra OK", "category": "Service"},
    ]

    listings = parse_apify_data(raw)

    assert len(listings) == 2
    titles = [l.title for l in listings]
    assert "Ficha OK" in titles
    assert "Otra OK" in titles


# ── parse_apify_json (desde archivo) ──────────────────────────────────────────


def test_parse_apify_json_from_file():
    """parse_apify_json debe leer el archivo y retornar los 4 listings."""
    listings = parse_apify_json("tests/fixtures/sample_apify.json")

    assert len(listings) == 4
    assert listings[0].title == "Martínez Immigration Law"
    assert listings[1].title == "Bufete García"
    assert listings[2].title == "López Abogados de Extranjería"
    assert listings[3].title == "Abogados sin Fronteras"


def test_parse_apify_json_file_not_found():
    """Si el archivo no existe, debe lanzar FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        parse_apify_json("tests/fixtures/nonexistent.json")


def test_parse_apify_json_pathlib():
    """parse_apify_json debe aceptar un objeto Path."""
    path = Path("tests/fixtures/sample_apify.json")
    listings = parse_apify_json(path)

    assert len(listings) == 4


# ── Variantes de campos (alias, camelCase) ────────────────────────────────────


def test_website_alias_accepted():
    """El alias 'website' (en lugar de 'web_site') debe aceptarse."""
    raw = [
        {
            "title": "Test",
            "category": "Service",
            "website": "https://example.com",
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.web_site == "https://example.com"


def test_rating_alias_accepted():
    """El alias 'rating' (en lugar de 'review_rating') debe aceptarse."""
    raw = [
        {
            "title": "Test",
            "category": "Service",
            "rating": 3.5,
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.review_rating == 3.5


def test_web_site_takes_precedence_over_website():
    """Si ambos 'web_site' y 'website' están presentes, 'web_site' tiene prioridad."""
    raw = [
        {
            "title": "Test",
            "category": "Service",
            "web_site": "https://preferred.com",
            "website": "https://fallback.com",
        }
    ]

    listings = parse_apify_data(raw)
    listing = listings[0]

    assert listing.web_site == "https://preferred.com"
