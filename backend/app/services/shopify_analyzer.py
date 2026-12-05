"""Analyse de boutiques Shopify à partir de données PUBLIQUES.

Shopify expose nativement des endpoints JSON publics sur chaque storefront :
  • {domaine}/products.json        → catalogue (titres, prix, variantes, images)
  • {domaine}/collections.json     → collections publiques

On complète par une lecture du HTML de la home pour détecter le thème et les
applications (signatures de scripts). C'est de la veille concurrentielle sur
données publiques — respecter le rate-limiting et les ToS de Shopify.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

# Signatures d'applications Shopify courantes (script/host → nom lisible)
APP_SIGNATURES = {
    "loox": "Loox (avis)",
    "judge.me": "Judge.me (avis)",
    "yotpo": "Yotpo (avis)",
    "klaviyo": "Klaviyo (email)",
    "privy": "Privy (popups)",
    "vitals": "Vitals (suite)",
    "rebuy": "Rebuy (upsell)",
    "zipify": "Zipify (pages/funnels)",
    "gem-pages": "GemPages (page builder)",
    "pagefly": "PageFly (page builder)",
    "honeycomb-upsell": "Honeycomb (upsell)",
    "frequently-bought": "FBT (cross-sell)",
    "tidio": "Tidio (chat)",
    "gorgias": "Gorgias (support)",
    "ali-reviews": "Ali Reviews",
    "dsers": "DSers (sourcing)",
    "cod-form": "COD Form (paiement livraison)",
    "releasit": "Releasit COD",
}


def normalize_domain(url: str) -> str:
    if not url.startswith("http"):
        url = "https://" + url
    netloc = urlparse(url).netloc or urlparse(url).path
    return netloc.replace("www.", "").strip("/")


# User-Agent de navigateur : certaines boutiques renvoient 403 à un UA "bot".
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}


async def _fetch(client: httpx.AsyncClient, url: str) -> httpx.Response | None:
    try:
        r = await client.get(url, follow_redirects=True, timeout=20)
        return r if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def _detect_apps(html: str) -> list[str]:
    found = []
    low = html.lower()
    for sig, name in APP_SIGNATURES.items():
        if sig in low and name not in found:
            found.append(name)
    return found


def _detect_theme(html: str) -> tuple[str | None, str | None]:
    """Cherche l'objet Shopify.theme injecté dans la page."""
    m = re.search(r'Shopify\.theme\s*=\s*({.*?});', html, re.DOTALL)
    if not m:
        return None, None
    blob = m.group(1)
    name = re.search(r'"name":"([^"]+)"', blob)
    tid = re.search(r'"id":(\d+)', blob)
    return (name.group(1) if name else None, tid.group(1) if tid else None)


def _detect_currency(html: str) -> str | None:
    """Devise de la boutique, lue dans la page d'accueil.

    Shopify expose `Shopify.currency = {"active":"XOF", ...}` dans le HTML.
    Sans cette information, un prix en FCFA serait interprété comme des
    dollars et fausserait complètement le signal prix du scoring.
    """
    m = re.search(r'Shopify\.currency\s*=\s*\{[^}]*"active"\s*:\s*"([A-Z]{3})"', html)
    if m:
        return m.group(1)
    m = re.search(r'["\']currency["\']\s*:\s*["\']([A-Z]{3})["\']', html)
    return m.group(1) if m else None


def _parse_price(variants: list[dict]) -> tuple[float | None, float | None]:
    prices = [float(v["price"]) for v in variants if v.get("price")]
    return (min(prices), max(prices)) if prices else (None, None)


async def analyze_store(url: str) -> dict:
    domain = normalize_domain(url)
    base = f"https://{domain}"
    # User-Agent de navigateur : certaines boutiques bloquent les UA "bot" (403).
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ),
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    }

    async with httpx.AsyncClient(headers=headers) as client:
        home, products_resp, collections_resp = (
            await _fetch(client, base),
            await _fetch(client, f"{base}/products.json?limit=250"),
            await _fetch(client, f"{base}/collections.json?limit=250"),
        )

    if products_resp is None and home is None:
        raise ValueError(
            f"Impossible d'analyser {domain}. Soit la boutique n'est pas sous Shopify, "
            "soit elle bloque les analyses automatiques (protection anti-bot), "
            "soit le domaine est incorrect. Essayez un autre domaine."
        )

    html = home.text if home else ""
    theme_name, theme_id = _detect_theme(html)
    detected_apps = _detect_apps(html)
    currency = _detect_currency(html)

    products = (products_resp.json().get("products", []) if products_resp else [])
    parsed = []
    for p in products:
        pmin, pmax = _parse_price(p.get("variants", []))
        img = (p.get("images") or [{}])[0].get("src") if p.get("images") else None
        parsed.append({
            "shopify_id": p.get("id"),
            "title": p.get("title"),
            "handle": p.get("handle"),
            "price_min": pmin,
            "price_max": pmax,
            "image_url": img,
            "variants_count": len(p.get("variants", [])),
            "published_at": p.get("published_at"),
        })

    # Heuristique best-sellers : les produits les plus récents et/ou avec le plus
    # de variantes sont souvent ceux que la boutique pousse activement.
    best = sorted(
        parsed,
        key=lambda x: (x["variants_count"], x.get("published_at") or ""),
        reverse=True,
    )[:10]

    collections = []
    if collections_resp:
        collections = [
            {"title": c.get("title"), "handle": c.get("handle"), "count": c.get("products_count")}
            for c in collections_resp.json().get("collections", [])
        ]

    return {
        "domain": domain,
        "store_name": (home and (lambda s: s.title.string if s.title else None)(BeautifulSoup(html, "html.parser"))) or domain,
        "theme_name": theme_name,
        "theme_id": theme_id,
        "detected_apps": detected_apps,
        "product_count": len(parsed),
        "collections": collections,
        "currency": currency,
        "best_sellers": best,
        "products": parsed,
    }


async def fetch_catalog(domain: str) -> dict | None:
    """Catalogue d'une boutique + produits mis en avant, pour le radar.

    Plus léger qu'`analyze_store` : on ne récupère que ce qui sert aux
    signaux du radar, à savoir le catalogue complet et la collection
    « frontpage », qui est la vitrine de la page d'accueil. Un produit qu'un
    vendeur y maintient est un produit sur lequel il mise.

    Renvoie None si la boutique est injoignable ou n'expose pas d'endpoint
    Shopify public (le worker passe alors à la suivante sans échouer).
    """
    base = f"https://{domain}"
    async with httpx.AsyncClient(headers=BROWSER_HEADERS) as client:
        products_resp = await _fetch(client, f"{base}/products.json?limit=250")
        if products_resp is None:
            return None
        featured_resp = await _fetch(client, f"{base}/collections/frontpage/products.json?limit=250")

    try:
        products = products_resp.json().get("products", [])
    except ValueError:
        return None

    featured_handles: set[str] = set()
    if featured_resp is not None:
        try:
            featured_handles = {
                p.get("handle") for p in featured_resp.json().get("products", []) if p.get("handle")
            }
        except ValueError:
            pass

    items = []
    for pos, p in enumerate(products):
        variants = p.get("variants") or []
        pmin, pmax = _parse_price(variants)
        images = p.get("images") or []
        items.append({
            "shopify_id": p.get("id"),
            "title": p.get("title"),
            "handle": p.get("handle"),
            "price_min": pmin,
            "price_max": pmax,
            "image_url": (images[0].get("src") if images else None),
            "position": pos,
            "variants_count": len(variants) or 1,
            "published_at": p.get("published_at"),
            "is_featured": p.get("handle") in featured_handles,
        })
    return {"products": items, "featured_count": len(featured_handles)}
