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

from app.database import SessionLocal
from worker.collector import collect_once, seed_demo, seed_products


def _split(csv: str | None) -> list[str] | None:
    if not csv:
        return None
    return [item.strip() for item in csv.split(",") if item.strip()]


async def _run_once(args) -> None:
    async with SessionLocal() as session:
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
    parser.add_argument("--source", choices=["api", "web", "auto"], default="auto",
                        help="source de données (défaut: auto)")
    parser.add_argument("--queries", help="requêtes séparées par des virgules (sinon: seeds)")
    parser.add_argument("--countries", help="codes pays ISO séparés par des virgules")
    parser.add_argument("--limit", type=int, default=25, help="résultats max par requête")
    parser.add_argument("--interval", type=int, default=3600, help="secondes entre cycles (--loop)")

    args = parser.parse_args()

    if args.loop:
        asyncio.run(_run_loop(args))
    else:
        asyncio.run(_run_once(args))


if __name__ == "__main__":
    main()
