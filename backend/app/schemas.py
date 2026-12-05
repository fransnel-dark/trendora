"""Schémas Pydantic : contrats d'entrée/sortie de l'API."""
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# ─────────────────────────── ADS ───────────────────────────
AFRICA_COUNTRIES = ["SN", "CI", "CM", "CG", "ML", "BF", "MA", "BJ", "TG", "GA", "GN"]


class AdSearchParams(BaseModel):
    query: str | None = None
    country: str | None = None              # 'SN', 'CI', ...
    language: str | None = None             # 'fr', 'wo', ...
    category: str | None = None
    africa_only: bool = False
    min_score: int | None = None
    min_days_active: int | None = None
    sort: str = "score"                     # 'score' | 'recent' | 'days_active'
    page: int = 1
    page_size: int = Field(default=20, le=50)


class AdOut(BaseModel):
    id: UUID
    platform: str
    page_name: str | None = None
    headline: str | None = None
    body_text: str | None = None
    cta_text: str | None = None
    media_type: str | None = None
    media_url: str | None = None
    thumbnail_url: str | None = None
    landing_url: str | None = None
    shopify_domain: str | None = None
    countries: list[str] = []
    languages: list[str] = []
    first_seen_at: date | None = None
    last_seen_at: date | None = None
    days_active: int | None = None
    variants_count: int = 1
    winning_score: int | None = None
    confidence: str | None = None
    africa_potential: int | None = None
    category: str | None = None

    model_config = ConfigDict(from_attributes=True)


class AdSearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    results: list[AdOut]


# ─────────────────────────── SCORING ───────────────────────────
class ScoreBreakdown(BaseModel):
    winning_score: int
    confidence: str
    africa_potential: int
    components: dict[str, float]            # détail transparent du calcul
    explanation: str


# ─────────────────────────── SHOPIFY ───────────────────────────
class ShopifyAnalyzeRequest(BaseModel):
    url: str


class ShopifyProductOut(BaseModel):
    title: str
    handle: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    image_url: str | None = None
    position: int | None = None


class ShopifyStoreOut(BaseModel):
    domain: str
    store_name: str | None = None
    theme_name: str | None = None
    currency: str | None = None
    detected_apps: list[str] = []
    product_count: int | None = None
    collections: list = []
    best_sellers: list[ShopifyProductOut] = []
    analyzed_at: datetime | None = None


# ─────────────────────────── IA MARKETING ───────────────────────────
class AIMarketingRequest(BaseModel):
    product_id: UUID | None = None
    product_name: str | None = None         # si pas d'id, on génère depuis un nom libre
    product_description: str | None = None
    category: str | None = None
    target_country: str = "SN"
    language: str = "fr"
    tone: str = "direct"                    # 'direct' | 'emotionnel' | 'humoristique'
    angles_wanted: list[str] | None = None  # sous-ensemble d'angles souhaités
    local_language: str | None = None       # 'wolof' | 'nouchi' : variations locales optionnelles


class MarketingAngle(BaseModel):
    name: str
    rationale: str
    audience: str


class AdScript(BaseModel):
    angle: str
    hook: str
    probleme: str
    solution: str
    promesse: str
    cta: str
    duree_estimee_sec: int | None = None


class FacebookAd(BaseModel):
    primary_text: str
    headline: str
    description: str


class LocalVariation(BaseModel):
    language: str                            # 'Wolof' | 'Nouchi'
    hooks: list[str] = []
    cta: str | None = None


class AIMarketingResponse(BaseModel):
    product: str
    angles: list[MarketingAngle]
    scripts: list[AdScript]
    facebook_ads: list[FacebookAd]
    tiktok_hooks: list[str]
    whatsapp_message: str = ""               # message de vente prêt à envoyer (canal clé en Afrique)
    local_variations: list[LocalVariation] = []
    compliance_note: str
    model: str


# ─────────────────────────── FAVORIS ───────────────────────────
class ProductOut(BaseModel):
    id: UUID
    name: str
    slug: str | None = None
    category: str | None = None
    suggested_price: float | None = None
    images: list[str] = []
    trend_score: int | None = None

    model_config = ConfigDict(from_attributes=True)


class FavoriteOut(BaseModel):
    id: UUID
    note: str | None = None
    created_at: datetime
    ad: AdOut | None = None
    product: ProductOut | None = None


# ─────────────────────────── BIBLIOTHÈQUE PRODUITS ───────────────────────────
class ProductLibraryItem(BaseModel):
    """Carte produit dans la bibliothèque (liste)."""
    id: UUID
    name: str
    slug: str | None = None
    category: str | None = None
    description: str | None = None
    suggested_price: float | None = None
    cost_price: float | None = None
    images: list[str] = []
    trend_score: int | None = None
    angles_count: int = 0
    scripts_count: int = 0
    related_count: int = 0


class ProductDetailOut(BaseModel):
    """Fiche produit complète : contenu marketing pré-généré + pubs similaires."""
    id: UUID
    name: str
    slug: str | None = None
    category: str | None = None
    description: str | None = None
    cost_price: float | None = None
    suggested_price: float | None = None
    images: list[str] = []
    videos: list[str] = []
    marketing_angles: list[dict] = []        # [{name, rationale, audience}]
    ad_scripts: list[dict] = []              # [{angle, hook, probleme, solution, promesse, cta}]
    related_ads: list[AdOut] = []
    trend_score: int | None = None


# ─────────────────────────── RADAR PRODUITS ───────────────────────────
class TrackStoreRequest(BaseModel):
    """Ajoute une boutique à l'annuaire suivi (ou la retire)."""
    domain: str
    country: str | None = None     # code ISO, ex. 'SN'
    tracked: bool = True


class TrackedStoreOut(BaseModel):
    id: UUID
    domain: str
    store_name: str | None = None
    country: str | None = None
    is_tracked: bool
    product_count: int | None = None
    crawl_count: int = 0
    last_crawled_at: datetime | None = None
    detected_apps: list[str] = []

    model_config = ConfigDict(from_attributes=True)


class RadarProductOut(BaseModel):
    """Un produit repéré sur une boutique suivie."""
    id: UUID
    store_id: UUID
    store_domain: str | None = None
    store_country: str | None = None
    title: str | None = None
    handle: str | None = None
    image_url: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    currency: str | None = None
    variants_count: int | None = None
    first_seen_at: date | None = None
    last_seen_at: date | None = None
    days_present: int = 0
    crawl_count: int = 0
    featured_count: int = 0
    stores_count: int = 1
    category: str | None = None
    winning_score: int | None = None
    confidence: str | None = None
    africa_potential: int | None = None
    explanation: str | None = None
    is_new: bool = False
    product_url: str | None = None


class RadarSearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    results: list[RadarProductOut]


class BulkTrackRequest(BaseModel):
    """Ajout groupé : un bloc de texte collé, un domaine par ligne.

    On accepte le copier-coller brut (retours à la ligne, virgules, URLs
    complètes) plutôt que d'imposer un format : l'amorçage de l'annuaire
    doit prendre une minute, pas dix.
    """
    domains: str
    country: str | None = None


class BulkTrackResponse(BaseModel):
    added: list[str] = []        # nouvellement suivies
    already: list[str] = []      # déjà dans l'annuaire
    invalid: list[str] = []      # lignes inexploitables
