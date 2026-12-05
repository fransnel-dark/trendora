"""Configuration pytest commune.

On fixe un DATABASE_URL factice AVANT tout import de l'application : les modules
testés (scoring, enrich, billing, ai_service) n'ouvrent aucune connexion — seul
`app.config` exige la variable. Aucune base réelle n'est sollicitée.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://u:p@localhost/db")
