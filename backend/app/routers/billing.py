"""Monétisation : plans, abonnement/usage, paiement (Mobile Money), webhooks signés.

Le paiement se fait sur la page hébergée du fournisseur (Wave/Orange Money via
Paystack ou Flutterwave). Trendora ne manipule aucune donnée de carte : on
initialise une session (→ URL de redirection) puis on reçoit un webhook *signé*
qui déclenche la mise à niveau du plan.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.config import settings
from app.database import get_session
from app.models import Payment, Profile
from app.services import billing

router = APIRouter(prefix="/billing", tags=["billing"])


class CheckoutRequest(BaseModel):
    plan: str
    provider: str


@router.get("/plans")
async def list_plans(user: Profile = Depends(get_current_user)):
    """Catalogue des plans (avec le plan courant marqué) et fournisseurs configurés."""
    plans = [{**billing.PLANS[pid], "current": user.plan == pid} for pid in billing.PLAN_ORDER]
    return {
        "plans": plans,
        "providers": billing.available_providers(),
        "currency": settings.billing_currency,
    }


@router.get("/subscription")
async def subscription(user: Profile = Depends(get_current_user)):
    """Plan courant + consommation des quotas du mois."""
    plan = billing.get_plan(user.plan) or billing.PLANS["free"]
    return {
        "plan": user.plan,
        "plan_name": plan["name"],
        "ai_credits_used": user.ai_credits_used,
        "ai_credits_limit": user.ai_credits_limit,
        "searches_used": user.searches_used or 0,
        "searches_limit": plan["searches"],          # -1 = illimité
        "store_analyses_used": user.store_analyses_used or 0,
        "store_analyses_limit": plan["store_analyses"],
    }


@router.post("/checkout")
async def checkout(
    body: CheckoutRequest,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Initialise un paiement et renvoie l'URL hébergée du fournisseur."""
    if body.plan not in billing.PLANS or body.plan == "free":
        raise HTTPException(422, "Plan payant invalide.")
    provider = billing.get_provider(body.provider)
    if provider is None:
        raise HTTPException(422, f"Fournisseur inconnu : {body.provider}")
    if not provider.configured:
        raise HTTPException(503, f"Fournisseur {body.provider} non configuré (clés manquantes).")

    base = settings.app_base_url.rstrip("/")
    success_url = f"{base}/parametres?paiement=succes"
    cancel_url = f"{base}/parametres?paiement=annule"
    try:
        url = await provider.init_checkout(
            plan_id=body.plan, profile=user, success_url=success_url, cancel_url=cancel_url
        )
    except Exception as exc:
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        if status_code in (401, 403):
            raise HTTPException(
                502,
                f"Clé {body.provider} invalide. Vérifiez la clé secrète dans backend/.env "
                "(mode test : sk_test_… / FLWSECK_TEST-…), puis redémarrez le serveur.",
            )
        raise HTTPException(502, f"Échec de l'initialisation du paiement : {type(exc).__name__}")
    return {"checkout_url": url, "provider": body.provider}


@router.post("/webhook/{provider_name}")
async def webhook(
    provider_name: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Reçoit l'événement signé du fournisseur et applique l'upgrade.

    Non authentifié (serveur-à-serveur) mais la **signature est vérifiée** :
    seule une notification authentique du fournisseur peut changer un plan.
    """
    provider = billing.get_provider(provider_name)
    if provider is None:
        raise HTTPException(404, "Fournisseur inconnu")

    raw = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    event = provider.verify_webhook(headers, raw)
    if event is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Signature invalide ou événement ignoré")

    # Idempotence : une référence déjà traitée n'est pas ré-appliquée.
    ref = event.get("reference")
    if ref:
        existing = (
            await session.execute(select(Payment).where(Payment.reference == ref))
        ).scalars().first()
        if existing:
            return {"ok": True, "duplicate": True}

    user_id, plan = event.get("user_id"), event.get("plan")
    if not user_id or plan not in billing.PLANS:
        raise HTTPException(422, "Métadonnées de paiement incomplètes")

    profile = await session.get(Profile, UUID(user_id))
    if profile is None:
        raise HTTPException(404, "Profil introuvable")

    billing.apply_plan_to_profile(profile, plan)
    session.add(Payment(
        user_id=profile.id,
        provider=event["provider"],
        reference=ref,
        plan=plan,
        amount=event.get("amount"),
        currency=event.get("currency"),
        status="success",
        raw=event.get("raw"),
    ))
    return {"ok": True, "plan": plan}
