"""Statistiques du tableau de bord — calculées en base, jamais inventées."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Ad, AIGeneration, Profile, ShopifyStore
from app.schemas import AFRICA_COUNTRIES, AdOut
from app.services.billing import PLANS

router = APIRouter(prefix="/stats", tags=["statistiques"])

# Seuil à partir duquel une publicité est considérée « gagnante ».
WINNING_THRESHOLD = 70


@router.get("/overview")
async def overview(
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Chiffres de la page d'accueil : volume suivi, produits gagnants, quotas."""
    africa = Ad.countries.overlap(AFRICA_COUNTRIES)
    last_week = date.today() - timedelta(days=7)

    ads_total = await session.scalar(select(func.count()).select_from(Ad).where(africa))
    ads_new_7d = await session.scalar(
        select(func.count()).select_from(Ad).where(africa, Ad.first_seen_at >= last_week)
    )
    winning_count = await session.scalar(
        select(func.count()).select_from(Ad).where(africa, Ad.winning_score >= WINNING_THRESHOLD)
    )
    stores_analyzed = await session.scalar(select(func.count()).select_from(ShopifyStore))
    generations_total = await session.scalar(
        select(func.count()).select_from(AIGeneration).where(AIGeneration.user_id == user.id)
    )

    top = (
        await session.execute(
            select(Ad)
            .where(africa)
            .order_by(Ad.winning_score.desc().nullslast(), Ad.days_active.desc().nullslast())
            .limit(5)
        )
    ).scalars().all()
    top_ads = [AdOut.model_validate(a) for a in top]

    plan = PLANS.get(user.plan) or PLANS["free"]

    return {
        "ads_total": ads_total or 0,
        "ads_new_7d": ads_new_7d or 0,
        "winning_count": winning_count or 0,
        "stores_analyzed": stores_analyzed or 0,
        "generations_total": generations_total or 0,
        "ai_credits_used": user.ai_credits_used,
        "ai_credits_limit": user.ai_credits_limit,
        "plan": user.plan,
        "plan_name": plan["name"],
        # La première du classement alimente la jauge « produit gagnant du jour ».
        "best_ad": top_ads[0] if top_ads else None,
        "top_ads": top_ads,
    }
