"""Pydantic models for GMB listing classification and enrichment.

All models use Optional fields liberally because Apify exports frequently return
null/missing values for non-required fields. Defaults are safe zero-values.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ── Nested / auxiliary models ─────────────────────────────────────────────────


class OwnerResponseStats(BaseModel):
    """Owner engagement stats from reviews."""

    response_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    total_responses: Optional[int] = Field(default=None, ge=0)
    total_reviews_analyzed: Optional[int] = Field(default=None, ge=0)


class DigitalPresence(BaseModel):
    """Website-level digital presence indicators."""

    score: Optional[int] = None
    has_ssl: Optional[bool] = None
    has_mobile_viewport: Optional[bool] = None
    has_analytics: Optional[bool] = None
    has_structured_data: Optional[bool] = None
    cms_detected: Optional[bool] = None
    social_platforms_count: Optional[int] = None


class WebsiteTech(BaseModel):
    """Detected technologies on the listing's website."""

    cms: Optional[list[str]] = None
    ecommerce: Optional[list[str]] = None
    booking: Optional[list[str]] = None
    analytics: Optional[list[str]] = None
    payment: Optional[list[str]] = None


class ListingAddress(BaseModel):
    """Structured address for a GMB listing."""

    borough: Optional[str] = None
    street: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None


# ── Core listing model ────────────────────────────────────────────────────────


class GmbListing(BaseModel):
    """A single Google My Business listing as exported by Apify Web Harvester."""

    title: str
    category: str
    categories: list[str] = Field(default_factory=list)
    is_claimed: bool = False
    web_site: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    complete_address: Optional[ListingAddress] = None
    review_count: int = 0
    review_rating: float = 0.0
    reviews_per_rating: Optional[dict] = None
    owner_response_stats: Optional[OwnerResponseStats] = None
    images: list = Field(default_factory=list)
    open_hours: Optional[dict] = None
    status: Optional[str] = None
    description: Optional[str] = None
    price_range: Optional[str] = None
    link: Optional[str] = None
    place_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timezone: Optional[str] = None
    is_recently_opened: Optional[bool] = None
    digital_presence: Optional[DigitalPresence] = None
    website_tech: Optional[WebsiteTech] = None
    social_media: Optional[dict] = None
    emails: Optional[list[str]] = None
    lead_score: Optional[int] = None
    review_keywords: Optional[list[dict]] = None


# ── Classification pipeline models ────────────────────────────────────────────


class FilterResult(BaseModel):
    """Result of a single N1 elimination filter."""

    name: str
    passed: bool
    description: str


class ClassificationScore(BaseModel):
    """Breakdown of N2 scoring (0-100)."""

    total: float  # 0-100
    breakdown: dict[str, float]  # criterio -> puntos


class ClassificationResult(BaseModel):
    """Final classification for a single listing."""

    level: str                # "🔴" | "🟡" | "🟢"
    passed_filters: bool
    filter_results: list[FilterResult] = Field(default_factory=list)
    score: Optional[ClassificationScore] = None  # None for 🔴
    enriched: bool = False


# ── Enrichment model ──────────────────────────────────────────────────────────


class EnrichmentResult(BaseModel):
    """Result of optional web scraping enrichment for 🟡 listings."""

    success: bool
    has_legal_schema: bool = False
    services_mentioned: list[str] = Field(default_factory=list)
    contact_verified: bool = False
    error: Optional[str] = None
