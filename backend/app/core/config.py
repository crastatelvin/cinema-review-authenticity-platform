from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_DATABASE_SCHEMES = {"postgresql+psycopg", "postgresql", "postgres", "sqlite"}


class Settings(BaseSettings):
    app_name: str = "Cinema Review Authenticity Platform"
    env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@db:5432/cinema_review"
    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/1"
    celery_result_backend: str = "redis://redis:6379/2"
    enable_scraped_sources: bool = False
    openai_api_key: str = ""
    tmdb_api_key: str = ""
    omdb_api_key: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "cinema-review-bot/1.0"
    youtube_api_key: str = ""
    # IMDb access mode (P1-11): disabled | corpus | licensed.
    imdb_reviews_mode: str = "disabled"
    imdb_corpus_path: str = ""
    allow_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Salt for author hashing (P1-07); set a strong unique value per
    # deployment — the default is a development placeholder only.
    author_hash_salt: str = "cineverity-dev-salt-change-me"
    # HMAC key for opaque pagination cursors (P1-22).
    cursor_signing_key: str = "cineverity-dev-cursor-key-change-me"
    # Renderer tier (P1-28): http (default) | playwright | vendor.
    renderer_backend: str = "http"
    # Vendor browser backend (P1-30, decision-gated): default OFF. May only
    # be used for allowlisted domains with a recorded legal basis (licence /
    # partnership / own-property). Keys are env-only, never in the DB.
    vendor_browser_enabled: bool = False
    vendor_browser_endpoint: str = ""
    vendor_browser_api_key: str = ""
    vendor_browser_allowed_domains: str = ""  # comma-separated hosts, e.g. "example.com,*.example.org"
    vendor_browser_legal_basis: str = ""
    # Auth (P3-01): magic-link sessions; OIDC fields ready for an IdP.
    magic_link_ttl_minutes: int = 30
    session_ttl_days: int = 14
    magic_link_outbox_path: str = ""
    oidc_issuer_url: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    # Email delivery (P3-17); empty host => dev outbox file mode.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "cineverity@localhost"
    email_outbox_path: str = ""
    # Billing (P3-13): empty key => checkout endpoint returns 501.
    stripe_secret_key: str = ""
    # Data residency (P3-19, ADR 0001): deployment region pin, e.g. "in" / "ap-south-1".
    data_residency_region: str = ""
    # SSRF guard (P4-01): private/loopback fetch targets denied unless opted in.
    fetch_allow_private_hosts: bool = False
    # Legacy operator key (P4-01): empty => "dev-key" honoured only outside
    # production. In production the key must be set explicitly here.
    legacy_api_key: str = ""
    # AI gateway (P3-10): JSON list of OpenAI-compatible providers:
    # [{"name": "openai", "base_url": "https://api.openai.com/v1", "api_key": "...", "model": "gpt-4o-mini"}]
    ai_providers_json: str = ""
    # Observability (P4-03): empty DSN disables Sentry; sample rate applies
    # only when a DSN is configured.
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.1
    # Per-run cost (P4-10): USD per scored review + outlier alert threshold.
    run_cost_per_review_usd: float = 0.002
    run_cost_alert_threshold_usd: float = 10.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # P0-10: misconfiguration must fail fast with a clear message, not
    # surface later as a connection error deep inside a request/job.
    @field_validator("database_url")
    @classmethod
    def _database_url_supported(cls, value: str) -> str:
        if not value or "://" not in value:
            raise ValueError(
                "DATABASE_URL must be a non-empty SQLAlchemy URL, "
                "e.g. postgresql+psycopg://user:pass@host:5432/dbname"
            )
        scheme = value.split("://", 1)[0]
        if scheme not in SUPPORTED_DATABASE_SCHEMES:
            raise ValueError(
                f"DATABASE_URL scheme {scheme!r} is not supported; "
                f"use one of {sorted(SUPPORTED_DATABASE_SCHEMES)}"
            )
        return value

    @field_validator("redis_url", "celery_broker_url", "celery_result_backend")
    @classmethod
    def _redis_url_present(cls, value: str) -> str:
        if not value or "://" not in value:
            raise ValueError("Redis URLs must be non-empty, e.g. redis://redis:6379/0")
        return value


settings = Settings()
