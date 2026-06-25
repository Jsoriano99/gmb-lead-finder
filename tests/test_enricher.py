"""Tests para el enricher (web scraping opcional)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import requests

from src.enricher import enrich_listing, should_enrich
from src.models import GmbListing, EnrichmentResult


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def listing_con_web():
    """Listing con URL de sitio web."""
    return GmbListing(
        title="Martínez Immigration Law",
        category="Immigration attorney",
        web_site="https://martinezlaw.com",
    )


@pytest.fixture
def listing_sin_web():
    """Listing sin URL de sitio web."""
    return GmbListing(
        title="Abogados sin Fronteras",
        category="Immigration attorney",
        web_site=None,
    )


# ── Helper: construir mock de respuesta de requests ───────────────────────────


def _make_mock_response(status_code=200, text=""):
    """Construye un MagicMock que simula requests.Response.

    Args:
        status_code: Código HTTP de la respuesta.
        text: Contenido HTML.

    Returns:
        Un MagicMock configurado como requests.Response.
    """
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.encoding = "utf-8"
    resp.apparent_encoding = "utf-8"
    resp.headers = {}
    return resp


def _mock_requests_get(monkeypatch, *, status_code=200, text=""):
    """Monkeypatchea requests.get en src.enricher con una respuesta mock."""
    import src.enricher as enr

    resp = _make_mock_response(status_code=status_code, text=text)
    fake_get = MagicMock(return_value=resp)
    monkeypatch.setattr(enr.requests, "get", fake_get)
    return fake_get


# ── HTML de prueba ────────────────────────────────────────────────────────────


_HTML_CON_LEGAL_SCHEMA = """\
<html>
<head>
<script type="application/ld+json">{"@type": "LegalService", "name": "Martinez Law"}</script>
</head>
<body><p>Servicios de inmigración, residencia y visado.</p></body>
</html>
"""

_HTML_SIN_LEGAL_SCHEMA = """\
<html>
<head>
<script type="application/ld+json">{"@type": "WebSite", "name": "Blog Personal"}</script>
</head>
<body><p>Un blog cualquiera sin servicios jurídicos.</p></body>
</html>
"""

_HTML_SOLO_TEXTO = "<html><body>Servicios legales genéricos</body></html>"


# ── should_enrich ─────────────────────────────────────────────────────────────


def test_should_enrich_con_web(listing_con_web):
    """Si el listing tiene web_site, should_enrich debe ser True."""
    assert should_enrich(listing_con_web) is True


def test_should_enrich_sin_web(listing_sin_web):
    """Si el listing no tiene web_site, should_enrich debe ser False."""
    assert should_enrich(listing_sin_web) is False


def test_should_enrich_empty_string():
    """web_site vacío → False."""
    listing = GmbListing(
        title="Test", category="Service", web_site=""
    )
    assert should_enrich(listing) is False


def test_should_enrich_whitespace_only():
    """web_site solo espacios → False."""
    listing = GmbListing(
        title="Test", category="Service", web_site="   "
    )
    assert should_enrich(listing) is False


# ── enrich_listing: sin web ──────────────────────────────────────────────────


def test_enrich_sin_web(listing_sin_web):
    """Sin web → success=False con error descriptivo."""
    result = enrich_listing(listing_sin_web)

    assert isinstance(result, EnrichmentResult)
    assert result.success is False
    assert "no tiene URL" in result.error


# ── enrich_listing: con web → llama fetch ─────────────────────────────────────


def test_enrich_con_web_llama_fetch(monkeypatch, listing_con_web):
    """Con web → debe llamar a requests.get con los parámetros esperados."""
    fake_get = _mock_requests_get(monkeypatch, status_code=200, text=_HTML_SOLO_TEXTO)

    enrich_listing(listing_con_web)

    fake_get.assert_called_once()
    call_kwargs = fake_get.call_args.kwargs
    assert call_kwargs["timeout"] == 5  # SCRAPE_TIMEOUT
    assert "User-Agent" in call_kwargs["headers"]
    assert call_kwargs["allow_redirects"] is False


# ── enrich_listing: timeout → success=False ───────────────────────────────────


def test_enrich_timeout_returns_failure(monkeypatch, listing_con_web):
    """Si requests.get lanza Timeout, success=False con mensaje de error."""
    import src.enricher as enr

    def _raise_timeout(*args, **kwargs):
        raise requests.Timeout("Connection timed out")

    monkeypatch.setattr(enr.requests, "get", _raise_timeout)

    result = enrich_listing(listing_con_web)

    assert result.success is False
    assert result.error is not None
    assert "timeout" in result.error.lower() or "No se pudo obtener" in result.error


# ── enrich_listing: HTTP 500 → success=False ──────────────────────────────────


def test_enrich_http_500_returns_failure(monkeypatch, listing_con_web):
    """Si el sitio responde 500, success=False."""
    _mock_requests_get(monkeypatch, status_code=500, text="Internal Server Error")

    result = enrich_listing(listing_con_web)

    assert result.success is False
    assert result.error is not None
    assert "No se pudo obtener" in result.error


# ── enrich_listing: schema legal detectado ────────────────────────────────────


def test_enrich_detects_legal_schema(monkeypatch, listing_con_web):
    """HTML con JSON-LD LegalService → has_legal_schema=True."""
    _mock_requests_get(monkeypatch, status_code=200, text=_HTML_CON_LEGAL_SCHEMA)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.has_legal_schema is True


def test_enrich_detects_attorney_schema(monkeypatch, listing_con_web):
    """HTML con JSON-LD Attorney → has_legal_schema=True."""
    html = """\
<html><head>
<script type="application/ld+json">{"@type": "Attorney", "name": "Lopez Legal"}</script>
</head><body></body></html>
"""
    _mock_requests_get(monkeypatch, status_code=200, text=html)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.has_legal_schema is True


def test_enrich_detects_legal_schema_in_graph(monkeypatch, listing_con_web):
    """Schema LegalService dentro de @graph también se detecta."""
    html = """\
<html><head>
<script type="application/ld+json">{
  "@graph": [
    {"@type": "WebSite"},
    {"@type": "LegalService", "name": "Test"}
  ]
}</script>
</head><body></body></html>
"""
    _mock_requests_get(monkeypatch, status_code=200, text=html)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.has_legal_schema is True


# ── enrich_listing: sin schema legal ──────────────────────────────────────────


def test_enrich_no_legal_schema(monkeypatch, listing_con_web):
    """HTML con JSON-LD de tipo WebSite → has_legal_schema=False."""
    _mock_requests_get(monkeypatch, status_code=200, text=_HTML_SIN_LEGAL_SCHEMA)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.has_legal_schema is False


def test_enrich_no_schema_at_all(monkeypatch, listing_con_web):
    """HTML sin ningún JSON-LD → has_legal_schema=False."""
    _mock_requests_get(monkeypatch, status_code=200, text="<html><body>Nada</body></html>")

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.has_legal_schema is False


# ── enrich_listing: servicios detectados ──────────────────────────────────────


def test_enrich_detects_services(monkeypatch, listing_con_web):
    """HTML con keywords de servicios → services_mentioned debe listarlos."""
    _mock_requests_get(monkeypatch, status_code=200, text=_HTML_CON_LEGAL_SCHEMA)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert "residencia" in result.services_mentioned
    assert "visado" in result.services_mentioned


def test_enrich_no_services(monkeypatch, listing_con_web):
    """HTML sin keywords → services_mentioned vacío."""
    _mock_requests_get(monkeypatch, status_code=200, text=_HTML_SOLO_TEXTO)

    result = enrich_listing(listing_con_web)

    assert result.success is True
    assert result.services_mentioned == []


# ── enrich_listing: connection error ──────────────────────────────────────────


def test_enrich_connection_error_returns_failure(monkeypatch, listing_con_web):
    """Error de conexión (requests.ConnectionError) → success=False."""
    import src.enricher as enr

    def _raise_conn_error(*args, **kwargs):
        raise requests.ConnectionError("Connection refused")

    monkeypatch.setattr(enr.requests, "get", _raise_conn_error)

    result = enrich_listing(listing_con_web)

    assert result.success is False
    assert result.error is not None


# ── enrich_listing: web_site vacío ────────────────────────────────────────────


def test_enrich_empty_web_site():
    """web_site='' → success=False."""
    listing = GmbListing(title="Test", category="Service", web_site="")
    result = enrich_listing(listing)

    assert result.success is False
    assert "no tiene URL" in result.error
