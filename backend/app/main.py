"""Trendora API — point d'entrée FastAPI."""
import logging
import time
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.auth import get_current_user
from app.config import settings
from app.logging_config import init_sentry, setup_logging
from app.models import Profile
from app.routers import ads, ai_marketing, billing, products, radar, shopify, stats

setup_logging()
_sentry_active = init_sentry()
log = logging.getLogger("trendora")

app = FastAPI(
    title="Trendora API",
    description="Recherche de produits gagnants & d'annonces pour l'e-commerce africain.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    # FRONTEND_ORIGIN accepte plusieurs domaines séparés par des virgules
    # (ex. "https://trendora.vercel.app,http://localhost:3000").
    allow_origins=[o.strip() for o in settings.frontend_origin.split(",") if o.strip()],
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Attache un identifiant de requête + journalise méthode/chemin/statut/durée."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        log.exception(
            "requête en erreur",
            extra={"request_id": request_id, "method": request.method,
                   "path": request.url.path, "duration_ms": duration_ms},
        )
        raise
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    log.info(
        "requête",
        extra={"request_id": request_id, "method": request.method,
               "path": request.url.path, "status": response.status_code, "duration_ms": duration_ms},
    )
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(ads.router, prefix="/api")
app.include_router(shopify.router, prefix="/api")
app.include_router(ai_marketing.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(billing.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(radar.router, prefix="/api")


@app.get("/api/health", tags=["system"])
async def health():
    return {"status": "ok", "env": settings.environment, "sentry": _sentry_active}


@app.get("/api/me", tags=["system"])
async def me(user: Profile = Depends(get_current_user)):
    """Profil + quotas de l'utilisateur connecté."""
    return {
        "id": str(user.id),
        "email": user.email,
        "plan": user.plan,
        "country": user.country,
        "ai_credits_used": user.ai_credits_used,
        "ai_credits_limit": user.ai_credits_limit,
        "searches_used": user.searches_used or 0,
    }
