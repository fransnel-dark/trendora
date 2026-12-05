# Image de production du backend Trendora (FastAPI + worker de collecte).
# Python 3.12 : toutes les dépendances ont des wheels précompilés (aucune compilation).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dépendances d'abord : cette couche est mise en cache tant que requirements.txt ne change pas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Note : on n'installe PAS les navigateurs Playwright (~400 Mo).
# L'import de Playwright est paresseux et le fallback web n'est pas utilisé en production.

COPY . .

# Railway et Render injectent $PORT ; 8000 par défaut en local.
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
