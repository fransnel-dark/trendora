"""Diagnostic des pannes du worker.

Un worker planifié tourne sans personne devant. Deux exigences : sortir en
code non nul quand il n'a pas pu travailler, et dire quoi corriger plutôt
que de recracher une trace.
"""
import pytest

from worker.run import WorkerError, _diagnose_db_error


def test_mauvais_utilisateur_pooler_est_reconnu():
    """Le message réel renvoyé par asyncpg via le pooler Supabase."""
    msg = _diagnose_db_error(
        Exception('password authentication failed for user "postgres"')
    )
    # Le diagnostic doit nommer la règle, pas seulement constater l'échec.
    assert "postgres.<reference-du-projet>" in msg
    assert "DATABASE_URL" in msg


def test_variante_tenant_or_user_not_found():
    """Autre forme que prend la même faute côté pooler."""
    msg = _diagnose_db_error(Exception("Tenant or user not found"))
    assert "postgres.<reference-du-projet>" in msg


def test_hote_introuvable():
    msg = _diagnose_db_error(Exception("could not translate host name 'xyz'"))
    assert "postgresql+asyncpg://" in msg


def test_projet_en_pause():
    for texte in ("connection timeout expired", "Connection refused",
                  "Connect call failed ('1.2.3.4', 5432)"):
        msg = _diagnose_db_error(Exception(texte))
        assert "pause" in msg, texte


def test_erreur_inconnue_reste_lisible():
    """Pas de diagnostic inventé pour une cause non reconnue."""
    msg = _diagnose_db_error(ValueError("quelque chose d'inattendu"))
    assert "ValueError" in msg and "quelque chose d'inattendu" in msg


def test_workererror_est_une_exception():
    """_run_loop l'attrape pour qu'un cycle fautif ne tue pas la boucle."""
    assert issubclass(WorkerError, Exception)
