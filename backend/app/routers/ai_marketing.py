"""Endpoint IA Marketing : génère le pack et décrémente le quota."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_ai_credits
from app.database import get_session
from app.models import AIGeneration, Product, Profile
from app.schemas import AIMarketingRequest, AIMarketingResponse
from app.services.ai_service import generate_marketing

router = APIRouter(prefix="/ai", tags=["ia-marketing"])


@router.post("/marketing", response_model=AIMarketingResponse)
async def marketing(
    req: AIMarketingRequest,
    user: Profile = Depends(require_ai_credits),  # vérifie le quota
    session: AsyncSession = Depends(get_session),
):
    # Si un product_id est fourni, on hydrate le contexte depuis la DB
    if req.product_id and not req.product_name:
        product = await session.get(Product, req.product_id)
        if product is None:
            raise HTTPException(404, "Produit introuvable")
        req.product_name = product.name
        req.product_description = product.description
        req.category = product.category

    if not req.product_name:
        raise HTTPException(422, "Fournir product_id ou product_name.")

    try:
        data = await generate_marketing(req)
    except Exception as exc:
        # Erreurs fournisseur (clé absente/invalide, quota, réseau) : message clair
        # plutôt qu'une 500 opaque. La trace complète reste dans les logs serveur.
        name = type(exc).__name__
        if "Authentication" in name or "PermissionDenied" in name:
            raise HTTPException(
                502,
                "Clé API IA invalide ou absente. Renseignez ANTHROPIC_API_KEY "
                "(ou OPENAI_API_KEY avec AI_PROVIDER=openai) dans backend/.env, "
                "puis redémarrez le serveur.",
            )
        if "RateLimit" in name:
            raise HTTPException(502, "Quota du fournisseur IA atteint. Réessayez plus tard.")
        raise HTTPException(502, f"Le service IA n'a pas répondu ({name}). Réessayez.")

    tokens = data.pop("_tokens_used", 0)

    # Journalisation + quota
    session.add(AIGeneration(
        user_id=user.id,
        product_id=req.product_id,
        type="full_pack",
        input=req.model_dump(mode="json"),
        output=data,
        model=data.get("model"),
        tokens_used=tokens,
    ))
    user.ai_credits_used += 1

    return AIMarketingResponse(**data)
