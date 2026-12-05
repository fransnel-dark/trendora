"""Monétisation — catalogue de plans + intégration paiement adaptée à l'Afrique.

Deux briques :

1) CATALOGUE DE PLANS (source de vérité côté serveur)
   Free / Starter / Pro / Agency, avec leurs quotas mensuels (crédits IA,
   recherches, analyses de boutique). Les limites sont dérivées d'ici à
   l'exécution ; le profil ne stocke que le plan + les compteurs `*_used`.

2) FOURNISSEURS DE PAIEMENT (abstraction + adaptateurs)
   Priorité Mobile Money francophone (Wave, Orange Money, MTN MoMo, Moov) via
   des agrégateurs qui le supportent : Paystack et Flutterwave. Stripe peut être
   ajouté pour l'international. Chaque adaptateur sait :
     • init_checkout()   → crée une session et renvoie l'URL de paiement hébergée
     • verify_webhook()  → vérifie la signature et normalise l'événement

   IMPORTANT : aucune donnée de carte ne transite par Trendora. Le client paie
   sur la page hébergée du fournisseur ; on ne reçoit qu'un webhook signé.
   Les clés sont lues depuis l'environnement (jamais en dur).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from abc import ABC, abstractmethod

import httpx

from app.config import settings

# Devises sans sous-unité (montant entier, pas de ×100).
_NO_MINOR_UNIT = {"XOF", "XAF", "JPY", "CLP"}


# ─────────────────────────── CATALOGUE DE PLANS ───────────────────────────
# price_fcfa : prix mensuel en FCFA (XOF). -1 = illimité pour les quotas.
PLANS: dict[str, dict] = {
    "free": {
        "id": "free", "name": "Free", "price_fcfa": 0, "price_usd": 0,
        "ai_credits": 15, "searches": 30, "store_analyses": 5,
        "features": [
            "15 générations IA / mois",
            "30 recherches de pubs / mois",
            "5 analyses de boutique / mois",
            "Filtre Afrique francophone",
        ],
    },
    "starter": {
        "id": "starter", "name": "Starter", "price_fcfa": 5000, "price_usd": 9,
        "ai_credits": 100, "searches": 300, "store_analyses": 30,
        "features": [
            "100 générations IA / mois",
            "300 recherches de pubs / mois",
            "30 analyses de boutique / mois",
            "Variations Wolof / Nouchi",
            "Export copier-coller du pack",
        ],
    },
    "pro": {
        "id": "pro", "name": "Pro", "price_fcfa": 15000, "price_usd": 25,
        "ai_credits": 500, "searches": 1500, "store_analyses": 150,
        "features": [
            "500 générations IA / mois",
            "1 500 recherches de pubs / mois",
            "150 analyses de boutique / mois",
            "Bibliothèque produits complète",
            "Support prioritaire",
        ],
    },
    "agency": {
        "id": "agency", "name": "Agency", "price_fcfa": 45000, "price_usd": 79,
        "ai_credits": 3000, "searches": -1, "store_analyses": -1,
        "features": [
            "3 000 générations IA / mois",
            "Recherches illimitées",
            "Analyses de boutique illimitées",
            "Accès anticipé aux nouveautés",
            "Accompagnement dédié",
        ],
    },
}

PLAN_ORDER = ["free", "starter", "pro", "agency"]


def get_plan(plan_id: str) -> dict | None:
    return PLANS.get(plan_id)


def searches_limit_for(plan_id: str) -> int:
    """Quota mensuel de recherches du plan (-1 = illimité)."""
    plan = PLANS.get(plan_id) or PLANS["free"]
    return plan["searches"]


def store_analyses_limit_for(plan_id: str) -> int:
    """Quota mensuel d'analyses de boutique du plan (-1 = illimité)."""
    plan = PLANS.get(plan_id) or PLANS["free"]
    return plan["store_analyses"]


def apply_plan_to_profile(profile, plan_id: str) -> None:
    """Applique un plan au profil : enregistre le plan et relève la limite IA.

    On ne remet pas les compteurs `*_used` à zéro en cours de mois ; relever la
    limite suffit à débloquer immédiatement l'utilisateur. La remise à zéro se
    fait au cycle mensuel (reset_monthly_quota).
    """
    plan = PLANS.get(plan_id)
    if plan is None:
        raise ValueError(f"Plan inconnu : {plan_id}")
    profile.plan = plan_id
    profile.ai_credits_limit = plan["ai_credits"]


def _to_subunit(amount_fcfa: int, currency: str) -> int:
    """Convertit un montant en plus petite unité attendue par le fournisseur."""
    if currency.upper() in _NO_MINOR_UNIT:
        return int(amount_fcfa)
    return int(amount_fcfa) * 100


# ─────────────────────────── FOURNISSEURS ───────────────────────────
class BillingProvider(ABC):
    name: str

    @property
    @abstractmethod
    def configured(self) -> bool:
        ...

    @abstractmethod
    async def init_checkout(self, *, plan_id: str, profile, success_url: str, cancel_url: str) -> str:
        """Crée une session de paiement et renvoie l'URL hébergée."""

    @abstractmethod
    def verify_webhook(self, headers: dict, raw_body: bytes) -> dict | None:
        """Vérifie la signature ; renvoie un événement normalisé ou None.

        Événement normalisé : {provider, status, reference, user_id, plan,
        amount, currency, raw}. status == 'success' déclenche l'upgrade.
        """


class PaystackProvider(BillingProvider):
    name = "paystack"
    BASE = "https://api.paystack.co"

    @property
    def configured(self) -> bool:
        return bool(settings.paystack_secret_key)

    async def init_checkout(self, *, plan_id, profile, success_url, cancel_url) -> str:
        plan = PLANS[plan_id]
        currency = settings.billing_currency
        payload = {
            "email": profile.email or f"user-{profile.id}@trendora.app",
            "amount": _to_subunit(plan["price_fcfa"], currency),
            "currency": currency,
            "callback_url": success_url,
            "channels": ["mobile_money", "card"],
            "metadata": {"user_id": str(profile.id), "plan": plan_id},
        }
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{self.BASE}/transaction/initialize",
                headers={"Authorization": f"Bearer {settings.paystack_secret_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["data"]["authorization_url"]

    def verify_webhook(self, headers: dict, raw_body: bytes) -> dict | None:
        signature = headers.get("x-paystack-signature", "")
        expected = hmac.new(
            settings.paystack_secret_key.encode(), raw_body, hashlib.sha512
        ).hexdigest()
        if not signature or not hmac.compare_digest(signature, expected):
            return None
        event = json.loads(raw_body)
        if event.get("event") != "charge.success":
            return None
        data = event.get("data", {})
        meta = data.get("metadata", {}) or {}
        return {
            "provider": self.name,
            "status": "success",
            "reference": data.get("reference"),
            "user_id": meta.get("user_id"),
            "plan": meta.get("plan"),
            "amount": data.get("amount"),
            "currency": data.get("currency"),
            "raw": event,
        }


class FlutterwaveProvider(BillingProvider):
    name = "flutterwave"
    BASE = "https://api.flutterwave.com/v3"

    @property
    def configured(self) -> bool:
        return bool(settings.flutterwave_secret_key)

    async def init_checkout(self, *, plan_id, profile, success_url, cancel_url) -> str:
        plan = PLANS[plan_id]
        payload = {
            "tx_ref": f"trendora-{plan_id}-{uuid.uuid4().hex[:12]}",
            "amount": plan["price_fcfa"],  # Flutterwave attend l'unité principale
            "currency": settings.billing_currency,
            "redirect_url": success_url,
            "payment_options": "mobilemoneyfranco,card,ussd",
            "customer": {"email": profile.email or f"user-{profile.id}@trendora.app"},
            "meta": {"user_id": str(profile.id), "plan": plan_id},
            "customizations": {"title": "Trendora", "description": f"Abonnement {plan['name']}"},
        }
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{self.BASE}/payments",
                headers={"Authorization": f"Bearer {settings.flutterwave_secret_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["data"]["link"]

    def verify_webhook(self, headers: dict, raw_body: bytes) -> dict | None:
        received = headers.get("verif-hash", "")
        if not received or not settings.flutterwave_webhook_hash:
            return None
        if not hmac.compare_digest(received, settings.flutterwave_webhook_hash):
            return None
        event = json.loads(raw_body)
        data = event.get("data", {})
        if data.get("status") != "successful":
            return None
        meta = data.get("meta", {}) or {}
        return {
            "provider": self.name,
            "status": "success",
            "reference": data.get("tx_ref"),
            "user_id": meta.get("user_id"),
            "plan": meta.get("plan"),
            "amount": data.get("amount"),
            "currency": data.get("currency"),
            "raw": event,
        }


_PROVIDERS: dict[str, BillingProvider] = {
    "paystack": PaystackProvider(),
    "flutterwave": FlutterwaveProvider(),
}


def get_provider(name: str) -> BillingProvider | None:
    return _PROVIDERS.get(name)


def available_providers() -> list[str]:
    """Fournisseurs effectivement configurés (clés présentes)."""
    return [name for name, prov in _PROVIDERS.items() if prov.configured]
