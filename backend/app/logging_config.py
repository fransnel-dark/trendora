"""Observabilité — logs structurés + initialisation Sentry optionnelle.

- En production, activez `LOG_JSON=true` pour des logs JSON (faciles à parser
  par Railway / un agrégateur). En dev, format texte lisible par défaut.
- Sentry n'est initialisé que si `SENTRY_DSN` est défini ET le SDK installé,
  sinon on n'impose aucune dépendance.
"""
from __future__ import annotations

import json
import logging
import sys

from app.config import settings


class JsonFormatter(logging.Formatter):
    """Formatte chaque log en une ligne JSON structurée."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        # Champs additionnels passés via logger.info(..., extra={...})
        for key in ("request_id", "method", "path", "status", "duration_ms"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    """Configure le logging racine selon les réglages (niveau, JSON ou texte)."""
    handler = logging.StreamHandler(sys.stdout)
    if settings.log_json:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s — %(message)s"))

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level.upper())

    # Aligne les loggers uvicorn sur notre handler (évite la double sortie).
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = [handler]
        lg.propagate = False


def init_sentry() -> bool:
    """Initialise Sentry si configuré et disponible. Renvoie True si actif."""
    if not settings.sentry_dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logging.getLogger("trendora").warning(
            "SENTRY_DSN défini mais 'sentry-sdk' n'est pas installé — monitoring désactivé."
        )
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        traces_sample_rate=0.1,
    )
    return True
