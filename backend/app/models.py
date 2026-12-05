"""Modèles ORM (miroir du schéma SQL). Le DDL fait foi : voir db/schema.sql."""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY, ENUM, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


# Types énumérés définis dans db/schema.sql. create_type=False : SQLAlchemy ne
# tente pas de les recréer, mais il génère le bon cast (ex. $1::ad_platform).
# Sans ça, il enverrait ::VARCHAR et PostgreSQL refuserait l'écriture.
PlanTier = ENUM("free", "starter", "pro", "agency", name="plan_tier", create_type=False)
AdPlatform = ENUM("facebook", "instagram", "tiktok", "messenger", "audience_network",
                  name="ad_platform", create_type=False)
ProductCategory = ENUM("sante", "beaute", "maison", "automobile", "fitness", "mode",
                       "tech", "autre", name="product_category", create_type=False)
GenerationType = ENUM("script", "angle", "facebook_ad", "tiktok_hook", "pack",
                      name="generation_type", create_type=False)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    email: Mapped[str | None] = mapped_column(Text)
    full_name: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str] = mapped_column(Text, default="SN")
    plan: Mapped[str] = mapped_column(PlanTier, default="free")
    ai_credits_used: Mapped[int] = mapped_column(Integer, default=0)
    ai_credits_limit: Mapped[int] = mapped_column(Integer, default=15)
    searches_used: Mapped[int] = mapped_column(Integer, default=0)
    store_analyses_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Ad(Base):
    __tablename__ = "ads"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    external_id: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str] = mapped_column(AdPlatform, default="facebook")
    page_name: Mapped[str | None] = mapped_column(Text)
    page_id: Mapped[str | None] = mapped_column(Text)
    headline: Mapped[str | None] = mapped_column(Text)
    body_text: Mapped[str | None] = mapped_column(Text)
    cta_text: Mapped[str | None] = mapped_column(Text)
    media_type: Mapped[str | None] = mapped_column(Text)
    media_url: Mapped[str | None] = mapped_column(Text)
    thumbnail_url: Mapped[str | None] = mapped_column(Text)
    landing_url: Mapped[str | None] = mapped_column(Text)
    shopify_domain: Mapped[str | None] = mapped_column(Text)
    countries: Mapped[list[str]] = mapped_column(PG_ARRAY(Text), default=list)
    languages: Mapped[list[str]] = mapped_column(PG_ARRAY(Text), default=list)
    first_seen_at: Mapped[date | None] = mapped_column(Date)
    last_seen_at: Mapped[date | None] = mapped_column(Date)
    days_active: Mapped[int | None] = mapped_column(Integer)  # colonne générée côté DB
    variants_count: Mapped[int] = mapped_column(Integer, default=1)
    reactions_count: Mapped[int] = mapped_column(Integer, default=0)
    comments_count: Mapped[int] = mapped_column(Integer, default=0)
    shares_count: Mapped[int] = mapped_column(Integer, default=0)
    winning_score: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[str | None] = mapped_column(Text)
    africa_potential: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(ProductCategory, default="autre")
    raw: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str | None] = mapped_column(Text, unique=True)
    category: Mapped[str] = mapped_column(ProductCategory, default="autre")
    description: Mapped[str | None] = mapped_column(Text)
    cost_price: Mapped[float | None] = mapped_column(Numeric(10, 2))
    suggested_price: Mapped[float | None] = mapped_column(Numeric(10, 2))
    images: Mapped[list[str]] = mapped_column(PG_ARRAY(Text), default=list)
    videos: Mapped[list[str]] = mapped_column(PG_ARRAY(Text), default=list)
    marketing_angles: Mapped[list] = mapped_column(JSONB, default=list)
    ad_scripts: Mapped[list] = mapped_column(JSONB, default=list)
    related_ad_ids: Mapped[list] = mapped_column(PG_ARRAY(UUID(as_uuid=True)), default=list)
    trend_score: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ShopifyStore(Base):
    __tablename__ = "shopify_stores"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    domain: Mapped[str] = mapped_column(Text, unique=True)
    store_name: Mapped[str | None] = mapped_column(Text)
    theme_name: Mapped[str | None] = mapped_column(Text)
    theme_id: Mapped[str | None] = mapped_column(Text)
    currency: Mapped[str | None] = mapped_column(Text)
    detected_apps: Mapped[list[str]] = mapped_column(PG_ARRAY(Text), default=list)
    collections: Mapped[list] = mapped_column(JSONB, default=list)
    product_count: Mapped[int | None] = mapped_column(Integer)
    best_sellers: Mapped[list] = mapped_column(JSONB, default=list)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    raw: Mapped[dict | None] = mapped_column(JSONB)
    # Annuaire : boutiques parcourues périodiquement par le worker
    country: Mapped[str | None] = mapped_column(Text)
    # 'shopify' | 'woocommerce' — le nom de la table est historique.
    platform: Mapped[str] = mapped_column(Text, default="shopify")
    is_tracked: Mapped[bool] = mapped_column(Boolean, default=False)
    tracked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    crawl_count: Mapped[int] = mapped_column(Integer, default=0)


class ShopifyProduct(Base):
    """Un produit d'une boutique suivie, enrichi à chaque passage du worker.

    La série temporelle est compressée en compteurs (first/last_seen_at,
    crawl_count, featured_count, variants_first) plutôt que stockée en
    snapshots : largement suffisant pour les signaux du radar, et tenable
    sur le plan gratuit de Supabase.
    """
    __tablename__ = "shopify_products"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    store_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("shopify_stores.id", ondelete="CASCADE"))
    shopify_id: Mapped[int | None] = mapped_column(BigInteger)
    title: Mapped[str | None] = mapped_column(Text)
    handle: Mapped[str | None] = mapped_column(Text)
    price_min: Mapped[float | None] = mapped_column(Numeric(10, 2))
    price_max: Mapped[float | None] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int | None] = mapped_column(Integer)
    variants_count: Mapped[int | None] = mapped_column(Integer)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Signaux du radar
    product_key: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[date | None] = mapped_column(Date)
    last_seen_at: Mapped[date | None] = mapped_column(Date)
    crawl_count: Mapped[int] = mapped_column(Integer, default=0)
    featured_count: Mapped[int] = mapped_column(Integer, default=0)
    variants_first: Mapped[int | None] = mapped_column(Integer)
    winning_score: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[str | None] = mapped_column(Text)
    africa_potential: Mapped[int | None] = mapped_column(Integer)
    signals: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AIGeneration(Base):
    __tablename__ = "ai_generations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(GenerationType)
    input: Mapped[dict | None] = mapped_column(JSONB)
    output: Mapped[dict | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(Text)
    tokens_used: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Favorite(Base):
    __tablename__ = "favorites"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"))
    ad_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ads.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(Text)            # 'paystack' | 'flutterwave' | 'stripe'
    reference: Mapped[str | None] = mapped_column(Text)    # référence/tx_ref du fournisseur
    plan: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[int | None] = mapped_column(BigInteger)
    currency: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="success")
    raw: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
