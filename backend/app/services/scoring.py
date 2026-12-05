"""Scoring « produit gagnant ».

Le score est volontairement TRANSPARENT et déterministe (pas de boîte noire) :
chaque composante est documentée et renvoyée dans le détail, pour que
l'e-commerçant comprenne *pourquoi* un produit est noté ainsi.

Score final (0..100) = moyenne pondérée de 3 signaux :
  • Longévité (45%)   — une pub qui tourne longtemps est validée par le marché.
  • Engagement (35%)  — réactions + commentaires + partages (échelle log).
  • Variantes (20%)   — beaucoup de créatifs = l'annonceur scale / teste = bon signe.

Le « Potentiel Afrique » est un score séparé qui mesure l'adéquation au
marché africain francophone (ciblage, gamme de prix compatible COD, catégorie).
"""
import math
from dataclasses import dataclass

AFRICA_COUNTRIES = {"SN", "CI", "CM", "CG", "ML", "BF", "MA", "BJ", "TG", "GA", "GN", "RW", "DZ", "TN"}

# Catégories qui performent historiquement bien en dropshipping COD en Afrique.
HIGH_FIT_CATEGORIES = {"sante", "beaute", "maison", "fitness"}

WEIGHTS = {"longevity": 0.45, "engagement": 0.35, "variants": 0.20}


@dataclass
class AdSignals:
    days_active: int = 0
    reactions: int = 0
    comments: int = 0
    shares: int = 0
    variants: int = 1
    countries: list[str] | None = None
    category: str | None = None
    suggested_price_usd: float | None = None


def _longevity_score(days: int) -> float:
    """Courbe saturante : 0j→0, ~14j→70, 30j→~88, 60j+→~98.
    Une pub active >2 semaines est déjà un signal fort de rentabilité."""
    if days <= 0:
        return 0.0
    return round(100 * (1 - math.exp(-days / 18)), 1)


def _engagement_score(reactions: int, comments: int, shares: int) -> float:
    """Échelle logarithmique : l'engagement absolu varie énormément.
    Les commentaires et partages pèsent plus (intention plus forte que un like)."""
    weighted = reactions + comments * 3 + shares * 5
    if weighted <= 0:
        return 0.0
    # log10(50k) ≈ 4.7 → on cale 50k pondéré ≈ 100.
    return round(min(100.0, math.log10(weighted + 1) / 4.7 * 100), 1)


def _variants_score(variants: int) -> float:
    """1 variante→20, 3→~55, 6→~80, 10+→100.
    Plus l'annonceur multiplie les créatifs, plus il investit (= ça marche)."""
    if variants <= 1:
        return 20.0
    return round(min(100.0, 20 + math.log2(variants) * 27), 1)


def _confidence(signals: AdSignals) -> str:
    """Confiance = complétude des données. Peu de data → score peu fiable."""
    points = 0
    if signals.days_active > 0:
        points += 1
    if (signals.reactions + signals.comments + signals.shares) > 0:
        points += 1
    if signals.variants > 1:
        points += 1
    if signals.countries:
        points += 1
    return {0: "faible", 1: "faible", 2: "moyenne", 3: "elevee", 4: "elevee"}[points]


def africa_potential(signals: AdSignals) -> int:
    """0..100 : adéquation marché africain francophone."""
    score = 30.0  # base
    countries = set(signals.countries or [])

    # +40 si déjà ciblé en Afrique (preuve directe)
    if countries & AFRICA_COUNTRIES:
        score += 40
    # +15 si catégorie performante en COD
    if signals.category in HIGH_FIT_CATEGORIES:
        score += 15
    # Gamme de prix : sweet spot du COD africain ~ 8 000–35 000 FCFA (≈ 13–58 USD)
    price = signals.suggested_price_usd
    if price is not None:
        if 13 <= price <= 58:
            score += 15
        elif price < 13 or price > 90:
            score -= 10
    return int(max(0, min(100, round(score))))


def compute_score(signals: AdSignals) -> dict:
    """Renvoie le score complet + détail des composantes (transparence)."""
    longevity = _longevity_score(signals.days_active)
    engagement = _engagement_score(signals.reactions, signals.comments, signals.shares)
    variants = _variants_score(signals.variants)

    winning = (
        longevity * WEIGHTS["longevity"]
        + engagement * WEIGHTS["engagement"]
        + variants * WEIGHTS["variants"]
    )
    winning_score = int(round(winning))
    conf = _confidence(signals)
    afr = africa_potential(signals)

    # Explication lisible pour l'utilisateur
    bits = []
    if signals.days_active >= 21:
        bits.append(f"diffusée depuis {signals.days_active} jours (validée)")
    elif signals.days_active > 0:
        bits.append(f"jeune campagne ({signals.days_active} j)")
    if variants >= 70:
        bits.append("nombreuses variantes (annonceur en phase de scaling)")
    if engagement >= 60:
        bits.append("fort engagement")
    explanation = "Produit " + (
        "très prometteur" if winning_score >= 75
        else "intéressant" if winning_score >= 55
        else "à surveiller"
    ) + (" — " + ", ".join(bits) if bits else "") + "."

    return {
        "winning_score": winning_score,
        "confidence": conf,
        "africa_potential": afr,
        "components": {
            "longevity": longevity,
            "engagement": engagement,
            "variants": variants,
        },
        "explanation": explanation,
    }
