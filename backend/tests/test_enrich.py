"""Tests des helpers d'enrichissement du worker (pays, catégorie, Shopify, dates)."""
from datetime import date, timedelta

from worker import enrich


def test_normalize_countries_names_codes_dedup_and_unknown():
    out = enrich.normalize_countries(["Senegal", "ci", "Ivory Coast", "Atlantis", "SN"])
    assert out == ["SN", "CI"]                # noms→ISO, 'ci'→'CI', dédup, inconnu ignoré


def test_normalize_countries_empty():
    assert enrich.normalize_countries(None) == []
    assert enrich.normalize_countries([]) == []


def test_classify_category():
    assert enrich.classify_category("Correcteur de posture pour le dos") == "sante"
    assert enrich.classify_category("Écouteurs sans fil Bluetooth") == "tech"
    assert enrich.classify_category("Sérum visage anti-rides") == "beaute"
    assert enrich.classify_category("Organiseur de cuisine") == "maison"
    assert enrich.classify_category("Produit mystère sans mot-clé") == "autre"
    assert enrich.classify_category(None, None) == "autre"


def test_extract_shopify_domain():
    assert enrich.extract_shopify_domain("https://glow.myshopify.com/products/x") == "glow.myshopify.com"
    assert enrich.extract_shopify_domain("https://shop.example.com/collections/all") == "shop.example.com"
    assert enrich.extract_shopify_domain("https://random.com/about") is None
    assert enrich.extract_shopify_domain(None) is None
    assert enrich.extract_shopify_domain("") is None


def test_parse_ad_date():
    assert enrich.parse_ad_date("2024-01-15T00:00:00+0000") == date(2024, 1, 15)
    assert enrich.parse_ad_date("2024-01-15") == date(2024, 1, 15)
    assert enrich.parse_ad_date(None) is None
    assert enrich.parse_ad_date("pas une date") is None


def test_build_signals_computes_days_active():
    rec = {
        "first_seen_at": date.today() - timedelta(days=30),
        "last_seen_at": date.today(),
        "reactions_count": 100, "comments_count": 20, "shares_count": 5,
        "variants_count": 4, "countries": ["SN"], "category": "sante",
    }
    sig = enrich.build_signals(rec, suggested_price_usd=25)
    assert sig.days_active == 30
    assert sig.reactions == 100 and sig.comments == 20 and sig.shares == 5
    assert sig.variants == 4 and sig.countries == ["SN"] and sig.category == "sante"
    assert sig.suggested_price_usd == 25


def test_build_signals_missing_dates_defaults_to_zero_days():
    sig = enrich.build_signals({"variants_count": 1})
    assert sig.days_active == 0
    assert sig.variants == 1
