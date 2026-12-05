"""Endpoints publicités : recherche, filtres (dont Afrique), scoring."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_search_quota
from app.database import get_session
from app.models import Ad, Profile
from app.schemas import (
    AdSearchParams,
    AdSearchResponse,
    ScoreBreakdown,
)
from app.services.scoring import AFRICA_COUNTRIES, AdSignals, compute_score

router = APIRouter(prefix="/ads", tags=["ads"])


@router.post("/search", response_model=AdSearchResponse)
async def search_ads(
    params: AdSearchParams,
    user: Profile = Depends(require_search_quota),
    session: AsyncSession = Depends(get_session),
):
    """Recherche multi-critères dans la bibliothèque de publicités."""
    # Décompte de la recherche dans le quota mensuel du plan.
    user.searches_used = (user.searches_used or 0) + 1

    stmt = select(Ad)

    # Texte : recherche insensible aux accents sur le texte + le nom de page
    if params.query:
        like = f"%{params.query.lower()}%"
        stmt = stmt.where(
            func.lower(func.unaccent(func.coalesce(Ad.body_text, "")
                                     + " " + func.coalesce(Ad.page_name, ""))).like(
                func.unaccent(like)
            )
        )

    if params.category:
        stmt = stmt.where(Ad.category == params.category)
    if params.min_score is not None:
        stmt = stmt.where(Ad.winning_score >= params.min_score)
    if params.min_days_active is not None:
        stmt = stmt.where(Ad.days_active >= params.min_days_active)

    # FILTRE AFRIQUE — l'avantage concurrentiel
    if params.country:
        stmt = stmt.where(Ad.countries.any(params.country))
    elif params.africa_only:
        stmt = stmt.where(Ad.countries.overlap(list(AFRICA_COUNTRIES)))

    if params.language:
        stmt = stmt.where(Ad.languages.any(params.language))

    # Tri
    order = {
        "score": Ad.winning_score.desc().nullslast(),
        "recent": Ad.first_seen_at.desc().nullslast(),
        "days_active": Ad.days_active.desc().nullslast(),
    }.get(params.sort, Ad.winning_score.desc().nullslast())
    stmt = stmt.order_by(order)

    # Total + pagination
    total = (await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    offset = (params.page - 1) * params.page_size
    rows = (await session.execute(stmt.offset(offset).limit(params.page_size))).scalars().all()

    return AdSearchResponse(
        total=total, page=params.page, page_size=params.page_size, results=rows
    )


@router.get("/{ad_id}/score", response_model=ScoreBreakdown)
async def score_ad(
    ad_id: str,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """(Re)calcule le score gagnant d'une publicité, avec le détail transparent."""
    ad = await session.get(Ad, ad_id)
    if ad is None:
        raise HTTPException(404, "Publicité introuvable")

    signals = AdSignals(
        days_active=ad.days_active or 0,
        reactions=ad.reactions_count or 0,
        comments=ad.comments_count or 0,
        shares=ad.shares_count or 0,
        variants=ad.variants_count or 1,
        countries=ad.countries or [],
        category=ad.category,
    )
    result = compute_score(signals)

    # Mise en cache du score sur la ligne
    ad.winning_score = result["winning_score"]
    ad.confidence = result["confidence"]
    ad.africa_potential = result["africa_potential"]

    return ScoreBreakdown(**result)
