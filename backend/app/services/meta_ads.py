"""Collecte des publicités — Meta Ad Library.

⚠️ IMPORTANT — sources de données & conformité
================================================
La Meta Ad Library (https://www.facebook.com/ads/library/) est un outil de
TRANSPARENCE public conçu par Meta. Deux voies d'accès :

1) API officielle (`graph.facebook.com/.../ads_archive`) — VOIE RECOMMANDÉE.
   • Stable, structurée, conforme.
   • Limite réelle : l'accès *complet* de l'API a longtemps été restreint aux
     publicités « sujets sociaux / élections / politique ». La couverture des
     pubs commerciales via l'API varie selon les pays et le statut du token.
   • Pour le ciblage Afrique, vérifiez la disponibilité par pays côté Meta.

2) Interface web publique — fallback (`search_web`).
   • À n'utiliser que sur des données PUBLIQUES, avec rate-limiting strict et
     dans le respect des Conditions d'utilisation de Meta. Les sélecteurs DOM
     changent souvent : ce code est un squelette à maintenir.
   • Préférez toujours l'API quand elle couvre votre besoin.

Ne jamais collecter de données non publiques, ni contourner une authentification.
"""
from __future__ import annotations

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

GRAPH_URL = "https://graph.facebook.com/v21.0/ads_archive"

# Champs demandés à l'API officielle
API_FIELDS = ",".join([
    "id",
    "page_name",
    "page_id",
    "ad_creative_bodies",
    "ad_creative_link_titles",
    "ad_creative_link_captions",
    "ad_snapshot_url",
    "ad_delivery_start_time",
    "ad_delivery_stop_time",
    "publisher_platforms",
    "languages",
    "target_locations",
])


def _normalize_api_item(item: dict) -> dict:
    """Mappe un item de l'API officielle vers notre modèle `ads`."""
    bodies = item.get("ad_creative_bodies") or []
    titles = item.get("ad_creative_link_titles") or []
    countries = [
        loc.get("name") for loc in (item.get("target_locations") or [])
        if loc.get("name")
    ]
    return {
        "external_id": item.get("id"),
        "platform": "facebook",
        "page_name": item.get("page_name"),
        "page_id": item.get("page_id"),
        "headline": titles[0] if titles else None,
        "body_text": bodies[0] if bodies else None,
        "media_type": None,  # l'API ne fournit pas toujours le type ; enrichir via snapshot
        "landing_url": item.get("ad_snapshot_url"),
        "countries": countries,
        "languages": item.get("languages") or [],
        "first_seen_at": item.get("ad_delivery_start_time"),
        "last_seen_at": item.get("ad_delivery_stop_time"),
        # L'API ne donne pas les variantes/engagements : à enrichir via web ou estimer.
        "variants_count": len(bodies) or 1,
        "raw": item,
    }


class MetaAdLibraryClient:
    def __init__(self, access_token: str | None = None):
        self.token = access_token or settings.meta_access_token

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    async def search_api(
        self,
        query: str,
        countries: list[str] | None = None,
        limit: int = 25,
    ) -> list[dict]:
        """Recherche via l'API officielle (voie recommandée)."""
        if not self.token:
            raise RuntimeError(
                "META_ACCESS_TOKEN manquant. Configurez un token Graph API "
                "ou utilisez search_web() (fallback)."
            )
        params = {
            "access_token": self.token,
            "search_terms": query,
            "ad_reached_countries": ",".join(countries or ["SN", "CI", "CM"]),
            "ad_type": "ALL",
            "ad_active_status": "ALL",
            "fields": API_FIELDS,
            "limit": limit,
        }
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(GRAPH_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
        return [_normalize_api_item(it) for it in data.get("data", [])]

    async def search_web(self, query: str, country: str = "SN", limit: int = 25) -> list[dict]:
        """Fallback : interface web publique (Playwright).

        Squelette volontairement minimal — les sélecteurs Meta évoluent
        fréquemment. À maintenir. Respecter ToS + rate-limiting.
        """
        from playwright.async_api import async_playwright  # import paresseux

        url = (
            "https://www.facebook.com/ads/library/"
            f"?active_status=all&ad_type=all&country={country}"
            f"&q={query}&media_type=all"
        )
        results: list[dict] = []
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(locale="fr-FR")
            await page.goto(url, wait_until="networkidle")
            # TODO : adapter les sélecteurs aux cartes d'annonces actuelles,
            # paginer par scroll, extraire texte/média/dates, normaliser.
            # Laisser un délai entre actions pour respecter le rate-limit.
            await browser.close()
        return results[:limit]
