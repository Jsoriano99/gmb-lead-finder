"""Centralised configuration for the GMB classifier.

All magic numbers, thresholds, weights and scraping settings live here.
No other module should hard-code values that affect classification logic.
"""

from __future__ import annotations

# ── N2 scoring thresholds ─────────────────────────────────────────────────────

SCORE_THRESHOLD_YELLOW = 40   # < 40 → 🟡 (MEJORABLE), ≥ 40 → 🟢 (OPTIMIZADA)

# ── Criterion weights (must sum to 100) ───────────────────────────────────────

WEIGHT_REVIEWS = 25
WEIGHT_RESPONSE_RATE = 20
WEIGHT_PHOTOS = 15
WEIGHT_SCHEMA = 15
WEIGHT_ADDRESS = 10
WEIGHT_CMS_ANALYTICS = 10
WEIGHT_SOCIAL = 5

# ── Review sub-weights ────────────────────────────────────────────────────────

REVIEW_COUNT_WEIGHT = 15
REVIEW_RATING_WEIGHT = 10
REVIEW_COUNT_MAX = 50       # 50+ reviews → full 15 points
REVIEW_RATING_MAX = 5.0

# ── Photos ────────────────────────────────────────────────────────────────────

PHOTOS_MAX = 10             # 10+ photos → full 15 points

# ── CMS / Analytics sub-weights ───────────────────────────────────────────────

CMS_WEIGHT = 5
ANALYTICS_WEIGHT = 5

# ── Social media ──────────────────────────────────────────────────────────────

SOCIAL_PER_PLATFORM = 2     # 2 points per detected social platform, max 5

# ── Web scraping settings ─────────────────────────────────────────────────────

SCRAPE_TIMEOUT = 5          # seconds — bail fast, scraping is non-blocking
SCRAPE_ONLY_LEVEL = "🟡"     # only scrape MEJORABLE listings

# ── Immigration lawyer rubric keywords ────────────────────────────────────────

IMMIGRATION_EXPECTED_CATEGORIES = [
    "immigration attorney",
    "abogado de inmigración",
    "abogado de extranjería",
    "law firm",
]

IMMIGRATION_TITLE_KEYWORDS = [
    "abogado",
    "letrado",
    "bufete",
    "lawyer",
    "attorney",
    "law firm",
    "legal",
    "extranjería",
    "inmigración",
    "immigration",
]

IMMIGRATION_SERVICES = [
    "residencia",
    "nacionalidad",
    "visado",
    "visa",
    "asilo",
    "refugio",
    "permiso de trabajo",
    "tarjeta comunitaria",
    "arraigo",
    "reagrupación familiar",
    "golden visa",
]
