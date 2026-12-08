"""P1-30: vendor browser backend is gated by enablement, allowlist, legal basis."""

import asyncio

import pytest

from app.renderer import backends
from app.renderer.backends import VendorBrowserBackend, VendorBrowserNotAuthorized, _domain_allowed


def _backend(**kw):
    records = []
    defaults = dict(
        enabled=True,
        endpoint="https://vendor.example.com/fetch",
        api_key="k",
        allowed_domains="example.com,*.partner.org",
        legal_basis="licence-2026-001",
        audit_sink=records.append,
    )
    defaults.update(kw)
    return VendorBrowserBackend(**defaults), records


def test_domain_allowlist():
    assert _domain_allowed("https://example.com/page", "example.com")
    assert _domain_allowed("https://sub.partner.org/p", "*.partner.org")
    assert not _domain_allowed("https://partner.org/p", "*.partner.org")
    assert not _domain_allowed("https://evil-example.com/", "example.com")
    assert not _domain_allowed("notaurl", "example.com")


def test_disabled_backend_denied_and_audited():
    backend, records = _backend(enabled=False)
    with pytest.raises(VendorBrowserNotAuthorized):
        backend.authorize("https://example.com/")
    assert records and records[-1]["decision"] == "denied"


def test_missing_legal_basis_denied():
    backend, _ = _backend(legal_basis="")
    with pytest.raises(VendorBrowserNotAuthorized, match="legal_basis"):
        backend.authorize("https://example.com/")


def test_unlisted_domain_denied():
    backend, _ = _backend()
    with pytest.raises(VendorBrowserNotAuthorized, match="allowlist"):
        backend.authorize("https://bookmyshow.com/movies/x")


def test_allowed_fetch_delegates_and_audits(monkeypatch):
    backend, records = _backend()

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"html": "<html>ok</html>", "final_url": "https://example.com/", "status": 200}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *e):
            return False

        async def post(self, url, json=None, headers=None):
            assert json == {"url": "https://example.com/"}
            return FakeResponse()

    monkeypatch.setattr(backends.httpx, "AsyncClient", FakeClient)
    page = asyncio.run(backend.fetch("https://example.com/"))
    assert page.html == "<html>ok</html>"
    assert page.snapshot_hash
    assert any(r["decision"] == "allowed" for r in records)


def test_challenge_response_is_blocked_not_solved(monkeypatch):
    backend, _ = _backend()

    class FakeResponse:
        status_code = 403

        def raise_for_status(self):
            pass

        def json(self):
            return {"html": "<form>captcha challenge-form</form>", "status": 403}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *e):
            return False

        async def post(self, url, json=None, headers=None):
            return FakeResponse()

    monkeypatch.setattr(backends.httpx, "AsyncClient", FakeClient)
    with pytest.raises(RuntimeError, match="blocked"):
        asyncio.run(backend.fetch("https://example.com/"))


def test_get_backend_defaults_to_http(monkeypatch):
    monkeypatch.setattr(backends, "__name__", "x")  # no-op guard
    from app.core.config import settings

    old = settings.renderer_backend
    try:
        settings.renderer_backend = "http"
        assert backends.get_backend().name == "http"
        settings.renderer_backend = "vendor"
        vendor = backends.get_backend()
        assert isinstance(vendor, VendorBrowserBackend)
    finally:
        settings.renderer_backend = old
