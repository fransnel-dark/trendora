"""Parcours des boutiques suivies — le moteur du radar produits.

À chaque passage, pour chaque boutique de l'annuaire : on relève le
catalogue et la vitrine, puis on met à jour une ligne par produit. La série
temporelle n'est pas stockée en snapshots mais compressée en compteurs
(premier/dernier repérage, nombre de passages, passages en vitrine,
variantes au départ) — assez pour tous les signaux du radar, et tenable sur
le plan gratuit.

Les scores sont ensuite recalculés d'un bloc, parce que le signal le plus
lourd — combien de boutiques vendent le même produit — ne peut se calculer
qu'en voyant tout le corpus à la fois.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ShopifyProduct, ShopifyStore
from app.services.product_scoring import (
    ProductSignals,
    compute_product_score,
    count_stores_per_product,
    normalize_product_key,
    product_tokens,
)
from app.services.store_catalog import fetch_catalog
from worker.enrich import classify_category


@dataclass
class CrawlStats:
    stores_total: int = 0
    stores_ok: int = 0
    stores_failed: int = 0
    products_seen: int = 0
    products_scored: int = 0
    notes: list[str] = field(default_factory=list)

    def as_table(self) -> str:
        lines = [
            "┌─ Radar produits ───────────────────",
            f"│ boutiques suivies   : {self.stores_total}",
            f"│ parcourues          : {self.stores_ok}",
            f"│ injoignables        : {self.stores_failed}",
            f"│ produits relevés    : {self.products_seen}",
            f"│ produits scorés     : {self.products_scored}",
            "└────────────────────────────────────",
        ]
        if self.notes:
            lines.append("Notes : " + " | ".join(dict.fromkeys(self.notes)))
        return "\n".join(lines)


async def _upsert_product(session: AsyncSession, store_id, item: dict, today: date) -> None:
    """INSERT … ON CONFLICT (store_id, handle) DO UPDATE.

    À la première vue on fige `first_seen_at` et `variants_first` ; aux
    suivantes on incrémente les compteurs et on rafraîchit l'état courant.
    (Pas de `RETURNING (xmax = 0)` : non supporté via le pooler Supabase.)
    """
    featured = 1 if item.get("is_featured") else 0
    values = {
        "id": uuid.uuid4(),
        "store_id": store_id,
        # Identifiant produit chez la plateforme (nom de colonne historique).
        "shopify_id": item.get("external_id"),
        "title": item.get("title"),
        "handle": item.get("handle"),
        "price_min": item.get("price_min"),
        "price_max": item.get("price_max"),
        "image_url": item.get("image_url"),
        "position": item.get("position"),
        "variants_count": item.get("variants_count") or 1,
        "product_key": normalize_product_key(item.get("title")),
        "first_seen_at": today,
        "last_seen_at": today,
        "crawl_count": 1,
        "featured_count": featured,
        "variants_first": item.get("variants_count") or 1,
        "updated_at": datetime.now(timezone.utc),
    }
    stmt = pg_insert(ShopifyProduct).values(**values)
    excl = stmt.excluded
    stmt = stmt.on_conflict_do_update(
        index_elements=["store_id", "handle"],
        set_={
            "title": excl.title,
            "price_min": excl.price_min,
            "price_max": excl.price_max,
            "image_url": excl.image_url,
            "position": excl.position,
            "variants_count": excl.variants_count,
            "product_key": excl.product_key,
            "last_seen_at": excl.last_seen_at,
            "crawl_count": ShopifyProduct.crawl_count + 1,
            "featured_count": ShopifyProduct.featured_count + featured,
            "updated_at": excl.updated_at,
            # first_seen_at et variants_first ne sont volontairement pas
            # touchés : ils datent du premier repérage et fondent les signaux.
        },
    )
    await session.execute(stmt)


async def crawl_tracked_stores(session: AsyncSession, limit_stores: int | None = None) -> CrawlStats:
    """Relève le catalogue de chaque boutique suivie."""
    stats = CrawlStats()
    today = date.today()

    query = select(ShopifyStore).where(ShopifyStore.is_tracked.is_(True)).order_by(ShopifyStore.domain)
    if limit_stores:
        query = query.limit(limit_stores)
    stores = (await session.execute(query)).scalars().all()
    stats.stores_total = len(stores)

    for store in stores:
        try:
            catalog = await fetch_catalog(store.domain, store.platform)
        except Exception as exc:
            catalog = None
            stats.notes.append(f"{store.domain}: {type(exc).__name__}")

        if catalog is None:
            stats.stores_failed += 1
            stats.notes.append(f"{store.domain} injoignable")
            continue

        for item in catalog["products"]:
            if not item.get("handle"):
                continue  # sans handle, pas de clé d'upsert stable
            try:
                await _upsert_product(session, store.id, item, today)
                stats.products_seen += 1
            except Exception as exc:
                stats.notes.append(f"upsert {store.domain}: {type(exc).__name__}")

        # La plateforme peut avoir changé (migration Shopify <-> Woo).
        store.platform = catalog["platform"]
        if catalog.get("currency") and not store.currency:
            store.currency = catalog["currency"]
        store.last_crawled_at = datetime.now(timezone.utc)
        store.crawl_count = (store.crawl_count or 0) + 1
        store.product_count = len(catalog["products"])
        stats.stores_ok += 1
        await session.commit()  # une boutique à la fois : reprise sûre

    return stats


async def rescore_products(session: AsyncSession) -> int:
    """Recalcule le score de tous les produits suivis.

    Fait en un bloc après le parcours, car `cross_store` — le signal le plus
    lourd — demande de voir l'ensemble du corpus pour recouper les titres
    entre boutiques.
    """
    rows = (
        await session.execute(
            select(ShopifyProduct, ShopifyStore)
            .join(ShopifyStore, ShopifyProduct.store_id == ShopifyStore.id)
            .where(ShopifyStore.is_tracked.is_(True))
        )
    ).all()
    if not rows:
        return 0

    items = [
        {"id": str(p.id), "store_id": str(p.store_id), "tokens": product_tokens(p.title)}
        for p, _ in rows
    ]
    stores_count = count_stores_per_product(items)

    for product, store in rows:
        first = product.first_seen_at
        last = product.last_seen_at
        days_present = (last - first).days if (first and last) else 0
        category = classify_category(product.title)

        signals = ProductSignals(
            days_present=days_present,
            crawl_count=product.crawl_count or 0,
            featured_count=product.featured_count or 0,
            variants_count=product.variants_count or 1,
            variants_first=product.variants_first,
            stores_count=stores_count.get(str(product.id), 1),
            price=float(product.price_min) if product.price_min is not None else None,
            currency=store.currency,
            category=category,
            countries=[store.country] if store.country else [],
        )
        result = compute_product_score(signals)
        product.winning_score = result["winning_score"]
        product.confidence = result["confidence"]
        product.africa_potential = result["africa_potential"]
        product.signals = {
            "components": result["components"],
            "explanation": result["explanation"],
            "category": category,
            "stores_count": signals.stores_count,
            "days_present": days_present,
        }

    await session.commit()
    return len(rows)
