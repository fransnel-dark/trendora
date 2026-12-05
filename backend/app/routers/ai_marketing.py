"""Endpoint IA Marketing : génère le pack et décrémente le quota."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_ai_credits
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


@router.get("/history")
async def history(
    limit: int = Query(20, le=50),
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Packs marketing déjà générés par l'utilisateur, du plus récent au plus ancien.

    Les générations étaient journalisées sans aucun moyen de les relire : un
    utilisateur qui paie des crédits doit pouvoir retrouver ses packs.
    """
    rows = (
        await session.execute(
            select(AIGeneration)
            .where(AIGeneration.user_id == user.id)
            .order_by(AIGeneration.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()

    return [
        {
            "id": str(r.id),
            "created_at": r.created_at,
            "model": r.model,
            "tokens_used": r.tokens_used,
            # Le nom du produit vient de la requête d'origine.
            "product_name": (r.input or {}).get("product_name") or (r.output or {}).get("product"),
            "target_country": (r.input or {}).get("target_country"),
            "tone": (r.input or {}).get("tone"),
            "pack": r.output,
        }
        for r in rows
    ]
