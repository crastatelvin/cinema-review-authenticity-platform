"""P4-01: SSRF guard, legacy-key production gate, default-secret refusal, CSV injection."""

import pytest

from app.core.config import settings
from app.core.startup import production_secret_problems
from app.core.url_safety import UnsafeUrlError, validate_fetch_url
from app.api.routes.runs import _csv_safe as runs_csv_safe
from app.api.routes.datasets import _csv_safe as datasets_csv_safe
from app.security import _legacy_key_accepted


class _Settings:
    def __init__(self, **kw):
        self.env = kw.get("env", "development")
        self.author_hash_salt = kw.get("author_hash_salt", "strong-random-salt")
        self.cursor_signing_key = kw.get("cursor_signing_key", "strong-random-key")


def test_ssrf_rejects_non_http_and_credentials():
    with pytest.raises(UnsafeUrlError):
        validate_fetch_url("file:///etc/passwd")
    with pytest.raises(UnsafeUrlError):
        validate_fetch_url("ftp://example.com/x")
    with pytest.raises(UnsafeUrlError):
        validate_fetch_url("https://user:pass@example.com/x")


def test_ssrf_rejects_private_and_loopback_literals():
    for url in [
        "http://127.0.0.1/admin",
        "http://localhost:8000/x",
        "http://10.0.0.5/x",
        "http://172.16.0.1/x",
        "http://192.168.1.1/x",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/x",
        "http://foo.local/x",
    ]:
        with pytest.raises(UnsafeUrlError):
            validate_fetch_url(url)


def test_ssrf_allow_private_opt_in(monkeypatch):
    assert validate_fetch_url("http://127.0.0.1/x", allow_private=True) == "http://127.0.0.1/x"


def test_legacy_key_dev_only(monkeypatch):
    old_env, old_key = settings.env, settings.legacy_api_key
    try:
        settings.env, settings.legacy_api_key = "development", ""
        assert _legacy_key_accepted("dev-key")
        assert not _legacy_key_accepted("wrong")
        settings.env = "production"
        assert not _legacy_key_accepted("dev-key")  # default key dead in prod
        settings.legacy_api_key = "prod-operator-key"
        assert _legacy_key_accepted("prod-operator-key")
        assert not _legacy_key_accepted("dev-key")
    finally:
        settings.env, settings.legacy_api_key = old_env, old_key


def test_production_refuses_default_secrets():
    assert production_secret_problems(_Settings(env="development", author_hash_salt="x")) == []
    problems = production_secret_problems(
        _Settings(env="production", author_hash_salt="cineverity-dev-salt-change-me", cursor_signing_key="ok-key")
    )
    assert problems and "author_hash_salt" in problems[0]
    assert production_secret_problems(_Settings(env="production")) == []


def test_csv_formula_injection_neutralised():
    for fn in (runs_csv_safe, datasets_csv_safe):
        assert fn("=2+5") == "'=2+5"
        assert fn("+cmd") == "'+cmd"
        assert fn("normal") == "normal"
        assert fn(42) == 42
        assert fn(None) is None
