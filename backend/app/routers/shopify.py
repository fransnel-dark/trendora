"""Endpoint d'analyse de boutique Shopify."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_store_quota
from app.database import get_session
from app.models import Profile, ShopifyStore
from app.schemas import (
    BulkTrackRequest,
    BulkTrackResponse,
    ShopifyAnalyzeRequest,
    ShopifyStoreOut,
    TrackedStoreOut,
    TrackStoreRequest,
)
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
    store.currency = data.get("currency")
    store.detected_apps = data["detected_apps"]
    store.collections = data["collections"]
    store.product_count = data["product_count"]
    store.best_sellers = data["best_sellers"]
    store.analyzed_at = datetime.now(timezone.utc)
    if existing is None:
        session.add(store)
    await session.flush()
    return store


@router.post("/track", response_model=TrackedStoreOut)
async def track_store(
    req: TrackStoreRequest,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Ajoute (ou retire) une boutique de l'annuaire parcouru par le radar.

    Ne consomme pas le quota d'analyses : suivre est un geste de
    configuration, pas une analyse.
    """
    domain = normalize_domain(req.domain)
    store = (
        await session.execute(select(ShopifyStore).where(ShopifyStore.domain == domain))
    ).scalar_one_or_none()

    if store is None:
        # Boutique jamais analysée : on crée une fiche minimale, le premier
        # passage du worker la remplira (nom, devise, nombre de produits).
        store = ShopifyStore(domain=domain)
        session.add(store)

    store.is_tracked = req.tracked
    if req.country:
        store.country = req.country.upper()
    if req.tracked and store.tracked_at is None:
        store.tracked_at = datetime.now(timezone.utc)

    await session.flush()
    return store


@router.get("/tracked", response_model=list[TrackedStoreOut])
async def list_tracked(
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """L'annuaire des boutiques suivies."""
    rows = (
        await session.execute(
            select(ShopifyStore)
            .where(ShopifyStore.is_tracked.is_(True))
            .order_by(ShopifyStore.domain)
        )
    ).scalars().all()
    return rows


@router.post("/track/bulk", response_model=BulkTrackResponse)
async def track_stores_bulk(
    req: BulkTrackRequest,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Ajoute plusieurs boutiques d'un coup, depuis un bloc de texte collé.

    La plateforme n'est pas détectée ici : la détection demande un appel
    réseau par boutique et ferait traîner la requête. Le premier passage du
    worker s'en charge, et corrige au passage les boutiques WooCommerce.
    """
    raw = req.domains.replace(",", "\n").replace(";", "\n").split("\n")
    out = BulkTrackResponse()
    seen: set[str] = set()

    for line in raw:
        line = line.strip()
        if not line:
            continue
        domain = normalize_domain(line)
        # Un domaine exploitable comporte au moins un point et pas d'espace.
        if not domain or "." not in domain or " " in domain:
            out.invalid.append(line)
            continue
        if domain in seen:
            continue
        seen.add(domain)

        store = (
            await session.execute(select(ShopifyStore).where(ShopifyStore.domain == domain))
        ).scalar_one_or_none()

        if store is not None and store.is_tracked:
            out.already.append(domain)
            continue

        if store is None:
            store = ShopifyStore(domain=domain)
            session.add(store)
        store.is_tracked = True
        store.tracked_at = store.tracked_at or datetime.now(timezone.utc)
        if req.country:
            store.country = req.country.upper()
        out.added.append(domain)

    await session.flush()
    return out
