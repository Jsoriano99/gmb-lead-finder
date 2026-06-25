"""Web scraping opcional no bloqueante para enriquecer fichas 🟡.

Scrapea la web del negocio asociada a un ``GmbListing`` para extraer
datos extra como schema markup (JSON-LD) y presencia de servicios
en el texto de la página. Todo el scraping es **no bloqueante**: si
cualquier paso falla, se devuelve ``EnrichmentResult(success=False)``
en lugar de lanzar una excepción.

Configuración relevante en ``src.config``:
- ``SCRAPE_TIMEOUT`` — timeout HTTP en segundos (default 5).
- ``SCRAPE_ONLY_LEVEL`` — nivel de clasificación que activa el scrape (🟡).
- ``IMMIGRATION_SERVICES`` — keywords de servicios a detectar.
"""

from __future__ import annotations

import json
import logging
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from . import config as cfg
from .models import EnrichmentResult, GmbListing

logger = logging.getLogger(__name__)

# ── User-Agent de navegador real ────────────────────────────────────────────────

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)

# Tipos de schema.org que indican un negocio jurídico.
_LEGAL_SCHEMA_TYPES = frozenset({"LegalService", "Attorney"})

# Códigos HTTP que indican redirección.
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


# ── Public API ─────────────────────────────────────────────────────────────────


def enrich_listing(listing: GmbListing) -> EnrichmentResult:
    """Scrapea la web del negocio para obtener datos extra.

    Solo se ejecuta si ``listing.web_site`` no es ``None`` ni está vacío.
    El scraping es **no bloqueante**: si cualquier paso falla (timeout,
    error HTTP, parseo inválido) se devuelve ``EnrichmentResult(success=False)``
    con un mensaje descriptivo en ``error``.

    Args:
        listing: Ficha GMB a enriquecer. Debe tener ``web_site`` poblado.

    Returns:
        ``EnrichmentResult`` con:
        - ``success``: ``True`` si el scrapeo se completó correctamente.
        - ``has_legal_schema``: ``True`` si la página tiene schema
          ``LegalService`` o ``Attorney``.
        - ``services_mentioned``: lista de servicios detectados en el texto.
        - ``error``: mensaje descriptivo si ``success=False``.
    """
    web_site = listing.web_site
    if not web_site or not web_site.strip():
        return EnrichmentResult(
            success=False, error="El listing no tiene URL de sitio web"
        )

    url = web_site.strip()

    # ── 1. Fetch de la página ──────────────────────────────────────────────
    html = _fetch_page(url)
    if html is None:
        return EnrichmentResult(
            success=False,
            error=(
                f"No se pudo obtener la página «{url[:80]}» "
                f"(timeout={cfg.SCRAPE_TIMEOUT}s, error HTTP o demasiados redirects)"
            ),
        )

    # ── 2. Extraer schema markup ───────────────────────────────────────────
    schemas: list[dict[str, Any]] = []
    try:
        schemas = _extract_schema_markup(html)
    except Exception:
        logger.warning("Error al extraer schema markup de %r", url, exc_info=True)
        # No bloqueante — seguimos sin schema

    has_legal = _check_legal_schema(schemas)

    # ── 3. Detectar servicios ───────────────────────────────────────────────
    services: list[str] = []
    try:
        services = _detect_services(html, cfg.IMMIGRATION_SERVICES)
    except Exception:
        logger.warning("Error al detectar servicios en %r", url, exc_info=True)

    logger.info(
        "Enriquecimiento completado para %r: schema_legal=%s, servicios=%d",
        listing.title,
        has_legal,
        len(services),
    )

    return EnrichmentResult(
        success=True,
        has_legal_schema=has_legal,
        services_mentioned=services,
    )


def should_enrich(listing: GmbListing) -> bool:
    """Determina si vale la pena enriquecer este listing.

    Un listing es candidato a enriquecimiento si tiene una URL de sitio
    web válida. La decisión final de si se enriquece o no depende también
    del nivel de clasificación (``SCRAPE_ONLY_LEVEL`` en config), que se
    evalúa en el clasificador.

    Args:
        listing: Ficha GMB a evaluar.

    Returns:
        ``True`` si el listing tiene ``web_site`` poblado.
    """
    return bool(listing.web_site and listing.web_site.strip())


# ── Internal helpers ───────────────────────────────────────────────────────────


def _fetch_page(url: str) -> str | None:
    """Fetch HTTP con timeout y user-agent de navegador real.

    Sigue hasta 2 redirecciones. Si ocurre cualquier error (timeout,
    conexión, HTTP 4xx/5xx, demasiados redirects) retorna ``None``.

    Args:
        url: URL absoluta de la página a descargar.

    Returns:
        Contenido HTML de la página como string, o ``None`` si falló.
    """
    headers = {"User-Agent": _USER_AGENT}

    redirect_count = 0
    current_url = url

    while redirect_count <= 2:
        try:
            resp = requests.get(
                current_url,
                timeout=cfg.SCRAPE_TIMEOUT,
                headers=headers,
                allow_redirects=False,
                stream=True,  # no descargar el body en redirecciones
            )
        except requests.RequestException:
            logger.debug("Error de conexión/timeout para %r", url)
            return None

        # ¿Redirección?
        if resp.status_code in _REDIRECT_STATUSES:
            location = resp.headers.get("Location")
            if not location:
                logger.debug("Redirección sin header Location en %r", current_url)
                return None

            # Resolver URLs relativas
            current_url = urljoin(current_url, location)
            redirect_count += 1
            resp.close()
            continue

        # No es redirección — chequear status y obtener contenido
        if resp.status_code >= 400:
            logger.debug("HTTP %d para %r", resp.status_code, url)
            resp.close()
            return None

        try:
            # Forzar detección de encoding y leer el body completo
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        except Exception:
            logger.debug("Error al leer el body de %r", url, exc_info=True)
            return None
        finally:
            resp.close()

    logger.debug("Demasiados redirects (>2) para %r", url)
    return None


def _extract_schema_markup(html: str) -> list[dict[str, Any]]:
    """Extrae bloques JSON-LD (schema.org) de una página HTML.

    Busca todos los ``<script type="application/ld+json">`` y parsea
    su contenido como JSON. Los bloques que no son JSON válido se ignoran.

    Args:
        html: Contenido HTML completo de la página.

    Returns:
        Lista de diccionarios, uno por cada bloque JSON-LD encontrado.
    """
    soup = BeautifulSoup(html, "html.parser")
    schemas: list[dict[str, Any]] = []

    for script in soup.find_all("script", type="application/ld+json"):
        if not script.string:
            continue
        try:
            data = json.loads(script.string.strip())
            if isinstance(data, dict):
                schemas.append(data)
            elif isinstance(data, list):
                # Algunas páginas ponen un array de schemas en un solo script
                schemas.extend(item for item in data if isinstance(item, dict))
        except (json.JSONDecodeError, TypeError):
            logger.debug("Bloque JSON-LD inválido ignorado")
            continue

    return schemas


def _detect_services(html: str, keywords: list[str]) -> list[str]:
    """Busca keywords de servicios en el texto visible de la página.

    El matching es case-insensitive y busca la keyword completa como
    substring dentro del texto. No se descargan assets ni se siguen
    links a otras páginas.

    Args:
        html: Contenido HTML completo de la página.
        keywords: Lista de keywords a buscar (ej. ``IMMIGRATION_SERVICES``).

    Returns:
        Lista de keywords encontradas, en orden de aparición.
    """
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text().lower()

    found: list[str] = []
    seen: set[str] = set()

    for kw in keywords:
        kw_lower = kw.lower()
        if kw_lower not in seen and kw_lower in text:
            found.append(kw)
            seen.add(kw_lower)

    return found


def _check_legal_schema(schemas: list[dict[str, Any]]) -> bool:
    """Determina si alguno de los schemas JSON-LD es de tipo jurídico.

    Busca ``@type`` igual a ``LegalService`` o ``Attorney``, tanto en
    el nivel raíz de cada schema como dentro de una propiedad ``@graph``
    (usada por plugins SEO que agrupan múltiples schemas).

    Args:
        schemas: Lista de diccionarios schema.org extraídos de la página.

    Returns:
        ``True`` si se detectó al menos un schema jurídico.
    """
    for schema in schemas:
        # Caso directo: {"@type": "LegalService", ...}
        if schema.get("@type") in _LEGAL_SCHEMA_TYPES:
            return True

        # Caso @graph: {"@graph": [{"@type": "LegalService"}, ...]}
        graph = schema.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                if isinstance(item, dict) and item.get("@type") in _LEGAL_SCHEMA_TYPES:
                    return True

    return False
