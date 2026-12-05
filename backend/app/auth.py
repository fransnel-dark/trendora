"""Authentification — vérifie le JWT émis par Supabase Auth.

Deux formats de signature coexistent selon l'âge du projet Supabase :

  • Ancien  : HS256, secret partagé (« Legacy JWT Secret »).
  • Nouveau : ES256/RS256, clés asymétriques — la clé publique est exposée par
              le projet sur /auth/v1/.well-known/jwks.json (JWKS).

On essaie HS256 avec le secret si présent, sinon/ensuite on valide via le JWKS
(téléchargé une fois puis mis en cache ~1 h). `SUPABASE_URL` doit être renseigné
dans .env pour le chemin JWKS.
"""
import logging
import time
import uuid

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.models import Profile

log = logging.getLogger("trendora")

bearer = HTTPBearer(auto_error=True)

# Cache JWKS : {"keys":[...]} + horodatage du dernier fetch.
_jwks_cache: dict = {"keys": None, "fetched_at": 0.0}
_JWKS_TTL_SECONDS = 3600


async def _get_jwks() -> dict | None:
    """Récupère (avec cache) le JWKS du projet Supabase."""
    if not settings.supabase_url:
        return None
    now = time.time()
    if _jwks_cache["keys"] and now - _jwks_cache["fetched_at"] < _JWKS_TTL_SECONDS:
        return _jwks_cache["keys"]
    url = settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            jwks = resp.json()
        log.info("JWKS récupéré (%s clé(s)) depuis %s", len(jwks.get("keys", [])), url)
    except Exception as exc:
        # On journalise la cause exacte : sans ça, l'échec est invisible.
        log.error("JWKS INJOIGNABLE (%s) : %s: %s", url, type(exc).__name__, exc)
        _jwks_cache["fetched_at"] = now  # évite de re-tenter (et d'attendre) à chaque requête
        return _jwks_cache["keys"]
    _jwks_cache["keys"] = jwks
    _jwks_cache["fetched_at"] = now
    return jwks


def _decode_hs256(token: str) -> dict | None:
    """Tente la vérification HS256 avec le secret legacy. None si échec."""
    if not settings.supabase_jwt_secret:
        return None
    try:
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except JWTError:
        return None


def _decode_with_jwks(token: str, jwks: dict | None) -> dict | None:
    """Tente la vérification via les clés publiques du projet. None si échec."""
    if not jwks or not jwks.get("keys"):
        return None
    try:
        header = jwt.get_unverified_header(token)
    except JWTError:
        return None
    kid = header.get("kid")
    candidates = [k for k in jwks["keys"] if k.get("kid") == kid] or jwks["keys"]
    for key in candidates:
        alg = key.get("alg") or ("ES256" if key.get("kty") == "EC" else "RS256")
        try:
            return jwt.decode(token, key, algorithms=[alg], audience="authenticated")
        except JWTError:
            continue
    return None


async def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    session: AsyncSession = Depends(get_session),
) -> Profile:
    token = creds.credentials

    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except Exception:
        alg = "?"

    payload = _decode_hs256(token)
    if payload is None:
        jwks = await _get_jwks()
        payload = _decode_with_jwks(token, jwks)
        if payload is None:
            n = len((jwks or {}).get("keys", []))
            log.error(
                "TOKEN REJETE — algorithme=%s ; HS256(secret) a échoué ; "
                "JWKS: %s clé(s) disponible(s). "
                "Pistes : SUPABASE_JWT_SECRET obsolète, SUPABASE_URL absente, "
                "ou JWKS injoignable (voir le message JWKS ci-dessus).",
                alg, n,
            )
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalide ou expiré")

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalide ou expiré")

    profile = await session.get(Profile, user_id)
    if profile is None:
        # Le trigger Supabase crée normalement le profil ; filet de sécurité ici.
        profile = Profile(id=user_id, email=payload.get("email"))
        session.add(profile)
        await session.flush()
    return profile


async def require_ai_credits(user: Profile = Depends(get_current_user)) -> Profile:
    """Garde-fou quota : bloque si le user a épuisé ses crédits IA du mois."""
    if user.ai_credits_used >= user.ai_credits_limit:
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            f"Quota IA atteint ({user.ai_credits_limit}/mois). Passez à un plan supérieur.",
        )
    return user


async def require_search_quota(user: Profile = Depends(get_current_user)) -> Profile:
    """Garde-fou quota recherches : limite dérivée du plan (-1 = illimité)."""
    from app.services.billing import searches_limit_for

    limit = searches_limit_for(user.plan)
    if limit != -1 and (user.searches_used or 0) >= limit:
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            f"Quota de recherches atteint ({limit}/mois). Passez à un plan supérieur.",
        )
    return user


async def require_store_quota(user: Profile = Depends(get_current_user)) -> Profile:
    """Garde-fou quota d'analyses de boutique : limite dérivée du plan (-1 = illimité)."""
    from app.services.billing import store_analyses_limit_for

    limit = store_analyses_limit_for(user.plan)
    if limit != -1 and (user.store_analyses_used or 0) >= limit:
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            f"Quota d'analyses de boutique atteint ({limit}/mois). Passez à un plan supérieur.",
        )
    return user
