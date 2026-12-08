"""BrowserBackend interface + http/playwright implementations (P1-28)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass
class FetchedPage:
    html: str
    final_url: str
    status: int
    snapshot_hash: str  # sha256 of the HTML actually parsed (provenance)


def snapshot_hash(html: str) -> str:
    return hashlib.sha256(html.encode("utf-8", errors="ignore")).hexdigest()


class BrowserBackend(Protocol):
    name: str

    async def fetch(self, url: str) -> FetchedPage:
        ...


class HttpBackend:
    """Default backend: plain httpx fetch (cheap, most volume)."""

    name = "http"

    def __init__(self, timeout: float = 25.0, user_agent: str = "Mozilla/5.0") -> None:
        self.timeout = timeout
        self.user_agent = user_agent

    async def fetch(self, url: str) -> FetchedPage:
        from app.core.url_safety import UnsafeUrlError, allow_private_from_settings, validate_fetch_url_async

        allow_private = allow_private_from_settings()
        await validate_fetch_url_async(url, allow_private=allow_private)
        headers = {"User-Agent": self.user_agent}
        current = url
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers, follow_redirects=False) as client:
            response = None
            for _ in range(6):
                response = await client.get(current)
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        break
                    from urllib.parse import urljoin

                    nxt = urljoin(current, location)
                    # Re-validate every redirect hop (P4-01 SSRF).
                    try:
                        await validate_fetch_url_async(nxt, allow_private=allow_private)
                    except UnsafeUrlError as exc:
                        raise RuntimeError(f"Refusing redirect to unsafe URL: {exc}") from exc
                    current = nxt
                    continue
                break
            response.raise_for_status()
            return FetchedPage(
                html=response.text,
                final_url=str(response.url),
                status=response.status_code,
                snapshot_hash=snapshot_hash(response.text),
            )


class PlaywrightBackend:
    """JS-executing backend for permitted pages that need rendering.

    Renders with a real (unmodified) Chromium build — no fingerprint
    spoofing, no challenge solving. Raises a clear error when the
    optional playwright dependency is not installed.
    """

    name = "playwright"

    async def fetch(self, url: str) -> FetchedPage:
        from app.core.url_safety import allow_private_from_settings, validate_fetch_url_async

        await validate_fetch_url_async(url, allow_private=allow_private_from_settings())
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Playwright renderer requested but the optional 'playwright' "
                "package is not installed in this environment"
            ) from exc
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                response = await page.goto(url, wait_until="networkidle", timeout=30000)
                html = await page.content()
                return FetchedPage(
                    html=html,
                    final_url=page.url,
                    status=response.status if response else 200,
                    snapshot_hash=snapshot_hash(html),
                )
            finally:
                await browser.close()


class VendorBrowserNotAuthorized(PermissionError):
    """Vendor backend used without enablement, allowlist entry, or legal basis."""


def _domain_allowed(url: str, allowed: str) -> bool:
    from urllib.parse import urlparse

    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    for entry in (a.strip().lower() for a in allowed.split(",") if a.strip()):
        if entry.startswith("*."):
            suffix = entry[1:]  # ".example.org"
            if host.endswith(suffix) and host != suffix[1:]:
                return True
        elif host == entry:
            return True
    return False


class VendorBrowserBackend:
    """Decision-gated vendor browser (P1-30).

    Registered only behind a per-domain allowlist with a recorded
    ``legal_basis``; default off. Delegates rendering to a configured
    vendor endpoint (``POST {endpoint} {"url": ...}`` ->
    ``{"html", "final_url", "status"}``). Every fetch attempt is written
    to the fetch audit log (DB ``audit_log`` when a session is supplied,
    always a structured log line). A vendor response indicating a bot
    challenge is surfaced as blocked — this backend never solves one.
    """

    name = "vendor"

    def __init__(self, *, enabled: bool, endpoint: str = "", api_key: str = "",
                 allowed_domains: str = "", legal_basis: str = "",
                 audit_sink=None, timeout: float = 30.0) -> None:
        self.enabled = enabled
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.allowed_domains = allowed_domains
        self.legal_basis = legal_basis
        self.audit_sink = audit_sink  # optional callable(record: dict) for tests/DB
        self.timeout = timeout

    def _audit(self, url: str, decision: str, detail: str = "") -> None:
        import logging

        record = {
            "event": "vendor_browser_fetch",
            "url": url,
            "decision": decision,  # allowed | denied
            "detail": detail,
            "legal_basis": self.legal_basis or None,
            "backend": self.name,
        }
        logging.getLogger("cineverity.vendor_browser").info(record)
        if self.audit_sink is not None:
            self.audit_sink(record)
        else:
            try:
                from app.db.session import SessionLocal
                from app.services.audit import record as audit_record

                with SessionLocal() as db:
                    audit_record(
                        db, org_id=None, actor_user_id=None, actor_type="system",
                        action="vendor_browser.fetch", target_type="url", target_id=url,
                        metadata=record,
                    )
            except Exception:
                pass  # audit is best-effort; the structured log above remains

    def authorize(self, url: str) -> None:
        if not self.enabled:
            self._audit(url, "denied", "vendor browser backend is disabled")
            raise VendorBrowserNotAuthorized("Vendor browser backend is disabled (P1-30 gate).")
        if not self.legal_basis.strip():
            self._audit(url, "denied", "no legal_basis recorded")
            raise VendorBrowserNotAuthorized(
                "Vendor browser backend requires a recorded legal_basis (licence, "
                "partnership, or own-property) before use."
            )
        if not _domain_allowed(url, self.allowed_domains):
            self._audit(url, "denied", "domain not in allowlist")
            raise VendorBrowserNotAuthorized(
                f"Domain for {url!r} is not on the vendor-browser allowlist."
            )

    async def fetch(self, url: str) -> FetchedPage:
        self.authorize(url)
        if not self.endpoint:
            self._audit(url, "denied", "no vendor endpoint configured")
            raise VendorBrowserNotAuthorized("Vendor browser endpoint is not configured.")
        self._audit(url, "allowed", "fetch delegated to vendor endpoint")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(self.endpoint, json={"url": url}, headers=headers)
            response.raise_for_status()
            payload = response.json()
        html = payload.get("html", "")
        status = int(payload.get("status", 200))
        lowered = html[:4096].lower()
        if status in (401, 403, 429) or "captcha" in lowered or "challenge-form" in lowered:
            raise RuntimeError(f"Vendor fetch blocked for {url!r} (status {status}); surfaced as blocked coverage, not solved.")
        return FetchedPage(
            html=html,
            final_url=payload.get("final_url", url),
            status=status,
            snapshot_hash=snapshot_hash(html),
        )


def get_backend(name: str | None = None) -> BrowserBackend:
    from app.core.config import settings

    name = (name or settings.renderer_backend or "http").lower()
    if name == "playwright":
        return PlaywrightBackend()
    if name == "http":
        return HttpBackend()
    if name == "vendor":
        return VendorBrowserBackend(
            enabled=settings.vendor_browser_enabled,
            endpoint=settings.vendor_browser_endpoint,
            api_key=settings.vendor_browser_api_key,
            allowed_domains=settings.vendor_browser_allowed_domains,
            legal_basis=settings.vendor_browser_legal_basis,
        )
    raise ValueError(f"Unknown renderer backend {name!r}; expected 'http', 'playwright' or 'vendor'")
