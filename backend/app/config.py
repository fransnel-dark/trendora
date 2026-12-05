"""Configuration centralisée — charge les variables d'environnement."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # DB
    database_url: str

    # Supabase
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    supabase_service_role_key: str = ""

    # IA
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    ai_provider: str = "anthropic"
    ai_model: str = "claude-sonnet-5-5"

    # Meta
    meta_access_token: str = ""

    # Paiement (Mobile Money via agrégateurs Afrique + Stripe international)
    billing_currency: str = "XOF"           # FCFA (UEMOA). 'XAF' pour CEMAC, etc.
    paystack_secret_key: str = ""           # Paystack : Wave, cartes, mobile money
    paystack_public_key: str = ""
    flutterwave_secret_key: str = ""        # Flutterwave : mobile money francophone, cartes
    flutterwave_webhook_hash: str = ""      # secret de vérification des webhooks Flutterwave
    stripe_secret_key: str = ""             # international (optionnel)
    stripe_webhook_secret: str = ""

    # Divers
    # Origines autorisées (CORS). Plusieurs valeurs séparées par des virgules.
    frontend_origin: str = "http://localhost:3000"
    # Regex optionnelle pour les URL de preview (ex. https://.*\.vercel\.app)
    cors_origin_regex: str = ""
    app_base_url: str = "http://localhost:3000"   # base des URLs de redirection paiement
    environment: str = "development"

    # Observabilité
    log_level: str = "INFO"
    log_json: bool = False                  # logs JSON structurés (recommandé en prod)
    sentry_dsn: str = ""                     # monitoring d'erreurs (optionnel)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
