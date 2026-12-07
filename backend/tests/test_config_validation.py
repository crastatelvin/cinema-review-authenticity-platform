"""P0-10: misconfiguration fails fast with a clear message."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.startup import validate_startup_config


def test_empty_database_url_rejected():
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(database_url="")


def test_unsupported_database_scheme_rejected():
    with pytest.raises(ValidationError, match="not supported"):
        Settings(database_url="mysql://localhost/db")


def test_empty_redis_url_rejected():
    with pytest.raises(ValidationError, match="Redis URLs"):
        Settings(redis_url="")


def test_valid_config_accepted():
    settings = Settings(database_url="postgresql+psycopg://u:p@h:5432/db")
    assert settings.database_url.endswith("/db")


def test_startup_warnings_for_missing_optional_keys(monkeypatch):
    monkeypatch.setattr("app.core.startup._model_cached", lambda model_id: True)
    settings = Settings()
    warnings = validate_startup_config(settings)
    joined = " ".join(warnings)
    assert "TMDB_API_KEY" in joined
    assert "REDDIT_CLIENT_ID/SECRET" in joined


def test_startup_no_warnings_when_configured(monkeypatch):
    monkeypatch.setattr("app.core.startup._model_cached", lambda model_id: True)
    settings = Settings(
        tmdb_api_key="x",
        omdb_api_key="x",
        reddit_client_id="x",
        reddit_client_secret="x",
        openai_api_key="x",
    )
    assert validate_startup_config(settings) == []
