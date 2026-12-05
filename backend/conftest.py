"""Configuration pytest globale.

Définit une DATABASE_URL factice AVANT tout import de `app.*` : la création du
moteur SQLAlchemy au chargement n'ouvre pas de connexion, donc les tests de
logique pure tournent sans base de données réelle.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
