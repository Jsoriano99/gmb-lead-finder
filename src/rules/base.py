"""Interfaz abstracta para reglas de clasificación + helpers compartidos.

Define ``RubricRule`` (N1 eliminatorio), ``ScoringCriterion`` (N2 acumulativo)
y la clase abstracta ``RubricRules`` que cada rubro debe implementar.

También contiene las funciones de check y scoring que comparten
``ImmigrationRules`` y ``GenericRules``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable

from src.models import GmbListing
import src.config as cfg


# ── Data classes ───────────────────────────────────────────────────────────────


@dataclass
class RubricRule:
    """Una regla individual del nivel 1 (eliminatoria).

    Si el ``check`` retorna ``False``, el listing queda descartado (🔴).
    """

    name: str
    description: str
    check: Callable[[GmbListing], bool]


@dataclass
class ScoringCriterion:
    """Un criterio del nivel 2 (acumulativo).

    ``weight`` es el máximo de puntos que este criterio puede aportar.
    ``calculate`` debe retornar un float en el rango ``[0, weight]``.
    """

    name: str
    weight: float
    calculate: Callable[[GmbListing], float]


# ── Abstract base ──────────────────────────────────────────────────────────────


class RubricRules(ABC):
    """Interfaz base para reglas de clasificación por rubro.

    Cada rubro (inmigración, genérico, etc.) implementa esta interfaz
    definiendo sus filtros N1 y criterios N2.
    """

    @property
    @abstractmethod
    def rubric_name(self) -> str: ...

    @property
    @abstractmethod
    def level1_filters(self) -> list[RubricRule]: ...

    @property
    @abstractmethod
    def level2_criteria(self) -> list[ScoringCriterion]: ...


# ── Shared N1 filter check functions ───────────────────────────────────────────


def check_is_claimed(listing: GmbListing) -> bool:
    """Verifica que el listing esté reclamado por el propietario."""
    return listing.is_claimed is True


def check_has_schema_or_noweb(listing: GmbListing) -> bool:
    """Pasa si no tiene web; si tiene web, debe tener structured data.

    Lógica:
        - Sin website → pasa automáticamente (no hay nada que verificar).
        - Con website → requiere ``digital_presence.has_structured_data == True``.
    """
    if not listing.web_site:
        return True
    dp = listing.digital_presence
    if dp is not None and dp.has_structured_data is True:
        return True
    return False


# ── Shared N2 scoring functions ────────────────────────────────────────────────


def calc_reviews(listing: GmbListing) -> float:
    """Puntuación de reviews: count (max 15) + rating (max 10)."""
    count_pts = min(listing.review_count / cfg.REVIEW_COUNT_MAX, 1.0) * cfg.REVIEW_COUNT_WEIGHT
    rating_pts = min(listing.review_rating / cfg.REVIEW_RATING_MAX, 1.0) * cfg.REVIEW_RATING_WEIGHT
    return count_pts + rating_pts


def calc_response_rate(listing: GmbListing) -> float:
    """Puntuación de tasa de respuesta del owner (0-20).

    ``response_rate`` viene como 0.0-1.0; si es ``None`` → 0 puntos.
    """
    stats = listing.owner_response_stats
    if stats is None:
        return 0.0
    rate = stats.response_rate
    if rate is None:
        return 0.0
    return rate * float(cfg.WEIGHT_RESPONSE_RATE)


def calc_photos(listing: GmbListing) -> float:
    """Puntuación por cantidad de imágenes (max 15)."""
    return min(len(listing.images) / cfg.PHOTOS_MAX, 1.0) * float(cfg.WEIGHT_PHOTOS)


def calc_schema(listing: GmbListing) -> float:
    """Puntuación por structured data (0 o 15).

    Si no tiene web → 0 (no aplica). Si tiene web y schema → 15.
    """
    if not listing.web_site:
        return 0.0
    dp = listing.digital_presence
    if dp is not None and dp.has_structured_data is True:
        return float(cfg.WEIGHT_SCHEMA)
    return 0.0


def calc_address(listing: GmbListing) -> float:
    """Puntuación por tener dirección (0 o 10)."""
    if listing.address:
        return float(cfg.WEIGHT_ADDRESS)
    return 0.0


def calc_cms_analytics(listing: GmbListing) -> float:
    """Puntuación por CMS y analytics detectados (max 10).

    Revisa tanto ``digital_presence`` como ``website_tech`` porque Apify
    puede reportar estas detecciones en cualquiera de los dos campos.
    """
    points = 0.0

    # ── CMS detection ───────────────────────────────────────────────────────
    cms_found = False
    dp = listing.digital_presence
    if dp is not None and dp.cms_detected is True:
        cms_found = True
    wt = listing.website_tech
    if not cms_found and wt is not None and wt.cms and len(wt.cms) > 0:
        cms_found = True
    if cms_found:
        points += float(cfg.CMS_WEIGHT)

    # ── Analytics detection ─────────────────────────────────────────────────
    analytics_found = False
    if dp is not None and dp.has_analytics is True:
        analytics_found = True
    if not analytics_found and wt is not None and wt.analytics and len(wt.analytics) > 0:
        analytics_found = True
    if analytics_found:
        points += float(cfg.ANALYTICS_WEIGHT)

    return points


def calc_social(listing: GmbListing) -> float:
    """Puntuación por plataformas sociales detectadas (max 5).

    Cada plataforma suma ``SOCIAL_PER_PLATFORM`` (2) puntos, tope 5.
    """
    dp = listing.digital_presence
    if dp is None:
        return 0.0
    count = dp.social_platforms_count
    if count is None:
        return 0.0
    return min(count * cfg.SOCIAL_PER_PLATFORM, float(cfg.WEIGHT_SOCIAL))
