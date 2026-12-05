"""Point d'entrée du worker de collecte.

Exemples
--------
  # Un passage unique sur les requêtes par défaut (cron-friendly)
  python -m worker.run --once

  # Amorcer la base sans token Meta (données de démo → dashboard utilisable)
  python -m worker.run --demo

  # Boucle continue toutes les heures (alternative au cron système)
  python -m worker.run --loop --interval 3600

  # Cibler des requêtes / pays précis, forcer l'API officielle
  python -m worker.run --once --source api \
      --queries "ceinture minceur,montre connectée" --countries "SN,CI"

Planification en production
---------------------------
• Cron système (Linux) — un passage par heure :
    0 * * * * cd /app/backend && /app/venv/bin/python -m worker.run --once >> /var/log/trendora-worker.log 2>&1
• Railway / Render : configurer un "Cron Job" qui lance `python -m worker.run --once`.
  (Le mode --loop convient à un worker dédié toujours actif ; --once à un cron.)
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import func, select

from app.config import settings
from app.database import SessionLocal
from app.models import Ad
from worker.collector import collect_once, seed_demo, seed_products
from worker.crawler import crawl_tracked_stores, rescore_products


class WorkerError(RuntimeError):
    """Problème de configuration : le passage doit échouer bruyamment.

    Un worker planifié qui sort en code 0 alors qu'il n'a rien fait est pire
    qu'un worker en échec : l'onglet Actions reste vert et personne ne
    regarde. Tout ce qui empêche le travail de se faire lève ceci.
    """


def _diagnose_db_error(exc: BaseException) -> str:
    """Traduit une erreur de connexion en cause probable.

    Une trace asyncpg de quarante lignes ne dit pas quoi corriger ; ces
    trois cas couvrent l'essentiel de ce qu'on rencontre avec Supabase.
    """
    text = str(exc).lower()
    if "password authentication failed" in text or "tenant or user not found" in text:
        return (
            "Connexion à la base refusée.\n"
            "  Avec le pooler Supabase, l'utilisateur doit s'écrire\n"
            "  « postgres.<reference-du-projet> » et non « postgres » seul : sans ce\n"
            "  suffixe le pooler ignore vers quel projet router et rejette la\n"
            "  connexion, même avec le bon mot de passe.\n"
            "  Corrigez DATABASE_URL (secret GitHub Actions, variable Render)."
        )
    if "could not translate host name" in text or "name or service not known" in text:
        return (
            "Hôte de base introuvable — DATABASE_URL est absent ou mal formé.\n"
            "  Le préfixe attendu est « postgresql+asyncpg:// »."
        )
    if "timeout" in text or "connection refused" in text or "connect call failed" in text:
        return (
            "La base ne répond pas. Sur le plan gratuit Supabase, un projet est\n"
            "  mis en pause après environ 7 jours sans activité : vérifiez qu'il\n"
            "  est actif dans le tableau de bord."
        )
    return f"Base inaccessible — {type(exc).__name__}: {exc}"


async def _heartbeat(session) -> None:
    """Interroge la base à chaque passage, avant toute collecte.

    Deux raisons. D'abord garder le projet Supabase actif : le plan gratuit
    met en pause après ~7 jours sans activité, et une collecte qui ne ramène
    rien n'ouvre aucune connexion — le worker ne servirait alors pas de
    garde-éveil. Ensuite donner un état visible dans le journal, même quand
    rien n'est collecté.
    """
    total = await session.scalar(select(func.count()).select_from(Ad))
    print(f"Base joignable — {total} publicité(s) actuellement en base.")


def _split(csv: str | None) -> list[str] | None:
    if not csv:
        return None
    return [item.strip() for item in csv.split(",") if item.strip()]


async def _run_once(args) -> None:
    async with SessionLocal() as session:
        try:
            await _heartbeat(session)
        except WorkerError:
            raise
        except Exception as exc:
            raise WorkerError(_diagnose_db_error(exc)) from exc

        if args.crawl_stores:
            stats = await crawl_tracked_stores(session, limit_stores=args.limit_stores)
            print(stats.as_table())
            scored = await rescore_products(session)
            print(f"Scores recalculés pour {scored} produit(s).")
            if stats.stores_total == 0:
                raise WorkerError(
                    "Aucune boutique suivie : le passage n'avait rien à relever.\n"
                    "  Ajoutez-en depuis la page « Boutiques suivies » (collage en\n"
                    "  masse) ou via shopify_stores.is_tracked."
                )
            if stats.stores_ok == 0:
                raise WorkerError(
                    f"Aucune des {stats.stores_total} boutiques suivies n'a répondu.\n"
                    "  Une boutique injoignable est normale ; toutes, non — suspectez\n"
                    "  un blocage réseau sortant plutôt que les boutiques elles-mêmes."
                )
            return

        if args.seed_products:
            stats = await seed_products(session)
            print(stats.as_table())
            return
        if args.demo:
            # Annonces d'abord, puis produits (qui se relient aux annonces).
            ads_stats = await seed_demo(session)
            print(ads_stats.as_table())
            prod_stats = await seed_products(session)
            print(prod_stats.as_table())
            return
        stats = await collect_once(
            session,
            queries=_split(args.queries),
            countries=_split(args.countries),
            source=args.source,
            limit_per_query=args.limit,
        )
    print(stats.as_table())
    # Sans jeton, la collecte ne peut rien ramener : c'est une erreur de
    # configuration, pas un résultat vide. Un vrai résultat vide (jeton
    # présent, rien de neuf) reste un passage réussi.
    if not settings.meta_access_token:
        raise WorkerError(
            "META_ACCESS_TOKEN absent : aucune collecte de publicités possible.\n"
            "  Renseignez le jeton, ou lancez le passage avec --crawl-stores\n"
            "  si seul le radar produits vous intéresse."
        )
    if stats.fetched == 0:
        print("\n[!] Jeton présent mais aucune publicité neuve sur ce passage.")


async def _run_loop(args) -> None:
    cycle = 0
    while True:
        cycle += 1
        print(f"\n=== Cycle #{cycle} ===")
        try:
            await _run_once(args)
        except Exception as exc:  # un cycle fautif ne tue pas la boucle
            print(f"[!] cycle interrompu : {type(exc).__name__}: {exc}")
        print(f"… prochain passage dans {args.interval}s")
        await asyncio.sleep(args.interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Worker de collecte de publicités Trendora")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="un seul passage (défaut)")
    mode.add_argument("--loop", action="store_true", help="boucle continue (interval)")

    parser.add_argument("--demo", action="store_true",
                        help="insère annonces de démo + bibliothèque produits (sans token Meta)")
    parser.add_argument("--seed-products", action="store_true",
                        help="(ré)insère uniquement la bibliothèque produits curée")
    parser.add_argument("--crawl-stores", action="store_true",
                        help="parcourt les boutiques suivies et recalcule les scores (radar produits)")
    parser.add_argument("--limit-stores", type=int, default=None,
                        help="limite le nombre de boutiques parcourues (tests)")
    parser.add_argument("--source", choices=["api", "web", "auto"], default="auto",
                        help="source de données (défaut: auto)")
    parser.add_argument("--queries", help="requêtes séparées par des virgules (sinon: seeds)")
    parser.add_argument("--countries", help="codes pays ISO séparés par des virgules")
    parser.add_argument("--limit", type=int, default=25, help="résultats max par requête")
    parser.add_argument("--interval", type=int, default=3600, help="secondes entre cycles (--loop)")

    args = parser.parse_args()

    try:
        if args.loop:
            asyncio.run(_run_loop(args))
        else:
            asyncio.run(_run_once(args))
    except WorkerError as exc:
        print(f"\n[ÉCHEC] {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
