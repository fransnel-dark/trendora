"""Radar produits — ce que vendent les boutiques suivies, trié par signal.

Remplace la recherche de publicités, inaccessible sur les marchés africains
(l'API Meta ne renvoie pas les pubs commerciales hors UE). Les produits sont
classés par le score calculé dans `services/product_scoring.py`.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Profile, ShopifyProduct, ShopifyStore
from app.schemas import RadarProductOut, RadarSearchResponse

router = APIRouter(prefix="/radar", tags=["radar"])

# Un produit repéré pour la première fois dans cette fenêtre est « nouveau ».
NEW_WINDOW_DAYS = 7


@router.get("/products", response_model=RadarSearchResponse)
async def search_products(
    query: str | None = None,
    category: str | None = None,
    country: str | None = None,
    min_score: int | None = None,
    only_new: bool = False,
    only_multi_store: bool = False,
    sort: str = Query("score", pattern="^(score|recent|stores|persistence)$"),
    page: int = 1,
    page_size: int = Query(24, le=60),
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Recherche multi-critères dans les produits des boutiques suivies."""
    new_since = date.today() - timedelta(days=NEW_WINDOW_DAYS)

    base = (
        select(ShopifyProduct, ShopifyStore)
        .join(ShopifyStore, ShopifyProduct.store_id == ShopifyStore.id)
        .where(ShopifyStore.is_tracked.is_(True))
    )

    if query:
        pattern = f"%{query.lower()}%"
        base = base.where(
            or_(
                func.lower(ShopifyProduct.title).like(pattern),
                func.lower(ShopifyProduct.product_key).like(pattern),
            )
        )
    if category:
        # La catégorie est déduite du titre au moment du scoring et rangée
        # dans `signals` : pas de colonne dédiée à maintenir en double.
        base = base.where(ShopifyProduct.signals["category"].astext == category)
    if country:
        base = base.where(ShopifyStore.country == country.upper())
    if min_score is not None:
        base = base.where(ShopifyProduct.winning_score >= min_score)
    if only_new:
        base = base.where(ShopifyProduct.first_seen_at >= new_since)
    if only_multi_store:
        base = base.where(ShopifyProduct.signals["stores_count"].as_integer() > 1)

    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0

    order = {
        "score": ShopifyProduct.winning_score.desc().nullslast(),
        "recent": ShopifyProduct.first_seen_at.desc().nullslast(),
        "stores": ShopifyProduct.signals["stores_count"].as_integer().desc().nullslast(),
        "persistence": ShopifyProduct.first_seen_at.asc().nullsfirst(),
    }[sort]

    rows = (
        await session.execute(
            base.order_by(order).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()

    results = []
    for p, store in rows:
        signals = p.signals or {}
        days_present = (
            (p.last_seen_at - p.first_seen_at).days
            if (p.first_seen_at and p.last_seen_at) else 0
        )
        results.append(RadarProductOut(
            id=p.id,
            store_id=p.store_id,
            store_domain=store.domain,
            store_country=store.country,
            title=p.title,
            handle=p.handle,
            image_url=p.image_url,
            price_min=float(p.price_min) if p.price_min is not None else None,
            price_max=float(p.price_max) if p.price_max is not None else None,
            currency=store.currency,
            variants_count=p.variants_count,
            first_seen_at=p.first_seen_at,
            last_seen_at=p.last_seen_at,
            days_present=days_present,
            crawl_count=p.crawl_count or 0,
            featured_count=p.featured_count or 0,
            stores_count=int(signals.get("stores_count") or 1),
            category=signals.get("category"),
            winning_score=p.winning_score,
            confidence=p.confidence,
            africa_potential=p.africa_potential,
            explanation=signals.get("explanation"),
            is_new=bool(p.first_seen_at and p.first_seen_at >= new_since),
            product_url=f"https://{store.domain}/products/{p.handle}" if p.handle else None,
        ))

    return RadarSearchResponse(total=total, page=page, page_size=page_size, results=results)
