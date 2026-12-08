"""SSRF guard for user-supplied fetch URLs (P4-01).

Every URL the platform fetches server-side on behalf of a user (generic
web scraping, robots.txt probes, renderer fetches) must pass
:func:`validate_fetch_url` first: http/https only, no embedded
credentials, and the host must resolve exclusively to public addresses.
Local development can opt out with ``FETCH_ALLOW_PRIVATE_HOSTS=true``.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeUrlError(ValueError):
    """Raised when a URL is not safe to fetch server-side."""


def _ip_is_public(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_fetch_url(url: str, *, allow_private: bool = False) -> str:
    """Validate ``url`` for server-side fetching; return it unchanged.

    Raises UnsafeUrlError on any violation. DNS is resolved here; callers
    on the event loop should prefer :func:`validate_fetch_url_async`.
    Resolution failure is also a rejection (fail closed).
    """
    parts = urlparse(url or "")
    if parts.scheme not in ("http", "https"):
        raise UnsafeUrlError(f"Only http/https URLs can be fetched, got scheme {parts.scheme!r}.")
    if parts.username or parts.password:
        raise UnsafeUrlError("URLs with embedded credentials are not allowed.")
    host = parts.hostname
    if not host:
        raise UnsafeUrlError("URL has no host.")
    host_l = host.lower()
    if host_l in ("localhost",) or host_l.endswith(".localhost") or host_l.endswith(".local"):
        raise UnsafeUrlError(f"Host {host!r} is not a public fetch target.")
    if allow_private:
        return url
    # IP literal hosts: check directly without DNS.
    try:
        ipaddress.ip_address(host)
        literal = True
    except ValueError:
        literal = False
    if literal:
        if not _ip_is_public(host):
            raise UnsafeUrlError(f"Host {host!r} is not a public IP address.")
        return url
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as exc:
        raise UnsafeUrlError(f"Host {host!r} does not resolve: {exc}") from exc
    addresses = {info[4][0] for info in infos}
    if not addresses:
        raise UnsafeUrlError(f"Host {host!r} does not resolve.")
    if any(not _ip_is_public(addr) for addr in addresses):
        raise UnsafeUrlError(f"Host {host!r} resolves to a non-public address; refusing to fetch.")
    return url


async def validate_fetch_url_async(url: str, *, allow_private: bool = False) -> str:
    import asyncio

    return await asyncio.to_thread(validate_fetch_url, url, allow_private=allow_private)


def allow_private_from_settings() -> bool:
    try:
        from app.core.config import settings

        return bool(settings.fetch_allow_private_hosts)
    except Exception:
        return False
