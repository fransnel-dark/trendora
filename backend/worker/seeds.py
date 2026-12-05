"""Graines de collecte : QUOI collecter et OÙ.

- AFRICA_TARGET_COUNTRIES : marchés africains francophones visés (codes ISO).
- SEED_QUERIES            : termes de recherche FR qui font remonter les
                            produits dropshipping typiques, groupés par thème.
- DEMO_ADS               : jeu d'annonces synthétiques réalistes pour amorcer
                            la base SANS token Meta (mode `--demo`), afin de
                            voir tout le flux de bout en bout (collecte →
                            scoring → API → dashboard).

Ajustez librement ces listes : ce sont des paramètres produit, pas du code.
"""
from __future__ import annotations

from datetime import date, timedelta

# Marchés visés (Afrique francophone). Servent de pays par défaut au worker.
AFRICA_TARGET_COUNTRIES: list[str] = ["SN", "CI", "CM", "ML", "BF", "BJ", "TG", "CG", "GA", "MA"]

# Requêtes de départ. Quelques angles génériques qui captent un large flux de
# produits e-commerce ; la catégorisation fine est faite ensuite par enrich.
SEED_QUERIES: list[str] = [
    # santé / minceur
    "ceinture minceur", "correcteur posture", "appareil anti douleur",
    # beauté
    "sérum visage", "épilateur", "lisseur cheveux",
    # maison
    "lampe projecteur", "organiseur cuisine", "nettoyeur",
    # fitness
    "appareil abdo", "bande résistance", "tapis yoga",
    # tech
    "écouteurs sans fil", "montre connectée", "mini caméra",
    # mode
    "montre homme", "lunettes soleil", "sac à main",
]


def _d(days_ago: int) -> date:
    return date.today() - timedelta(days=days_ago)


# Annonces de démonstration — forme déjà « normalisée » (comme la sortie du
# client Meta), mais avec pays en ISO + engagement renseignés pour exercer le
# scoring. Marquées raw.source = "demo" pour être repérables/supprimables.
DEMO_ADS: list[dict] = [
    {
        "external_id": "demo-001",
        "platform": "facebook",
        "page_name": "Boutique Wellness SN",
        "page_id": "demo-page-1",
        "headline": "Fini les douleurs de dos en 10 minutes",
        "body_text": "Le correcteur de posture n°1 au Sénégal. Paiement à la livraison. "
                     "Commandez sur WhatsApp, livraison Dakar 24h.",
        "cta_text": "Commander",
        "media_type": "video",
        "landing_url": "https://wellness-sn.myshopify.com/products/correcteur-posture",
        "countries": ["SN", "CI"],
        "languages": ["fr"],
        "first_seen_at": _d(38),
        "last_seen_at": _d(0),
        "variants_count": 7,
        "reactions_count": 4200,
        "comments_count": 860,
        "shares_count": 540,
        "raw": {"source": "demo"},
    },
    {
        "external_id": "demo-002",
        "platform": "facebook",
        "page_name": "Glow Beauté CI",
        "page_id": "demo-page-2",
        "headline": "Une peau éclatante en 2 semaines",
        "body_text": "Sérum vitamine C. Résultats visibles ou remboursé. "
                     "Paiement à la livraison à Abidjan.",
        "cta_text": "J'en profite",
        "media_type": "image",
        "landing_url": "https://glow-ci.myshopify.com/products/serum-vitamine-c",
        "countries": ["CI", "SN", "ML"],
        "languages": ["fr"],
        "first_seen_at": _d(22),
        "last_seen_at": _d(0),
        "variants_count": 4,
        "reactions_count": 1800,
        "comments_count": 310,
        "shares_count": 120,
        "raw": {"source": "demo"},
    },
    {
        "external_id": "demo-003",
        "platform": "instagram",
        "page_name": "TechDeals Afrique",
        "page_id": "demo-page-3",
        "headline": "Le son qui change tout",
        "body_text": "Écouteurs sans fil Bluetooth, autonomie 8h. Livraison Cameroun. "
                     "Paiement à la réception.",
        "cta_text": "Acheter",
        "media_type": "video",
        "landing_url": "https://techdeals-afrique.com/products/ecouteurs-pro",
        "countries": ["CM", "GA", "CG"],
        "languages": ["fr"],
        "first_seen_at": _d(12),
        "last_seen_at": _d(0),
        "variants_count": 3,
        "reactions_count": 640,
        "comments_count": 95,
        "shares_count": 40,
        "raw": {"source": "demo"},
    },
    {
        "external_id": "demo-004",
        "platform": "facebook",
        "page_name": "Maison Pratique",
        "page_id": "demo-page-4",
        "headline": "Votre cuisine enfin rangée",
        "body_text": "Organiseur multifonction. Gain de place garanti. "
                     "Paiement à la livraison partout au Mali.",
        "cta_text": "Commander",
        "media_type": "image",
        "landing_url": "https://maison-pratique.myshopify.com/products/organiseur-cuisine",
        "countries": ["ML", "BF", "SN"],
        "languages": ["fr"],
        "first_seen_at": _d(5),
        "last_seen_at": _d(0),
        "variants_count": 2,
        "reactions_count": 210,
        "comments_count": 28,
        "shares_count": 9,
        "raw": {"source": "demo"},
    },
    {
        "external_id": "demo-005",
        "platform": "facebook",
        "page_name": "FitLife CI",
        "page_id": "demo-page-5",
        "headline": "Des abdos visibles sans salle de sport",
        "body_text": "Appareil d'entraînement abdominal compact. 15 min par jour. "
                     "Paiement à la livraison à Abidjan et Bouaké.",
        "cta_text": "Je commande",
        "media_type": "video",
        "landing_url": "https://fitlife-ci.myshopify.com/products/appareil-abdo",
        "countries": ["CI", "BJ", "TG"],
        "languages": ["fr"],
        "first_seen_at": _d(45),
        "last_seen_at": _d(0),
        "variants_count": 9,
        "reactions_count": 7800,
        "comments_count": 1500,
        "shares_count": 980,
        "raw": {"source": "demo"},
    },
]


# Bibliothèque produits curée (Phase 4). Chaque produit porte des angles + des
# scripts pré-générés (rédigés à la main, conformes : aucune allégation médicale)
# et se relie aux annonces de démo de même catégorie via leurs external_id.
CURATED_PRODUCTS: list[dict] = [
    {
        "name": "Correcteur de posture",
        "slug": "correcteur-de-posture",
        "category": "sante",
        "description": "Sangle ajustable qui aide à se tenir plus droit au quotidien. "
                       "Léger, discret sous les vêtements, taille unique.",
        "cost_price": 4.5,
        "suggested_price": 14900,
        "images": [],
        "trend_score": 88,
        "related_external_ids": ["demo-001"],
        "marketing_angles": [
            {"name": "Douleur", "rationale": "Cible l'inconfort de dos lié aux longues journées assises.",
             "audience": "Travailleurs de bureau, couturières, chauffeurs"},
            {"name": "Confiance", "rationale": "Une posture droite renvoie une image plus assurée.",
             "audience": "Jeunes actifs soucieux de leur image"},
        ],
        "ad_scripts": [
            {"angle": "Douleur", "hook": "Ton dos te fait souffrir après le boulot ?",
             "probleme": "Rester courbé toute la journée fatigue le dos.",
             "solution": "Le correcteur t'aide à garder une posture droite sans y penser.",
             "promesse": "Plus de confort au fil de la journée.",
             "cta": "Commande sur WhatsApp, paiement à la livraison.", "duree_estimee_sec": 20},
        ],
    },
    {
        "name": "Sérum éclat vitamine C",
        "slug": "serum-eclat-vitamine-c",
        "category": "beaute",
        "description": "Sérum visage à la vitamine C pour un teint plus lumineux et uniforme. "
                       "Format 30 ml, application matin et soir.",
        "cost_price": 3.2,
        "suggested_price": 12900,
        "images": [],
        "trend_score": 81,
        "related_external_ids": ["demo-002"],
        "marketing_angles": [
            {"name": "Féminité", "rationale": "Promet un teint éclatant, désir esthétique fort.",
             "audience": "Femmes 20-40 ans, soin de la peau"},
            {"name": "Confiance", "rationale": "Satisfait ou remboursé : lève la peur de l'arnaque.",
             "audience": "Premières acheteuses en ligne"},
        ],
        "ad_scripts": [
            {"angle": "Féminité", "hook": "Envie d'un teint qui illumine ton visage ?",
             "probleme": "Teint terne et marques qui manquent d'éclat.",
             "solution": "Un sérum vitamine C à intégrer à ta routine.",
             "promesse": "Une peau visiblement plus lumineuse en quelques semaines.",
             "cta": "Écris-nous sur WhatsApp, tu payes à la réception.", "duree_estimee_sec": 18},
        ],
    },
    {
        "name": "Écouteurs sans fil Pro",
        "slug": "ecouteurs-sans-fil-pro",
        "category": "tech",
        "description": "Écouteurs Bluetooth avec boîtier de charge, autonomie longue, "
                       "compatibles tous smartphones.",
        "cost_price": 6.0,
        "suggested_price": 17900,
        "images": [],
        "trend_score": 76,
        "related_external_ids": ["demo-003"],
        "marketing_angles": [
            {"name": "Économie", "rationale": "Le son premium à prix accessible.",
             "audience": "Étudiants, jeunes urbains"},
            {"name": "Urgence", "rationale": "Stock limité crée la rareté.",
             "audience": "Acheteurs impulsifs mobile"},
        ],
        "ad_scripts": [
            {"angle": "Économie", "hook": "Un son de qualité sans te ruiner ?",
             "probleme": "Les écouteurs filaires s'abîment vite.",
             "solution": "Des écouteurs sans fil fiables avec boîtier de charge.",
             "promesse": "Écoute toute la journée, sans fil.",
             "cta": "Commande maintenant, livraison + paiement à la réception.", "duree_estimee_sec": 15},
        ],
    },
    {
        "name": "Organiseur de cuisine modulable",
        "slug": "organiseur-cuisine-modulable",
        "category": "maison",
        "description": "Rangement extensible pour placards et plan de travail. "
                       "Gain de place immédiat, montage sans outil.",
        "cost_price": 5.5,
        "suggested_price": 13900,
        "images": [],
        "trend_score": 69,
        "related_external_ids": ["demo-004"],
        "marketing_angles": [
            {"name": "Économie", "rationale": "Optimise l'espace sans refaire la cuisine.",
             "audience": "Familles, petits logements"},
            {"name": "Confiance", "rationale": "Démonstration avant/après très visuelle.",
             "audience": "Mères de famille"},
        ],
        "ad_scripts": [
            {"angle": "Économie", "hook": "Ta cuisine déborde et tu manques de place ?",
             "probleme": "Placards encombrés, vaisselle qui s'empile.",
             "solution": "Un organiseur modulable qui double l'espace utile.",
             "promesse": "Une cuisine rangée en quelques minutes.",
             "cta": "Commande sur WhatsApp, tu payes à la livraison.", "duree_estimee_sec": 20},
        ],
    },
    {
        "name": "Roue d'entraînement abdominal",
        "slug": "roue-entrainement-abdominal",
        "category": "fitness",
        "description": "Appareil compact pour travailler le gainage à la maison. "
                       "Quelques minutes par jour, sans abonnement salle.",
        "cost_price": 3.8,
        "suggested_price": 11900,
        "images": [],
        "trend_score": 84,
        "related_external_ids": ["demo-005"],
        "marketing_angles": [
            {"name": "Santé", "rationale": "S'entraîner chez soi, sans contrainte (confort, pas de promesse médicale).",
             "audience": "Hommes 18-35 ans, débutants fitness"},
            {"name": "Économie", "rationale": "Alternative économique à la salle de sport.",
             "audience": "Budgets serrés"},
        ],
        "ad_scripts": [
            {"angle": "Santé", "hook": "Pas le temps d'aller à la salle ?",
             "probleme": "Difficile de s'entraîner régulièrement.",
             "solution": "Une roue abdominale à utiliser chez toi, 15 min par jour.",
             "promesse": "Un entraînement simple, à ton rythme.",
             "cta": "Commande sur WhatsApp, paiement à la livraison.", "duree_estimee_sec": 18},
        ],
    },
    {
        "name": "Organisateur de coffre de voiture",
        "slug": "organisateur-coffre-voiture",
        "category": "automobile",
        "description": "Bac pliable antidérapant pour garder le coffre rangé. "
                       "Compartiments modulables, se plie à plat.",
        "cost_price": 6.5,
        "suggested_price": 15900,
        "images": [],
        "trend_score": 61,
        "related_external_ids": [],  # pas d'annonce de démo associée → \"pubs similaires\" vide
        "marketing_angles": [
            {"name": "Économie", "rationale": "Protège le coffre et évite les achats en double.",
             "audience": "Automobilistes, familles"},
        ],
        "ad_scripts": [
            {"angle": "Économie", "hook": "Ton coffre, c'est le désordre total ?",
             "probleme": "Les courses roulent et s'abîment dans le coffre.",
             "solution": "Un organisateur pliable qui maintient tout en place.",
             "promesse": "Un coffre rangé à chaque trajet.",
             "cta": "Commande sur WhatsApp, paiement à la réception.", "duree_estimee_sec": 16},
        ],
    },
]
