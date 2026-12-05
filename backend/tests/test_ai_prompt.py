"""Tests du constructeur de prompt IA (formats par réseau + langues locales)."""
from app.schemas import AIMarketingRequest
from app.services.ai_service import _user_prompt


def test_prompt_always_requests_whatsapp_and_networks():
    p = _user_prompt(AIMarketingRequest(product_name="Correcteur de posture",
                                        category="sante", target_country="SN"))
    assert '"whatsapp_message"' in p
    assert '"local_variations": []' in p          # vide par défaut
    assert "WhatsApp" in p and "COD" in p
    # le schéma JSON attendu contient bien tous les blocs réseau
    for key in ('"angles"', '"scripts"', '"facebook_ads"', '"tiktok_hooks"'):
        assert key in p


def test_prompt_requests_wolof_variations_when_asked():
    p = _user_prompt(AIMarketingRequest(product_name="Sérum visage", category="beaute",
                                        target_country="SN", local_language="wolof"))
    assert "Wolof" in p
    assert '"language": "Wolof' in p              # schéma local_variations rempli


def test_prompt_requests_nouchi_variations_when_asked():
    p = _user_prompt(AIMarketingRequest(product_name="Appareil abdo", category="fitness",
                                        target_country="CI", local_language="nouchi"))
    assert "Nouchi" in p


def test_prompt_includes_country_label_and_tone():
    p = _user_prompt(AIMarketingRequest(product_name="X", target_country="CI", tone="emotionnel"))
    assert "Côte d'Ivoire" in p
    assert "emotionnel" in p


def test_prompt_respects_requested_angles():
    p = _user_prompt(AIMarketingRequest(product_name="X", angles_wanted=["Douleur", "Urgence"]))
    assert "Douleur" in p and "Urgence" in p
