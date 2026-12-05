"""Relevé de catalogue multi-plateforme pour le radar produits.

Deux plateformes exposent publiquement leur catalogue, sans clé :

  Shopify      /products.json
  WooCommerce  /wp-json/wc/store/v1/products   (Store API, non authentifiée,
               active par défaut depuis WooCommerce 4.0)

C'est cette gratuité d'accès qui rend le radar possible — et c'est aussi
sa limite : une boutique sur mesure ou un vendeur qui n'opère que sur
WhatsApp restent invisibles.

Ce module ne fait que relever ; l'analyse approfondie d'une boutique
(thème, applications détectées) reste dans `shopify_analyzer`.
"""
from __future__ import annotations

import httpx

from app.services.shopify_analyzer import BROWSER_HEADERS, _fetch, _parse_price

SHOPIFY = "shopify"
WOOCOMMERCE = "woocommerce"

# Store API : 100 produits par page maximum, on s'arrête à 3 pages (300),
# largement au-delà du catalogue d'un dropshipper type.
WOO_PER_PAGE = 100
WOO_MAX_PAGES = 3


async def detect_platform(domain: str) -> str | None:
    """Reconnaît la plateforme en interrogeant les deux endpoints publics."""
    base = f"https://{domain}"
    async with httpx.AsyncClient(headers=BROWSER_HEADERS) as client:
        shopify = await _fetch(client, f"{base}/products.json?limit=1")
        if shopify is not None:
            try:
                if "products" in shopify.json():
                    return SHOPIFY
            except ValueError:
                pass
        woo = await _fetch(client, f"{base}/wp-json/wc/store/v1/products?per_page=1")
        if woo is not None:
            try:
                if isinstance(woo.json(), list):
                    return WOOCOMMERCE
            except ValueError:
                pass
    return None


def _woo_price(prices: dict, key: str) -> float | None:
    """Les prix du Store API sont des chaînes en unité mineure.

    « 1600 » avec currency_minor_unit = 2 vaut 16,00. Ignorer cette
    conversion ferait apparaître tous les prix cent fois trop élevés et
    ruinerait le signal prix du scoring.
    """
    raw = (prices or {}).get(key)
    if raw in (None, ""):
        return None
    try:
        minor = int((prices or {}).get("currency_minor_unit", 2))
        return int(raw) / (10 ** minor)
    except (TypeError, ValueError):
        return None


async def _fetch_shopify(domain: str) -> dict | None:
    base = f"https://{domain}"
    async with httpx.AsyncClient(headers=BROWSER_HEADERS) as client:
        resp = await _fetch(client, f"{base}/products.json?limit=250")
        if resp is None:
            return None
        featured_resp = await _fetch(client, f"{base}/collections/frontpage/products.json?limit=250")

    try:
        products = resp.json().get("products", [])
    except ValueError:
        return None

    featured: set[str] = set()
    if featured_resp is not None:
        try:
            featured = {p.get("handle") for p in featured_resp.json().get("products", []) if p.get("handle")}
        except ValueError:
            pass

    items = []
    for pos, p in enumerate(products):
        variants = p.get("variants") or []
        pmin, pmax = _parse_price(variants)
        images = p.get("images") or []
        items.append({
            "external_id": p.get("id"),
            "title": p.get("title"),
            "handle": p.get("handle"),
            "price_min": pmin,
            "price_max": pmax,
            "image_url": images[0].get("src") if images else None,
            "position": pos,
            "variants_count": len(variants) or 1,
            "published_at": p.get("published_at"),
            "is_featured": p.get("handle") in featured,
        })
    return {"platform": SHOPIFY, "currency": None, "products": items}


async def _fetch_woocommerce(domain: str) -> dict | None:
    base = f"https://{domain}/wp-json/wc/store/v1/products"
    products: list[dict] = []
    currency: str | None = None

    async with httpx.AsyncClient(headers=BROWSER_HEADERS) as client:
        for page in range(1, WOO_MAX_PAGES + 1):
            resp = await _fetch(client, f"{base}?per_page={WOO_PER_PAGE}&page={page}")
            if resp is None:
                break
            try:
                batch = resp.json()
            except ValueError:
                break
            if not isinstance(batch, list) or not batch:
                break
            products.extend(batch)
            if len(batch) < WOO_PER_PAGE:
                break  # dernière page

        # WooCommerce marque lui-même ses produits en vedette : signal direct,
        # équivalent de la collection « frontpage » de Shopify.
        feat_resp = await _fetch(client, f"{base}?featured=true&per_page={WOO_PER_PAGE}")

    if not products:
        return None

    featured: set[str] = set()
    if feat_resp is not None:
        try:
            data = feat_resp.json()
            if isinstance(data, list):
                featured = {p.get("slug") for p in data if p.get("slug")}
        except ValueError:
            pass

    items = []
    for pos, p in enumerate(products):
        prices = p.get("prices") or {}
        if currency is None:
            currency = prices.get("currency_code")
        images = p.get("images") or []
        variations = p.get("variations") or []
        items.append({
            "external_id": p.get("id"),
            "title": p.get("name"),
            "handle": p.get("slug"),
            "price_min": _woo_price(prices, "price"),
            "price_max": _woo_price(prices, "regular_price") or _woo_price(prices, "price"),
            "image_url": images[0].get("src") if images else None,
            "position": pos,
            "variants_count": len(variations) or 1,
            "published_at": None,   # absent du Store API
            "is_featured": p.get("slug") in featured,
        })
    return {"platform": WOOCOMMERCE, "currency": currency, "products": items}


async def fetch_catalog(domain: str, platform: str | None = None) -> dict | None:
    """Relève le catalogue d'une boutique, quelle que soit sa plateforme.

    `platform` évite une détection inutile quand elle est déjà connue ; si
    le relevé échoue, on retombe sur la détection (une boutique peut avoir
    migré de plateforme).
    """
    if platform == SHOPIFY:
        result = await _fetch_shopify(domain)
    elif platform == WOOCOMMERCE:
        result = await _fetch_woocommerce(domain)
    else:
        result = None

    if result is not None:
        return result

    detected = await detect_platform(domain)
    if detected == SHOPIFY:
        return await _fetch_shopify(domain)
    if detected == WOOCOMMERCE:
        return await _fetch_woocommerce(domain)
    return None
