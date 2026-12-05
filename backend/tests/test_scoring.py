"""Tests du scoring « produit gagnant » — déterministe et transparent."""
from app.services.scoring import (
    AdSignals,
    africa_potential,
    compute_score,
    _confidence,
    _engagement_score,
    _longevity_score,
    _variants_score,
)

STRONG = AdSignals(days_active=45, reactions=7800, comments=1500, shares=980,
                   variants=9, countries=["CI", "SN"], category="fitness")
WEAK = AdSignals(days_active=1, reactions=0, comments=0, shares=0, variants=1)


def test_compute_score_keys():
    out = compute_score(STRONG)
    assert set(out) >= {"winning_score", "confidence", "africa_potential", "components", "explanation"}
    assert set(out["components"]) == {"longevity", "engagement", "variants"}


def test_strong_ad_scores_high_with_high_confidence():
    out = compute_score(STRONG)
    assert out["winning_score"] >= 80
    assert out["confidence"] == "elevee"
    assert 0 <= out["winning_score"] <= 100


def test_weak_ad_scores_low_with_low_confidence():
    out = compute_score(WEAK)
    assert out["winning_score"] < 30
    assert out["confidence"] == "faible"


def test_score_bounds_never_exceed_100():
    extreme = AdSignals(days_active=3650, reactions=10**9, comments=10**9,
                        shares=10**9, variants=10_000, countries=["SN"], category="sante")
    out = compute_score(extreme)
    assert 0 <= out["winning_score"] <= 100
    assert out["components"]["engagement"] <= 100
    assert out["components"]["variants"] <= 100


def test_longevity_curve():
    assert _longevity_score(0) == 0.0
    assert 45 <= _longevity_score(14) <= 65          # ~54
    assert _longevity_score(60) > 90                 # sature haut
    # monotone croissant
    assert _longevity_score(30) > _longevity_score(10)


def test_engagement_weights_comments_and_shares_more_than_reactions():
    # 100 commentaires (×3) doivent peser plus que 100 réactions (×1)
    assert _engagement_score(0, 100, 0) > _engagement_score(100, 0, 0)
    assert _engagement_score(0, 0, 0) == 0.0


def test_variants_score():
    assert _variants_score(1) == 20.0
    assert _variants_score(2) > 20.0
    assert _variants_score(10_000) == 100.0          # plafonné


def test_score_is_monotonic_in_engagement():
    base = AdSignals(days_active=20, reactions=100, comments=10, shares=5, variants=3, countries=["SN"])
    more = AdSignals(days_active=20, reactions=5000, comments=800, shares=400, variants=3, countries=["SN"])
    assert compute_score(more)["winning_score"] >= compute_score(base)["winning_score"]


def test_confidence_mapping_by_data_completeness():
    assert _confidence(AdSignals()) == "faible"                                  # 0 point
    assert _confidence(AdSignals(days_active=5)) == "faible"                     # 1 point
    assert _confidence(AdSignals(days_active=5, reactions=10)) == "moyenne"      # 2 points
    assert _confidence(AdSignals(days_active=5, reactions=10, variants=3)) == "elevee"  # 3
    full = AdSignals(days_active=5, reactions=10, variants=3, countries=["SN"])
    assert _confidence(full) == "elevee"                                         # 4


def test_africa_potential_targets_and_price_window():
    # Ciblé Afrique + catégorie COD + prix dans le sweet spot → maximal
    s = AdSignals(countries=["SN"], category="sante", suggested_price_usd=25)
    assert africa_potential(s) == 100
    # Hors Afrique, sans catégorie ni prix → base
    assert africa_potential(AdSignals()) == 30
    # Prix trop bas pénalisé
    cheap = AdSignals(countries=["SN"], category="sante", suggested_price_usd=5)
    assert africa_potential(cheap) < 100
    assert 0 <= africa_potential(cheap) <= 100
