"""Diagnostic d'authentification — répond à : « pourquoi mon token est-il rejeté ? »

Usage (venv activé, depuis backend/) :
    python -m scripts.diag_auth

Vérifie, dans l'ordre :
  1. les variables lues depuis .env (sans afficher les secrets) ;
  2. la joignabilité du JWKS Supabase (clés publiques) ;
  3. l'algorithme des clés publiées.
"""
import asyncio
import sys

import httpx

from app.config import settings


def _mask(value: str | None) -> str:
    if not value:
        return "❌ VIDE"
    return f"✅ renseignée ({len(value)} caractères, se termine par …{value[-4:]})"


async def main() -> int:
    print("=" * 62)
    print(" DIAGNOSTIC AUTHENTIFICATION TRENDORA")
    print("=" * 62)

    print("\n1) Variables d'environnement")
    print(f"   SUPABASE_URL        : {settings.supabase_url or '❌ VIDE'}")
    print(f"   SUPABASE_JWT_SECRET : {_mask(settings.supabase_jwt_secret)}")

    if not settings.supabase_url:
        print("\n❌ SUPABASE_URL est vide : le backend ne peut pas récupérer les clés")
        print("   publiques. Ajoutez dans .env :")
        print("   SUPABASE_URL=https://<votre-ref>.supabase.co")
        return 1

    url = settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    print(f"\n2) Récupération du JWKS\n   {url}")
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(url)
        print(f"   Statut HTTP : {resp.status_code}")
        resp.raise_for_status()
        jwks = resp.json()
    except Exception as exc:
        print(f"   ❌ ÉCHEC — {type(exc).__name__}: {exc}")
        print("\n   → Cause probable : pas d'accès réseau depuis ce PC vers Supabase")
        print("     (pare-feu, proxy d'entreprise, antivirus) ou SUPABASE_URL erronée.")
        print("     Testez l'URL ci-dessus dans votre navigateur.")
        return 1

    keys = jwks.get("keys", [])
    print(f"   ✅ JWKS récupéré : {len(keys)} clé(s)")
    for k in keys:
        print(f"      - kid={k.get('kid')}  type={k.get('kty')}  algo={k.get('alg')}")

    print("\n3) Conclusion")
    if not keys:
        print("   ⚠️  Aucune clé publiée : le projet signe probablement en HS256.")
        print("      Vérifiez que SUPABASE_JWT_SECRET correspond au secret ACTUEL")
        print("      (Project Settings → JWT Keys). Après une rotation, reconnectez-vous.")
    else:
        print("   ✅ Le backend peut valider les tokens signés avec ces clés.")
        print("      Si le 401 persiste : déconnectez-vous puis reconnectez-vous dans")
        print("      l'application (un ancien token reste signé par l'ancienne clé).")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
