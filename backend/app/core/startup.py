"""Startup configuration checks (P0-10).

Hard misconfiguration (bad/missing DATABASE_URL or Redis URLs) already
fails fast in the Settings validators. This module collects *warnings*
for optional-but-expected configuration so an operator sees, at boot,
which sources/models are unavailable instead of discovering it from a
degraded first run.
"""

from __future__ import annotations

from app.core.config import Settings

# Models loaded lazily on first use (see app/ml/fake_detector.py and
# app/db/vector_store.py). Listed here so the check stays in one place.
_EXPECTED_MODELS = (
    "martin-ha/toxic-comment-model",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)


def _model_cached(model_id: str) -> bool:
    try:
        from huggingface_hub import snapshot_download

        snapshot_download(model_id, local_files_only=True)
        return True
    except Exception:
        return False


_DEV_PLACEHOLDERS = ("change-me", "dev-key", "cineverity-dev")


def production_secret_problems(settings: Settings) -> list[str]:
    """Hard failures (P4-01): production must not boot on default secrets."""
    if settings.env != "production":
        return []
    problems: list[str] = []
    for field in ("author_hash_salt", "cursor_signing_key"):
        value = getattr(settings, field, "") or ""
        if not value or any(p in value for p in _DEV_PLACEHOLDERS):
            problems.append(f"{field} is unset or a development placeholder in production")
    return problems


def validate_startup_config(settings: Settings) -> list[str]:
    warnings: list[str] = []
    if not settings.tmdb_api_key:
        warnings.append("TMDB_API_KEY is empty: TMDB source disabled")
    if not settings.omdb_api_key:
        warnings.append("OMDB_API_KEY is empty: OMDb provider ratings disabled")
    if not settings.reddit_client_id or not settings.reddit_client_secret:
        warnings.append("REDDIT_CLIENT_ID/SECRET empty: Reddit source disabled")
    if not settings.openai_api_key:
        warnings.append("OPENAI_API_KEY is empty: chat agent will use template fallback")
    for model_id in _EXPECTED_MODELS:
        if not _model_cached(model_id):
            warnings.append(f"ML model {model_id!r} not in local cache; will download on first use")
    return warnings
