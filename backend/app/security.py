from __future__ import annotations

from fastapi import Header, HTTPException, Request

VALID_API_KEYS = {"dev-key"}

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
    """Legacy API key OR a valid magic-link session (P3-01 shim)."""
    if x_api_key in VALID_API_KEYS:
        return
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        authorization = request.headers.get("authorization", "")
        scheme_token = authorization[7:] if authorization.lower().startswith("bearer ") else None
        if _user_from_session_token(scheme_token or token) is not None:
            return
    raise HTTPException(status_code=401, detail="Invalid API key")


def get_current_user(request: Request):
    """Current user from session cookie/bearer, or None (never raises)."""
    authorization = request.headers.get("authorization", "")
    token = None
    if authorization.lower().startswith("bearer "):
        token = authorization[7:]
    token = token or request.cookies.get(SESSION_COOKIE)
    return _user_from_session_token(token)
