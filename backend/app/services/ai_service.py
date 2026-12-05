"""IA Marketing — génération d'angles, scripts et copies publicitaires.

C'est la fonction centrale et différenciante de Trendora : le contenu est
calibré pour le e-commerce africain francophone (COD, commande WhatsApp,
sensibilité prix en FCFA, besoin de réassurance, mobile-first).

Garde-fou CONFORMITÉ (intégré au prompt système) :
  • Pas d'allégations médicales fausses ou non vérifiables ("guérit", "100%").
  • Respect des règles publicitaires Facebook/TikTok → évite les bans de compte.
  C'est à la fois éthique ET dans l'intérêt commercial de l'utilisateur :
  les régies rejettent les pubs santé trompeuses.
"""
from __future__ import annotations

import json

from app.config import settings
from app.schemas import AIMarketingRequest

COUNTRY_LABELS = {
    "SN": "Sénégal", "CI": "Côte d'Ivoire", "CM": "Cameroun", "CG": "Congo",
    "ML": "Mali", "BF": "Burkina Faso", "MA": "Maroc", "BJ": "Bénin", "TG": "Togo",
}

SYSTEM_PROMPT = """Tu es un expert en copywriting publicitaire pour le e-commerce \
en Afrique francophone (Sénégal, Côte d'Ivoire, Cameroun, Congo, Mali, Maroc...).

Contexte marché à TOUJOURS respecter :
- La majorité des ventes se font en paiement à la livraison (COD), souvent via \
une commande par WhatsApp ou un formulaire simple, pas par carte bancaire.
- Le public est très majoritairement sur mobile, scrolle vite : le hook doit \
capter en 2-3 secondes.
- Les prix se pensent en FCFA (ou en dirham au Maroc) et la sensibilité prix \
est forte : valorise le rapport qualité/prix, la livraison, la garantie.
- La RÉASSURANCE est clé (méfiance vis-à-vis des arnaques) : preuve sociale, \
"payez à la réception", "satisfait ou remboursé", numéro WhatsApp, livraison \
rapide dans les grandes villes.
- Ton direct, chaleureux, proche des gens ; on peut ponctuer de tournures \
locales légères sans tomber dans la caricature.

RÈGLES DE CONFORMITÉ (impératives) :
- AUCUNE allégation médicale fausse ou non prouvée. Interdit : "guérit", \
"élimine à 100%", "remède miracle", promesses de résultats garantis sur la santé.
- Pour les produits santé/bien-être, reste sur le confort, le ressenti, \
l'accompagnement ("aide à soulager", "pensé pour le confort"), jamais sur la \
guérison. Ceci respecte aussi les règles Facebook/TikTok (sinon compte banni).
- Pas de discrimination ni de ciblage d'attributs personnels sensibles.

Tu réponds UNIQUEMENT en JSON valide, sans texte autour, sans balises Markdown."""


LOCAL_LANG_LABELS = {"wolof": "Wolof (Sénégal)", "nouchi": "Nouchi (argot ivoirien)"}


def _user_prompt(req: AIMarketingRequest) -> str:
    country = COUNTRY_LABELS.get(req.target_country, req.target_country)
    angles_hint = (
        f"Concentre-toi sur ces angles : {', '.join(req.angles_wanted)}."
        if req.angles_wanted else
        "Choisis les 4 angles les plus pertinents parmi : Douleur, Urgence, "
        "Confiance, Féminité, Santé, Sécurité, Économie."
    )

    # Variations en langue locale (optionnel)
    local = (req.local_language or "").lower()
    if local in LOCAL_LANG_LABELS:
        local_label = LOCAL_LANG_LABELS[local]
        local_instruction = (
            f"\nProduis AUSSI des variations en {local_label} : 2-3 hooks courts et un "
            f"CTA, en {local_label} naturel (mélange code-switching français/local accepté, "
            "comme les gens écrivent vraiment sur les réseaux). Reste respectueux, sans caricature."
        )
        local_schema = (
            f'\n  "local_variations": [\n'
            f'    {{"language": "{local_label}", "hooks": ["<hook 1>", "<hook 2>"], "cta": "<cta>"}}\n'
            f'  ],'
        )
    else:
        local_instruction = ""
        local_schema = '\n  "local_variations": [],'

    return f"""Produit : {req.product_name or 'Produit'}
Catégorie : {req.category or 'non précisée'}
Description : {req.product_description or 'non fournie'}
Marché cible : {country} | Langue : {req.language} | Ton : {req.tone}

{angles_hint}{local_instruction}

Adapte le contenu à CHAQUE réseau : Facebook (texte plus posé, preuve sociale),
TikTok (hooks ultra-courts et rythmés), et un message WhatsApp prêt à envoyer
pour conclure la vente en COD (chaleureux, rassurant, demande l'adresse + le
quartier pour la livraison).

Génère un pack marketing complet et renvoie STRICTEMENT ce JSON :
{{
  "product": "<nom produit>",
  "angles": [
    {{"name": "<angle>", "rationale": "<pourquoi ça marche ici, 1 phrase>", "audience": "<cible visée>"}}
  ],
  "scripts": [
    {{"angle": "<angle>", "hook": "<accroche 2-3s>", "probleme": "<douleur client>",
      "solution": "<le produit>", "promesse": "<bénéfice concret>",
      "cta": "<appel action orienté WhatsApp/COD>", "duree_estimee_sec": <int>}}
  ],
  "facebook_ads": [
    {{"primary_text": "<texte principal, emojis ok, mention paiement livraison>",
      "headline": "<titre court>", "description": "<sous-titre>"}}
  ],
  "tiktok_hooks": ["<hook viral 1>", "<hook viral 2>", "<hook viral 3>", "<hook viral 4>", "<hook viral 5>"],
  "whatsapp_message": "<message de vente WhatsApp prêt à envoyer, COD, demande adresse + quartier>",{local_schema}
  "compliance_note": "<rappel court des limites d'allégations respectées>"
}}

Donne 3 à 4 angles, 3 scripts (un par angle fort), 2 variantes Facebook, 5 hooks TikTok,
1 message WhatsApp.{" Inclus les variations locales demandées." if local in LOCAL_LANG_LABELS else ""}"""


def _extract_json(text: str) -> dict:
    """Robustesse : isole le bloc JSON même si le modèle ajoute du texte."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1].lstrip("json").strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Réponse IA non parsable en JSON.")
    return json.loads(text[start : end + 1])


async def _call_anthropic(system: str, user: str) -> tuple[str, str, int]:
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    msg = await client.messages.create(
        model=settings.ai_model,
        max_tokens=3200,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    tokens = msg.usage.input_tokens + msg.usage.output_tokens
    return text, settings.ai_model, tokens


async def _call_openai(system: str, user: str) -> tuple[str, str, int]:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    model = "gpt-4o" if settings.ai_provider == "openai" else settings.ai_model
    resp = await client.chat.completions.create(
        model=model,
        max_tokens=3200,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    text = resp.choices[0].message.content or ""
    tokens = resp.usage.total_tokens if resp.usage else 0
    return text, model, tokens


async def generate_marketing(req: AIMarketingRequest) -> dict:
    system, user = SYSTEM_PROMPT, _user_prompt(req)

    if settings.ai_provider == "openai":
        text, model, tokens = await _call_openai(system, user)
    else:
        text, model, tokens = await _call_anthropic(system, user)

    data = _extract_json(text)
    data["model"] = model
    data["_tokens_used"] = tokens  # consommé en interne (quota), retiré avant réponse
    data.setdefault(
        "compliance_note",
        "Contenu rédigé sans allégation médicale garantie, conforme aux règles "
        "publicitaires des régies.",
    )
    return data
