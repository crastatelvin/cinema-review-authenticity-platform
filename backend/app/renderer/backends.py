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
        headers = {"User-Agent": self.user_agent}
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers, follow_redirects=True) as client:
            response = await client.get(url)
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


def get_backend(name: str | None = None) -> BrowserBackend:
    from app.core.config import settings

    name = (name or settings.renderer_backend or "http").lower()
    if name == "playwright":
        return PlaywrightBackend()
    if name == "http":
        return HttpBackend()
    raise ValueError(f"Unknown renderer backend {name!r}; expected 'http' or 'playwright'")
