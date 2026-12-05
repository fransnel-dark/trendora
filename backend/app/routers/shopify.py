"""Endpoint d'analyse de boutique Shopify."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_store_quota
from app.database import get_session
from app.models import Profile, ShopifyStore
from app.schemas import ShopifyAnalyzeRequest, ShopifyStoreOut
from app.services.shopify_analyzer import analyze_store, normalize_domain

router = APIRouter(prefix="/shopify", tags=["shopify"])

CACHE_TTL = timedelta(hours=24)


@router.post("/analyze", response_model=ShopifyStoreOut)
async def analyze(
    req: ShopifyAnalyzeRequest,
    user: Profile = Depends(require_store_quota),
    session: AsyncSession = Depends(get_session),
):
    domain = normalize_domain(req.url)

    # Cache : on ne re-scrape pas une boutique analysée il y a < 24h
    existing = (
        await session.execute(select(ShopifyStore).where(ShopifyStore.domain == domain))
    ).scalar_one_or_none()
    if existing and existing.analyzed_at and (
        datetime.now(timezone.utc) - existing.analyzed_at < CACHE_TTL
    ):
        return existing

    # Seule une analyse réelle décompte du quota : un résultat servi depuis
    # le cache (ci-dessus) ne coûte rien à l'utilisateur.
    user.store_analyses_used = (user.store_analyses_used or 0) + 1

    try:
        data = await analyze_store(req.url)
    except ValueError as e:
        raise HTTPException(422, str(e))

    store = existing or ShopifyStore(domain=domain)
    store.store_name = data["store_name"]
    store.theme_name = data["theme_name"]
    store.theme_id = data["theme_id"]
    store.detected_apps = data["detected_apps"]
    store.collections = data["collections"]
    store.product_count = data["product_count"]
    store.best_sellers = data["best_sellers"]
    store.analyzed_at = datetime.now(timezone.utc)
    if existing is None:
        session.add(store)
    await session.flush()
    return store
