"""Enrichissement des publicités collectées — fonctions pures, testables.

Le client Meta (`app.services.meta_ads`) renvoie des items « bruts normalisés » :
pays sous forme de *noms* ("Senegal"), dates en chaînes ISO, ni catégorie ni
engagement. Ce module comble ces manques AVANT l'écriture en base :

  • normalize_countries  : noms / codes hétérogènes  → codes ISO ('SN','CI'...)
  • classify_category    : texte créatif             → enum product_category
  • extract_shopify_domain : URL                     → domaine Shopify (ou None)
  • parse_ad_date        : chaîne ISO                 → datetime.date (ou None)
  • build_signals        : enregistrement enrichi     → AdSignals (pour le scoring)

⚠️ Important : la colonne `days_active` est GÉNÉRÉE côté PostgreSQL
(last_seen_at - first_seen_at). On ne l'écrit jamais ; on la recalcule
seulement en mémoire pour nourrir le scoring.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urlparse

from app.services.scoring import AdSignals

# --------------------------------------------------------------------------- #
# Pays : noms (FR/EN) → ISO-3166 alpha-2.                                       #
# Couvre l'Afrique francophone ciblée + quelques marchés fréquents.            #
# --------------------------------------------------------------------------- #
COUNTRY_NAME_TO_ISO: dict[str, str] = {
    # Afrique francophone (cœur de cible)
    "senegal": "SN", "sénégal": "SN",
    "cote d'ivoire": "CI", "côte d'ivoire": "CI", "ivory coast": "CI",
    "cameroon": "CM", "cameroun": "CM",
    "congo": "CG", "republic of the congo": "CG", "congo-brazzaville": "CG",
    "democratic republic of the congo": "CD", "rd congo": "CD", "drc": "CD",
    "mali": "ML",
    "burkina faso": "BF",
    "morocco": "MA", "maroc": "MA",
    "benin": "BJ", "bénin": "BJ",
    "togo": "TG",
    "gabon": "GA",
    "guinea": "GN", "guinée": "GN",
    "rwanda": "RW",
    "algeria": "DZ", "algérie": "DZ",
    "tunisia": "TN", "tunisie": "TN",
    "niger": "NE",
    "chad": "TD", "tchad": "TD",
    "madagascar": "MG",
    # Autres marchés courants
    "nigeria": "NG", "ghana": "GH", "kenya": "KE", "south africa": "ZA",
    "france": "FR", "united states": "US", "usa": "US",
    "united kingdom": "GB", "canada": "CA",
}


def normalize_countries(values: list[str] | None) -> list[str]:
    """Convertit une liste hétérogène (noms et/ou codes) en codes ISO uniques.

    - un code à 2 lettres est conservé tel quel (majuscule) ;
    - un nom connu est traduit via la table ;
    - un nom inconnu est ignoré (on préfère omettre que polluer le filtre Afrique).
    """
    out: list[str] = []
    for v in values or []:
        if not v:
            continue
        token = v.strip()
        if len(token) == 2 and token.isalpha():
            iso = token.upper()
        else:
            iso = COUNTRY_NAME_TO_ISO.get(token.lower())
        if iso and iso not in out:
            out.append(iso)
    return out


# --------------------------------------------------------------------------- #
# Catégorisation : mots-clés FR/EN → enum product_category.                     #
# Ordre = priorité (premier match l'emporte ; 'autre' par défaut).            #
# --------------------------------------------------------------------------- #
CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("sante", (
        "douleur", "articulation", "dos", "posture", "minceur", "aminciss",
        "détox", "detox", "sommeil", "tension", "circulation", "santé", "sante",
        "pain", "relief", "slimming", "joint", "knee", "back ", "therapy",
    )),
    ("beaute", (
        "peau", "visage", "anti-âge", "anti-age", "rides", "cheveux", "épilation",
        "epilation", "maquillage", "ongles", "beauté", "beaute", "lissage",
        "skin", "facial", "wrinkle", "hair", "lash", "beauty", "serum",
    )),
    ("fitness", (
        "muscle", "abdo", "fitness", "sport", "entraînement", "entrainement",
        "gym", "yoga", "fessier", "cardio", "workout", "training", "resistance",
        "posture corrector", "waist trainer",
    )),
    ("maison", (
        "cuisine", "maison", "nettoy", "rangement", "déco", "deco", "jardin",
        "salle de bain", "canapé", "canape", "oreiller", "lampe", "projecteur",
        "kitchen", "home", "clean", "storage", "garden", "lamp", "led",
    )),
    ("tech", (
        "écouteur", "ecouteur", "casque", "chargeur", "batterie", "caméra",
        "camera", "drone", "smartphone", "gadget", "connecté", "connecte",
        "earbud", "headphone", "charger", "battery", "wireless", "bluetooth",
        "smart watch", "tracker", "autonomie",
    )),
    ("automobile", (
        "voiture", "moto", "pneu", "tableau de bord", "siège auto", "siege auto",
        "automobile", "car ", "vehicle", "windshield", "dashboard", "tire",
        "coffre", "pare-brise",
    )),
    ("mode", (
        "robe", "chaussure", "montre", "sac", "lunette", "bijou", "vêtement",
        "vetement", "tenue", "ceinture", "dress", "shoe", "watch", "bag",
        "jewel", "sunglasses", "wear",
    )),
]


def classify_category(*texts: str | None) -> str:
    """Devine la catégorie produit à partir du texte créatif (titre + corps)."""
    blob = " ".join(t for t in texts if t).lower()
    if not blob:
        return "autre"
    for category, keywords in CATEGORY_KEYWORDS:
        if any(kw in blob for kw in keywords):
            return category
    return "autre"


# --------------------------------------------------------------------------- #
# Détection de domaine Shopify depuis l'URL de destination.                     #
# --------------------------------------------------------------------------- #
# Indices d'une boutique Shopify : sous-domaine *.myshopify.com, ou chemins
# typiques (/products/, /collections/, /cart). On reste prudent : sur les
# domaines custom, l'URL seule ne prouve pas Shopify (l'analyse boutique de la
# Phase 3 confirmera via shopify_analyzer).
_SHOPIFY_HINTS = ("/products/", "/collections/", "/cart", "/checkout")


def extract_shopify_domain(url: str | None) -> str | None:
    """Renvoie le domaine si l'URL ressemble à une boutique Shopify, sinon None."""
    if not url:
        return None
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
    except ValueError:
        return None
    # ⚠️ removeprefix, PAS lstrip("www.") : lstrip retire *tous* les caractères
    # de l'ensemble {w, .} en tête ("wellness.com" devenait "ellness.com").
    host = (parsed.netloc or "").lower().removeprefix("www.")
    if not host:
        return None
    if host.endswith(".myshopify.com"):
        return host
    path = (parsed.path or "").lower()
    if any(hint in path for hint in _SHOPIFY_HINTS):
        return host
    return None


# --------------------------------------------------------------------------- #
# Dates.                                                                        #
# --------------------------------------------------------------------------- #
def parse_ad_date(value) -> date | None:
    """Parse une date depuis l'API Meta (ISO datetime/date) → datetime.date."""
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    # Formats vus : '2024-01-15', '2024-01-15T00:00:00+0000'
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# Construction des signaux de scoring.                                          #
# --------------------------------------------------------------------------- #
def _days_active(first: date | None, last: date | None) -> int:
    """Réplique en mémoire la colonne générée DB (pour nourrir le scoring)."""
    start = first or date.today()
    end = last or date.today()
    return max(0, (end - start).days)


def build_signals(record: dict, suggested_price_usd: float | None = None) -> AdSignals:
    """Transforme un enregistrement enrichi en AdSignals pour `compute_score`."""
    return AdSignals(
        days_active=_days_active(record.get("first_seen_at"), record.get("last_seen_at")),
        reactions=int(record.get("reactions_count") or 0),
        comments=int(record.get("comments_count") or 0),
        shares=int(record.get("shares_count") or 0),
        variants=int(record.get("variants_count") or 1),
        countries=record.get("countries") or [],
        category=record.get("category"),
        suggested_price_usd=suggested_price_usd,
    )
