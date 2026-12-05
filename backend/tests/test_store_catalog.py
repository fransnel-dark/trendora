"""Relevé de catalogue multi-plateforme.

Les appels réseau sont remplacés : ces tests vérifient la normalisation,
c'est-à-dire que deux plateformes aux formats différents produisent la
même structure pour le scoring.
"""
import asyncio

import pytest

from app.services import store_catalog as sc


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def fake_fetch(routes: dict):
    """Renvoie une réponse selon un fragment présent dans l'URL."""
    async def _fetch(_client, url):
        for fragment, payload in routes.items():
            if fragment in url:
                return FakeResponse(payload)
        return None
    return _fetch


WOO_PRODUCT = {
    "id": 412,
    "name": "Correcteur de posture dos",
    "slug": "correcteur-posture-dos",
    "prices": {"price": "1450000", "regular_price": "1800000",
               "currency_code": "XOF", "currency_minor_unit": 2},
    "images": [{"src": "https://x.test/img.jpg"}],
    "variations": [{"id": 1}, {"id": 2}, {"id": 3}],
}


def test_normalisation_woocommerce(monkeypatch):
    monkeypatch.setattr(sc, "_fetch", fake_fetch({
        "featured=true": [WOO_PRODUCT],
        "wc/store/v1/products": [WOO_PRODUCT],
    }))
    result = asyncio.run(sc._fetch_woocommerce("boutique.ci"))

    assert result["platform"] == "woocommerce"
    assert result["currency"] == "XOF"
    item = result["products"][0]
    assert item["external_id"] == 412
    assert item["title"] == "Correcteur de posture dos"
    assert item["handle"] == "correcteur-posture-dos"
    assert item["price_min"] == 14500.0      # 1450000 / 10^2
    assert item["price_max"] == 18000.0
    assert item["variants_count"] == 3
    assert item["is_featured"] is True
    assert item["image_url"] == "https://x.test/img.jpg"


def test_produit_sans_variation_compte_pour_un(monkeypatch):
    """Un produit simple WooCommerce n'a pas de 'variations'.

    Le renvoyer à 0 ferait croire à une perte de variantes au relevé
    suivant et déclencherait un faux signal de croissance.
    """
    simple = {**WOO_PRODUCT, "variations": []}
    monkeypatch.setattr(sc, "_fetch", fake_fetch({"wc/store/v1/products": [simple]}))
    result = asyncio.run(sc._fetch_woocommerce("boutique.ci"))
    assert result["products"][0]["variants_count"] == 1


def test_pagination_s_arrete_sur_page_incomplete(monkeypatch):
    """Une page plus courte que la taille demandée est la dernière."""
    calls = []

    async def _fetch(_client, url):
        calls.append(url)
        if "featured=true" in url:
            return FakeResponse([])
        return FakeResponse([WOO_PRODUCT] * 3)   # < WOO_PER_PAGE

    monkeypatch.setattr(sc, "_fetch", _fetch)
    result = asyncio.run(sc._fetch_woocommerce("boutique.ci"))
    assert len(result["products"]) == 3
    assert sum("&page=" in c for c in calls) == 1   # une seule page de produits


def test_detection_plateforme(monkeypatch):
    monkeypatch.setattr(sc, "_fetch", fake_fetch({"products.json": {"products": []}}))
    assert asyncio.run(sc.detect_platform("x.com")) == sc.SHOPIFY

    monkeypatch.setattr(sc, "_fetch", fake_fetch({"wc/store/v1/products": []}))
    assert asyncio.run(sc.detect_platform("x.com")) == sc.WOOCOMMERCE

    monkeypatch.setattr(sc, "_fetch", fake_fetch({}))
    assert asyncio.run(sc.detect_platform("x.com")) is None


def test_plateforme_erronee_retombe_sur_la_detection(monkeypatch):
    """Une boutique enregistrée Shopify peut avoir migré vers Woo.

    Sans ce repli, elle resterait silencieusement sans relevé.
    """
    monkeypatch.setattr(sc, "_fetch", fake_fetch({
        "wc/store/v1/products": [WOO_PRODUCT],
    }))
    result = asyncio.run(sc.fetch_catalog("boutique.ci", platform="shopify"))
    assert result is not None and result["platform"] == "woocommerce"


def test_boutique_injoignable(monkeypatch):
    monkeypatch.setattr(sc, "_fetch", fake_fetch({}))
    assert asyncio.run(sc.fetch_catalog("inexistante.test")) is None


def test_reponse_non_json_ne_leve_pas(monkeypatch):
    """Une page d'erreur HTML servie en 200 ne doit pas casser le relevé."""
    monkeypatch.setattr(sc, "_fetch", fake_fetch({
        "products.json": ValueError("not json"),
        "wc/store/v1": ValueError("not json"),
    }))
    assert asyncio.run(sc.detect_platform("x.com")) is None
