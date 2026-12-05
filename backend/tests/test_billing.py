"""Tests de la monétisation : catalogue de plans + vérification des webhooks signés."""
import hashlib
import hmac
import json
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services import billing


def test_plan_catalog_complete():
    assert set(billing.PLANS) == {"free", "starter", "pro", "agency"}
    assert billing.PLAN_ORDER == ["free", "starter", "pro", "agency"]
    for plan in billing.PLANS.values():
        assert {"id", "name", "price_fcfa", "ai_credits", "searches", "features"} <= set(plan)


def test_searches_limit_for():
    assert billing.searches_limit_for("free") == 30
    assert billing.searches_limit_for("pro") == 1500
    assert billing.searches_limit_for("agency") == -1          # illimité
    assert billing.searches_limit_for("inconnu") == 30          # repli sur free


def test_apply_plan_sets_plan_and_ai_limit():
    profile = SimpleNamespace(plan="free", ai_credits_limit=15)
    billing.apply_plan_to_profile(profile, "pro")
    assert profile.plan == "pro"
    assert profile.ai_credits_limit == billing.PLANS["pro"]["ai_credits"]


def test_apply_plan_unknown_raises():
    with pytest.raises(ValueError):
        billing.apply_plan_to_profile(SimpleNamespace(plan="free", ai_credits_limit=15), "platinum")


def test_to_subunit_currency_minor_units():
    assert billing._to_subunit(5000, "XOF") == 5000          # pas de sous-unité
    assert billing._to_subunit(50, "USD") == 5000            # ×100


# ── Webhooks Paystack (HMAC-SHA512) ───────────────────────────────────────
def _paystack_body(user_id="u1", plan="pro"):
    return json.dumps({
        "event": "charge.success",
        "data": {"reference": "ref_1", "amount": 500000, "currency": "XOF",
                 "metadata": {"user_id": user_id, "plan": plan}},
    }).encode()


def test_paystack_valid_signature(monkeypatch):
    monkeypatch.setattr(settings, "paystack_secret_key", "sk_test_secret")
    body = _paystack_body()
    sig = hmac.new(b"sk_test_secret", body, hashlib.sha512).hexdigest()
    event = billing.get_provider("paystack").verify_webhook({"x-paystack-signature": sig}, body)
    assert event is not None
    assert event["status"] == "success" and event["plan"] == "pro" and event["user_id"] == "u1"


def test_paystack_tampered_signature_rejected(monkeypatch):
    monkeypatch.setattr(settings, "paystack_secret_key", "sk_test_secret")
    body = _paystack_body()
    assert billing.get_provider("paystack").verify_webhook({"x-paystack-signature": "deadbeef"}, body) is None


def test_paystack_ignores_non_charge_events(monkeypatch):
    monkeypatch.setattr(settings, "paystack_secret_key", "sk_test_secret")
    body = json.dumps({"event": "transfer.success", "data": {}}).encode()
    sig = hmac.new(b"sk_test_secret", body, hashlib.sha512).hexdigest()
    assert billing.get_provider("paystack").verify_webhook({"x-paystack-signature": sig}, body) is None


# ── Webhooks Flutterwave (verif-hash) ─────────────────────────────────────
def _flw_body(status="successful", plan="starter"):
    return json.dumps({
        "event": "charge.completed",
        "data": {"status": status, "tx_ref": "tx_9", "amount": 15000, "currency": "XOF",
                 "meta": {"user_id": "u2", "plan": plan}},
    }).encode()


def test_flutterwave_valid_hash(monkeypatch):
    monkeypatch.setattr(settings, "flutterwave_webhook_hash", "whsec_flw")
    event = billing.get_provider("flutterwave").verify_webhook({"verif-hash": "whsec_flw"}, _flw_body())
    assert event is not None and event["plan"] == "starter" and event["user_id"] == "u2"


def test_flutterwave_wrong_hash_rejected(monkeypatch):
    monkeypatch.setattr(settings, "flutterwave_webhook_hash", "whsec_flw")
    assert billing.get_provider("flutterwave").verify_webhook({"verif-hash": "wrong"}, _flw_body()) is None


def test_flutterwave_unsuccessful_status_rejected(monkeypatch):
    monkeypatch.setattr(settings, "flutterwave_webhook_hash", "whsec_flw")
    assert billing.get_provider("flutterwave").verify_webhook(
        {"verif-hash": "whsec_flw"}, _flw_body(status="failed")
    ) is None
