from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Request


def _legacy_key_accepted(candidate: str | None) -> bool:
    """Legacy operator key (P4-01).

    ``dev-key`` is honoured only outside production; in production an
    explicitly configured ``LEGACY_API_KEY`` is required. Compared in
    constant time.
    """
    if not candidate:
        return False
    from app.core.config import settings

    expected = settings.legacy_api_key or ("" if settings.env == "production" else "dev-key")
    return bool(expected) and hmac.compare_digest(candidate, expected)

SESSION_COOKIE = "session"


def _user_from_session_token(token: str | None):
    if not token:
        return None
    # Dynamic lookup so tests/deployments can bind a different engine.
    import app.db.session as session_module
    from app.services.auth_service import get_user_by_session

    with session_module.SessionLocal() as db:
        return get_user_by_session(db, token)


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None),
):
    """Legacy key OR magic-link session OR scoped API key (P3-03).

    Scoped keys are quota-checked and metered here; the resolved key
    is stashed on request.state.api_key for scope enforcement.
    """
    if _legacy_key_accepted(x_api_key):
        return
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        authorization = request.headers.get("authorization", "")
        scheme_token = authorization[7:] if authorization.lower().startswith("bearer ") else None
        if _user_from_session_token(scheme_token or token) is not None:
            return
    if x_api_key:
        import app.db.session as session_module
        from app.core.problems import problem
        from app.services.api_keys import find_api_key, quota_exceeded, record_usage

        try:
            with session_module.SessionLocal() as db:
                key = find_api_key(db, x_api_key)
                if key is not None:
                    if quota_exceeded(db, key):
                        raise _QuotaExceeded()
                    record_usage(db, key, event_type="api_request")
                    # Snapshot fields: the ORM row detaches when the session closes.
                    from types import SimpleNamespace

                    request.state.api_key = SimpleNamespace(
                        id=key.id, org_id=key.org_id, scopes=list(key.scopes or []), quota_daily=key.quota_daily
                    )
                    return
        except _QuotaExceeded:
            response = problem(
                429,
                "QUOTA_EXCEEDED",
                "Daily API quota exceeded for this key.",
                instance=str(request.url.path),
                retryable=True,
            )
            response.headers["Retry-After"] = "3600"
            raise _ProblemResponse(response)
        except _ProblemResponse:
            raise
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid API key")
    raise HTTPException(status_code=401, detail="Invalid API key")


class _QuotaExceeded(Exception):
    pass


class _ProblemResponse(Exception):
    def __init__(self, response):
        self.response = response


def require_scope(scope: str):
    """Dependency factory: scoped API keys must carry ``scope`` (P3-03).

    Session users and the legacy operator key are unrestricted.
    """

    def _check(request: Request):
        key = getattr(request.state, "api_key", None)
        if key is None:
            return
        if scope not in (key.scopes or []):
            from app.core.problems import problem

            raise _ProblemResponse(
                problem(
                    403,
                    "INSUFFICIENT_SCOPE",
                    f"API key lacks required scope: {scope}",
                    instance=str(request.url.path),
                )
            )

    return _check


def get_current_user(request: Request):
    """Current user from session cookie/bearer, or None (never raises)."""
    authorization = request.headers.get("authorization", "")
    token = None
    if authorization.lower().startswith("bearer "):
        token = authorization[7:]
    token = token or request.cookies.get(SESSION_COOKIE)
    return _user_from_session_token(token)
