"""Score « produit gagnant » déduit du suivi des catalogues Shopify.

Pourquoi ce module existe à côté de `scoring.py` : l'API Meta Ad Library ne
renvoie pas les publicités commerciales hors UE, et le Creative Center TikTok
ne couvre pas l'Afrique subsaharienne. Les signaux publicitaires (longévité
d'une pub, engagement) sont donc inaccessibles sur ces marchés. On les
remplace par des signaux observables sur des endpoints publics : ce qu'une
boutique garde à son catalogue, met en avant, réapprovisionne, et ce que
plusieurs boutiques vendent en même temps.

Comme pour `scoring.py`, le score est une moyenne pondérée de composantes
bornées 0-100, et chaque résultat porte son explication : un score opaque
n'aide personne à décider.

    cross_store     35 %  plusieurs boutiques le vendent → il perce
    persistence     30 %  gardé au catalogue → il se vend
    featured        20 %  maintenu en page d'accueil → le vendeur y croit
    variant_growth  15 %  variantes ajoutées → il réapprovisionne

`cross_store` pèse le plus car c'est le seul signal exploitable dès le
premier passage ; les trois autres n'ont de sens qu'une fois l'historique
constitué, ce que `confidence` indique honnêtement.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field

# Catégories où le paiement à la livraison fonctionne bien en Afrique de l'Ouest.
COD_FRIENDLY = {"sante", "beaute", "maison", "fitness", "mode", "tech"}

# Marchés visés (mêmes codes que le reste de l'application).
AFRICA_COUNTRIES = {"SN", "CI", "CM", "CG", "ML", "BF", "MA", "BJ", "TG", "GA", "GN"}

# Fourchette de prix qui convertit le mieux en COD : ~8 000 à 35 000 FCFA.
PRICE_SWEET_SPOT_USD = (13.0, 58.0)

# Taux indicatif FCFA → USD. Approximation assumée : on classe dans une
# fourchette large, pas on ne facture — une précision au centime n'apporterait
# rien et vieillirait mal.
FCFA_PER_USD = 600.0

WEIGHTS = {"cross_store": 0.35, "persistence": 0.30, "featured": 0.20, "variant_growth": 0.15}


@dataclass
class ProductSignals:
    """Ce qu'on observe d'un produit, agrégé sur tous les passages du worker."""
    days_present: int = 0          # écart entre premier et dernier repérage
    crawl_count: int = 0           # nombre de passages où le produit était là
    featured_count: int = 0        # passages où il était en page d'accueil
    variants_count: int = 1        # variantes aujourd'hui
    variants_first: int | None = None   # variantes au premier repérage
    stores_count: int = 1          # boutiques suivies qui le vendent
    price: float | None = None     # prix dans la devise de la boutique
    currency: str | None = None    # 'XOF', 'USD', ...
    category: str | None = None
    countries: list[str] = field(default_factory=list)


def normalize_product_key(title: str | None) -> str:
    """Clé de recoupement inter-boutiques à partir du titre.

    Deux boutiques vendent le même produit sous des titres jamais identiques
    (« Correcteur de Posture », « correcteur posture dos — PROMO »). On réduit
    au squelette : sans accents, sans ponctuation, sans mots vides fréquents,
    mots triés pour que l'ordre n'importe pas.
    """
    if not title:
        return ""
    text = unicodedata.normalize("NFKD", title.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    stop = {
        "le", "la", "les", "de", "du", "des", "un", "une", "pour", "et", "en",
        "the", "a", "of", "for", "with", "avec", "promo", "solde", "nouveau",
        "new", "pack", "lot", "set", "original", "qualite", "premium",
    }
    words = sorted({w for w in text.split() if len(w) > 2 and w not in stop})
    return " ".join(words)


def product_tokens(title: str | None) -> set[str]:
    """Jeu de mots significatifs d'un titre, pour comparer deux produits."""
    return set(normalize_product_key(title).split()) if title else set()


def count_stores_per_product(items: list[dict], threshold: float = 0.55) -> dict:
    """Pour chaque produit, le nombre de boutiques distinctes vendant un produit similaire.

    Une égalité de clé exacte est trop fragile : « correcteur posture dos » et
    « correcteur posture » désignent le même produit mais ne se recoupaient
    pas. On compare donc les jeux de mots par indice de Jaccard
    (intersection / union) avec un seuil.

    Pour éviter de comparer tout le monde à tout le monde, on passe par un
    index inversé mot → produits : seuls les produits partageant au moins un
    mot sont comparés.

    items : [{"id": ..., "store_id": ..., "tokens": set[str]}]
    """
    index: dict[str, list[int]] = {}
    for i, it in enumerate(items):
        for tok in it["tokens"]:
            index.setdefault(tok, []).append(i)

    result: dict = {}
    for i, it in enumerate(items):
        tokens = it["tokens"]
        if not tokens:
            result[it["id"]] = 1
            continue
        candidates = {j for tok in tokens for j in index.get(tok, []) if j != i}
        stores = {it["store_id"]}
        for j in candidates:
            other = items[j]["tokens"]
            union = tokens | other
            if union and len(tokens & other) / len(union) >= threshold:
                stores.add(items[j]["store_id"])
        result[it["id"]] = len(stores)
    return result


def _persistence_score(days_present: int) -> float:
    """Longévité au catalogue. Courbe saturante : ~30 jours → 80."""
    if days_present <= 0:
        return 0.0
    return round(100 * (1 - math.exp(-days_present / 18.0)), 1)


def _featured_score(featured_count: int, crawl_count: int) -> float:
    """Part des passages où le produit était mis en avant."""
    if crawl_count <= 0:
        return 0.0
    return round(100 * min(1.0, featured_count / crawl_count), 1)


def _variant_growth_score(current: int, first: int | None) -> float:
    """Variantes ajoutées depuis le premier repérage.

    Sans historique (first inconnu), on ne peut rien conclure : 0, et c'est
    `confidence` qui signale que la donnée manque — plutôt qu'un score inventé.
    """
    if first is None:
        return 0.0
    gained = max(0, current - first)
    if gained == 0:
        return 0.0
    return round(min(100.0, 40 * math.log2(gained + 1)), 1)


def _cross_store_score(stores_count: int) -> float:
    """Nombre de boutiques suivies qui vendent le produit.

    Une seule boutique n'apprend rien (plancher bas) ; à partir de trois, le
    produit circule vraiment dans l'écosystème.

    La pente est calibrée pour saturer vers 11-12 boutiques, pas 4 : dans un
    annuaire de plusieurs dizaines de boutiques, il faut pouvoir distinguer
    « quelques vendeurs » de « tout le monde s'y met ».
    """
    if stores_count <= 1:
        return 15.0
    return round(min(100.0, 15 + 25 * math.log2(stores_count)), 1)


def _confidence(s: ProductSignals) -> str:
    """Fiabilité du score, fondée sur l'historique disponible.

    Un produit vu une seule fois ne porte aucune tendance : le dire est plus
    utile que d'afficher un score net qui inspirerait une confiance imméritée.
    """
    if s.crawl_count <= 1:
        return "faible"
    if s.crawl_count <= 5:
        return "moyenne"
    return "elevee"


def _price_usd(price: float | None, currency: str | None) -> float | None:
    if price is None:
        return None
    if (currency or "").upper() in {"XOF", "XAF"}:
        return price / FCFA_PER_USD
    return price


def africa_potential(s: ProductSignals) -> int:
    """Pertinence pour le marché africain francophone (0-100)."""
    score = 30
    if any(c in AFRICA_COUNTRIES for c in s.countries):
        score += 40
    if s.category in COD_FRIENDLY:
        score += 15
    usd = _price_usd(s.price, s.currency)
    if usd is not None and PRICE_SWEET_SPOT_USD[0] <= usd <= PRICE_SWEET_SPOT_USD[1]:
        score += 15
    return min(100, score)


def compute_product_score(s: ProductSignals) -> dict:
    """Score global + composantes + explication lisible."""
    components = {
        "cross_store": _cross_store_score(s.stores_count),
        "persistence": _persistence_score(s.days_present),
        "featured": _featured_score(s.featured_count, s.crawl_count),
        "variant_growth": _variant_growth_score(s.variants_count, s.variants_first),
    }
    total = sum(components[k] * w for k, w in WEIGHTS.items())

    bits = []
    if s.stores_count > 1:
        bits.append(f"vendu par {s.stores_count} boutiques suivies")
    if s.days_present > 0:
        bits.append(f"au catalogue depuis {s.days_present} j")
    if s.featured_count > 0:
        bits.append(f"mis en avant {s.featured_count}×")
    if s.variants_first is not None and s.variants_count > s.variants_first:
        bits.append(f"+{s.variants_count - s.variants_first} variantes")
    if not bits:
        bits.append("repéré une seule fois, aucune tendance mesurable")

    return {
        "winning_score": int(round(total)),
        "confidence": _confidence(s),
        "africa_potential": africa_potential(s),
        "components": {k: round(v, 1) for k, v in components.items()},
        "explanation": ", ".join(bits) + ".",
    }
