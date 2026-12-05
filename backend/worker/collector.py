"""Cœur du worker de collecte (Phase 2).

Pipeline pour chaque publicité :

    fetch (API Meta / fallback web / démo)
      → enrich   (pays ISO, catégorie, domaine Shopify, dates)
      → score    (winning_score / confidence / africa_potential, mis en cache)
      → upsert   (INSERT … ON CONFLICT (platform, external_id) DO UPDATE)

La déduplication est garantie par la contrainte unique (platform, external_id)
du schéma : une même annonce revue lors d'un passage ultérieur est *mise à jour*
(rafraîchissement de last_seen_at, de l'engagement et du score) plutôt que
dupliquée. L'opération est donc idempotente — on peut relancer le worker sans
risque de doublons.
"""
from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Ad, Product
from app.services.meta_ads import MetaAdLibraryClient
from app.services.scoring import compute_score
from worker import enrich
from worker.seeds import AFRICA_TARGET_COUNTRIES, CURATED_PRODUCTS, DEMO_ADS, SEED_QUERIES

# Colonnes rafraîchies quand une annonce déjà connue est revue.
# (On EXCLUT id, external_id, platform, created_at, et la colonne générée
#  days_active. first_seen_at/last_seen_at sont gérées spécialement ci-dessous.)
_REFRESHABLE = (
    "page_name", "page_id", "headline", "body_text", "cta_text",
    "media_type", "media_url", "thumbnail_url", "landing_url",
    "shopify_domain", "countries", "languages",
    "variants_count", "reactions_count", "comments_count", "shares_count",
    "winning_score", "confidence", "africa_potential", "category", "raw",
)


@dataclass
class CollectStats:
    """Compteurs d'un passage de collecte."""
    fetched: int = 0
    upserted: int = 0
    skipped: int = 0
    errors: int = 0
    queries_run: int = 0
    notes: list[str] = field(default_factory=list)

    def merge(self, other: "CollectStats") -> None:
        self.fetched += other.fetched
        self.upserted += other.upserted
        self.skipped += other.skipped
        self.errors += other.errors
        self.queries_run += other.queries_run
        self.notes.extend(other.notes)

    def as_table(self) -> str:
        lines = [
            "┌─ Collecte ─────────────────────────",
            f"│ requêtes exécutées : {self.queries_run}",
            f"│ annonces reçues    : {self.fetched}",
            f"│ enregistrées       : {self.upserted}",
            f"│ ignorées           : {self.skipped}",
            f"│ erreurs            : {self.errors}",
            "└────────────────────────────────────",
        ]
        if self.notes:
            lines.append("Notes : " + " | ".join(dict.fromkeys(self.notes)))
        return "\n".join(lines)


def enrich_record(raw_rec: dict) -> dict | None:
    """Normalise + enrichit + score un item brut. Renvoie une ligne prête à
    insérer (clés = colonnes de `ads`), ou None si l'item est inexploitable."""
    if not raw_rec.get("external_id"):
        return None  # sans identifiant stable, pas de dédup possible → on saute

    rec: dict = dict(raw_rec)

    # 1) Pays → ISO (corrige les noms renvoyés par l'API)
    rec["countries"] = enrich.normalize_countries(rec.get("countries"))
    rec["languages"] = [str(x).lower() for x in (rec.get("languages") or []) if x]

    # 2) Dates ISO → date
    rec["first_seen_at"] = enrich.parse_ad_date(rec.get("first_seen_at"))
    rec["last_seen_at"] = enrich.parse_ad_date(rec.get("last_seen_at"))

    # 3) Catégorie depuis le texte créatif
    rec["category"] = enrich.classify_category(rec.get("headline"), rec.get("body_text"))

    # 4) Domaine Shopify depuis l'URL de destination (si reconnaissable)
    if not rec.get("shopify_domain"):
        rec["shopify_domain"] = enrich.extract_shopify_domain(rec.get("landing_url"))

    # 5) Valeurs par défaut sûres
    rec.setdefault("platform", "facebook")
    rec["variants_count"] = int(rec.get("variants_count") or 1)
    rec["reactions_count"] = int(rec.get("reactions_count") or 0)
    rec["comments_count"] = int(rec.get("comments_count") or 0)
    rec["shares_count"] = int(rec.get("shares_count") or 0)

    # 6) Scoring (mis en cache sur la ligne)
    signals = enrich.build_signals(rec)
    score = compute_score(signals)
    rec["winning_score"] = score["winning_score"]
    rec["confidence"] = score["confidence"]
    rec["africa_potential"] = score["africa_potential"]

    # Ne garder que les colonnes connues de la table (et jamais days_active).
    allowed = {c.name for c in Ad.__table__.columns} - {"id", "days_active", "created_at", "updated_at"}
    return {k: v for k, v in rec.items() if k in allowed}


async def upsert_ad(session: AsyncSession, row: dict) -> str:
    """INSERT … ON CONFLICT (platform, external_id) DO UPDATE.

    Renvoie 'upserted'. Stratégie de mise à jour :
      • last_seen_at  = max(ancienne, nouvelle)   → on garde la diffusion la plus récente
      • first_seen_at = min(ancienne, nouvelle)   → on garde le premier repérage
      • engagement/variantes = max(...)           → monotone, évite les régressions à 0
      • le reste                                  → écrasé par la nouvelle valeur

    NB : on ne distingue pas insertion/mise à jour (l'astuce `RETURNING (xmax = 0)`
    n'est pas supportée de façon fiable via le pooler Supabase + asyncpg).
    """
    values = dict(row)
    values["id"] = uuid.uuid4()  # ignoré si conflit (la ligne existante garde son id)

    stmt = pg_insert(Ad).values(**values)
    excl = stmt.excluded

    set_: dict = {col: excl[col] for col in _REFRESHABLE}
    set_["last_seen_at"] = func.greatest(Ad.last_seen_at, excl.last_seen_at)
    set_["first_seen_at"] = func.least(
        func.coalesce(Ad.first_seen_at, excl.first_seen_at), excl.first_seen_at
    )
    set_["variants_count"] = func.greatest(Ad.variants_count, excl.variants_count)
    set_["reactions_count"] = func.greatest(Ad.reactions_count, excl.reactions_count)
    set_["comments_count"] = func.greatest(Ad.comments_count, excl.comments_count)
    set_["shares_count"] = func.greatest(Ad.shares_count, excl.shares_count)

    stmt = stmt.on_conflict_do_update(
        index_elements=["platform", "external_id"], set_=set_
    )

    await session.execute(stmt)
    return "upserted"


async def _ingest_batch(session: AsyncSession, raw_items: list[dict], stats: CollectStats) -> None:
    """Enrichit puis upsert une liste d'items bruts, en mettant à jour les stats."""
    for raw_rec in raw_items:
        stats.fetched += 1
        row = enrich_record(raw_rec)
        if row is None:
            stats.skipped += 1
            continue
        try:
            outcome = await upsert_ad(session, row)
            setattr(stats, outcome, getattr(stats, outcome) + 1)
        except Exception as exc:  # une ligne fautive ne doit pas tout arrêter
            stats.errors += 1
            stats.notes.append(f"upsert: {type(exc).__name__}")


async def collect_once(
    session: AsyncSession,
    queries: list[str] | None = None,
    countries: list[str] | None = None,
    source: str = "auto",
    limit_per_query: int = 25,
    pause_seconds: float = 1.0,
) -> CollectStats:
    """Un passage complet de collecte sur l'ensemble des requêtes.

    source : 'api'  → API Graph officielle uniquement
             'web'  → fallback Playwright uniquement (squelette)
             'auto' → API si token présent, sinon fallback web
    """
    queries = queries or SEED_QUERIES
    countries = countries or AFRICA_TARGET_COUNTRIES
    stats = CollectStats()
    client = MetaAdLibraryClient()

    use_api = source == "api" or (source == "auto" and bool(client.token))
    if source == "auto" and not client.token:
        stats.notes.append("token Meta absent → fallback web (squelette)")

    for query in queries:
        stats.queries_run += 1
        try:
            if use_api:
                items = await client.search_api(query, countries=countries, limit=limit_per_query)
            else:
                # Le fallback web prend un seul pays ; on prend le premier ciblé.
                items = await client.search_web(query, country=countries[0], limit=limit_per_query)
            await _ingest_batch(session, items, stats)
            await session.commit()  # on persiste requête par requête (reprise sûre)
        except Exception as exc:
            await session.rollback()
            stats.errors += 1
            stats.notes.append(f"query '{query}': {type(exc).__name__}")
        if pause_seconds:
            await asyncio.sleep(pause_seconds)  # courtoisie / rate-limit

    return stats


async def seed_demo(session: AsyncSession) -> CollectStats:
    """Insère le jeu d'annonces de démonstration (mode sans token Meta)."""
    stats = CollectStats()
    await _ingest_batch(session, DEMO_ADS, stats)
    stats.queries_run = 1
    await session.commit()
    stats.notes.append("données de démonstration (raw.source='demo')")
    return stats


async def _upsert_product(session: AsyncSession, row: dict) -> str:
    """INSERT … ON CONFLICT (slug) DO UPDATE pour un produit curé. Idempotent."""
    values = dict(row)
    values["id"] = uuid.uuid4()  # ignoré si conflit (le produit existant garde son id)
    stmt = pg_insert(Product).values(**values)
    excl = stmt.excluded
    cols = (
        "name", "category", "description", "cost_price", "suggested_price",
        "images", "videos", "marketing_angles", "ad_scripts", "related_ad_ids", "trend_score",
    )
    set_ = {c: excl[c] for c in cols}
    stmt = stmt.on_conflict_do_update(index_elements=["slug"], set_=set_)
    await session.execute(stmt)
    return "upserted"


async def seed_products(session: AsyncSession) -> CollectStats:
    """Insère/actualise la bibliothèque produits curée et relie les pubs similaires.

    Les `related_external_ids` de chaque produit sont résolus vers les `ads.id`
    correspondants (les annonces doivent donc déjà être en base : en mode --demo,
    seed_products est appelé APRÈS seed_demo).
    """
    stats = CollectStats()

    # Résolution external_id → ad.id (en une requête)
    wanted = {e for p in CURATED_PRODUCTS for e in p.get("related_external_ids", [])}
    ext_to_id: dict[str, object] = {}
    if wanted:
        rows = (
            await session.execute(
                select(Ad.id, Ad.external_id).where(Ad.external_id.in_(wanted))
            )
        ).all()
        ext_to_id = {ext: _id for _id, ext in rows}

    for p in CURATED_PRODUCTS:
        related_ids = [ext_to_id[e] for e in p.get("related_external_ids", []) if e in ext_to_id]
        row = {
            "name": p["name"],
            "slug": p["slug"],
            "category": p["category"],
            "description": p.get("description"),
            "cost_price": p.get("cost_price"),
            "suggested_price": p.get("suggested_price"),
            "images": p.get("images", []),
            "videos": p.get("videos", []),
            "marketing_angles": p.get("marketing_angles", []),
            "ad_scripts": p.get("ad_scripts", []),
            "related_ad_ids": related_ids,
            "trend_score": p.get("trend_score"),
        }
        try:
            outcome = await _upsert_product(session, row)
            setattr(stats, outcome, getattr(stats, outcome) + 1)
        except Exception as exc:
            stats.errors += 1
            stats.notes.append(f"product upsert: {type(exc).__name__}")

    stats.queries_run = 1
    await session.commit()
    stats.notes.append(f"bibliothèque produits ({len(CURATED_PRODUCTS)} produits)")
    return stats
