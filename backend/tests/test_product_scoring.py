"""Tests du scoring « radar produits » — logique pure, déterministe."""
from app.services.product_scoring import (
    ProductSignals,
    africa_potential,
    compute_product_score,
    count_stores_per_product,
    normalize_product_key,
    product_tokens,
    _confidence,
    _cross_store_score,
    _featured_score,
    _persistence_score,
    _variant_growth_score,
)


# ─────────────── Normalisation des titres ───────────────
def test_normalize_ignores_case_accents_and_punctuation():
    assert normalize_product_key("Sérum Vitamine C !") == normalize_product_key("serum vitamine c")


def test_normalize_drops_marketing_noise():
    # « PROMO » et « nouveau » ne distinguent pas deux produits.
    assert normalize_product_key("Correcteur Posture - PROMO") == normalize_product_key("correcteur posture nouveau")


def test_normalize_is_order_independent():
    assert normalize_product_key("posture correcteur") == normalize_product_key("correcteur posture")


def test_normalize_handles_empty():
    assert normalize_product_key(None) == ""
    assert normalize_product_key("") == ""


# ─────────────── Recoupement inter-boutiques ───────────────
def test_cross_store_matches_despite_extra_word():
    """Le cas qui échouait avec une clé exacte : un mot d'écart."""
    items = [
        {"id": "a", "store_id": "S1", "tokens": product_tokens("Correcteur de Posture Dos")},
        {"id": "b", "store_id": "S2", "tokens": product_tokens("correcteur posture dos - PROMO")},
        {"id": "c", "store_id": "S3", "tokens": product_tokens("Le Correcteur De Posture")},
    ]
    counts = count_stores_per_product(items)
    assert counts["a"] == counts["b"] == counts["c"] == 3


def test_cross_store_does_not_merge_unrelated_products():
    items = [
        {"id": "a", "store_id": "S1", "tokens": product_tokens("Correcteur de posture")},
        {"id": "b", "store_id": "S2", "tokens": product_tokens("Organiseur de coffre voiture")},
    ]
    counts = count_stores_per_product(items)
    assert counts["a"] == 1 and counts["b"] == 1


def test_cross_store_counts_stores_not_listings():
    """Deux fiches dans la MÊME boutique ne font pas deux boutiques."""
    items = [
        {"id": "a", "store_id": "S1", "tokens": product_tokens("serum vitamine c")},
        {"id": "b", "store_id": "S1", "tokens": product_tokens("serum vitamine c eclat")},
    ]
    assert count_stores_per_product(items)["a"] == 1


def test_cross_store_handles_empty_title():
    items = [{"id": "a", "store_id": "S1", "tokens": set()}]
    assert count_stores_per_product(items)["a"] == 1


# ─────────────── Composantes ───────────────
def test_persistence_grows_and_is_bounded():
    assert _persistence_score(0) == 0.0
    assert _persistence_score(7) < _persistence_score(30) < _persistence_score(90) < 100


def test_featured_is_a_ratio():
    assert _featured_score(0, 10) == 0.0
    assert _featured_score(5, 10) == 50.0
    assert _featured_score(10, 10) == 100.0
    assert _featured_score(3, 0) == 0.0  # pas de passage : rien à conclure


def test_variant_growth_needs_history():
    # Sans premier relevé, on ne conclut rien plutôt que d'inventer.
    assert _variant_growth_score(10, None) == 0.0
    assert _variant_growth_score(3, 3) == 0.0
    assert _variant_growth_score(7, 3) > 0


def test_cross_store_score_rewards_multiple_stores():
    assert _cross_store_score(1) == 15.0
    assert _cross_store_score(2) > _cross_store_score(1)
    assert _cross_store_score(8) > _cross_store_score(4)
    assert _cross_store_score(100) <= 100.0


# ─────────────── Confiance ───────────────
def test_confidence_reflects_available_history():
    assert _confidence(ProductSignals(crawl_count=1)) == "faible"
    assert _confidence(ProductSignals(crawl_count=3)) == "moyenne"
    assert _confidence(ProductSignals(crawl_count=20)) == "elevee"


# ─────────────── Potentiel Afrique ───────────────
def test_africa_potential_rewards_targeting_and_category():
    assert africa_potential(ProductSignals()) == 30
    assert africa_potential(ProductSignals(countries=["SN"], category="sante")) == 85


def test_africa_potential_converts_fcfa_to_the_price_band():
    """14 900 FCFA ≈ 25 $ : dans la fourchette qui convertit en COD."""
    dans = ProductSignals(countries=["SN"], category="sante", price=14900, currency="XOF")
    hors = ProductSignals(countries=["SN"], category="sante", price=400000, currency="XOF")
    assert africa_potential(dans) > africa_potential(hors)


def test_africa_potential_treats_unknown_currency_as_usd():
    dans = ProductSignals(price=25, currency="USD")
    hors = ProductSignals(price=2500, currency="USD")
    assert africa_potential(dans) > africa_potential(hors)


# ─────────────── Score global ───────────────
def test_score_shape_and_range():
    r = compute_product_score(ProductSignals(crawl_count=1))
    assert set(r) == {"winning_score", "confidence", "africa_potential", "components", "explanation"}
    assert 0 <= r["winning_score"] <= 100
    assert set(r["components"]) == {"cross_store", "persistence", "featured", "variant_growth"}


def test_a_product_seen_once_scores_low_and_says_so():
    r = compute_product_score(ProductSignals(days_present=0, crawl_count=1, stores_count=1))
    assert r["winning_score"] < 20
    assert r["confidence"] == "faible"
    assert "aucune tendance" in r["explanation"]


def test_cross_store_lifts_the_score_from_the_first_crawl():
    """Le signal doit être exploitable dès le premier passage.

    Au jour 1 tout le reste vaut 0, donc l'écart ne peut venir que de
    cross_store, plafonné à son poids de 35 points. Un produit vu chez
    4 boutiques doit nettement se détacher d'un produit isolé.
    """
    seul = compute_product_score(ProductSignals(crawl_count=1, stores_count=1))
    partage = compute_product_score(ProductSignals(crawl_count=1, stores_count=4))
    assert partage["winning_score"] > seul["winning_score"] + 15


def test_an_established_product_scores_high():
    r = compute_product_score(ProductSignals(
        days_present=90, crawl_count=30, featured_count=30,
        variants_count=9, variants_first=2, stores_count=6,
        category="beaute", countries=["SN"], price=12900, currency="XOF",
    ))
    assert r["winning_score"] >= 85
    assert r["confidence"] == "elevee"


def test_score_is_monotone_in_persistence():
    base = dict(crawl_count=10, featured_count=5, stores_count=2, variants_count=3, variants_first=3)
    jeune = compute_product_score(ProductSignals(days_present=3, **base))
    vieux = compute_product_score(ProductSignals(days_present=60, **base))
    assert vieux["winning_score"] > jeune["winning_score"]
