"""Auth API (P3-01): magic-link sessions + OIDC-ready endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.problems import problem
from app.db.session import SessionLocal
from app.security import SESSION_COOKIE, get_current_user
from app.services.auth_service import request_magic_link, revoke_session, verify_magic_link

router = APIRouter(prefix="/api/v1/auth", tags=["v1-auth"])


class MagicLinkIn(BaseModel):
    email: str


class VerifyIn(BaseModel):
    token: str


@router.post("/magic-link", status_code=202)
def magic_link(payload: MagicLinkIn):
    with SessionLocal() as db:
        token = request_magic_link(db, payload.email)
    body: dict = {"sent": True}
    if settings.env == "development":
        body["dev_token"] = token  # local UX; never in production responses
    return body


@router.post("/verify")
def verify(payload: VerifyIn, request: Request):
    with SessionLocal() as db:
        result = verify_magic_link(db, payload.token, user_agent=request.headers.get("user-agent"))
        user_id = result[0].id if result else None
        email = result[0].email if result else None
        session_token = result[1] if result else None
    if result is None:
        return problem(401, "INVALID_MAGIC_LINK", "Magic link is invalid, used, or expired.", instance="/api/v1/auth/verify")
    response = JSONResponse(content={"user_id": user_id, "email": email})
    response.set_cookie(
        SESSION_COOKIE,
        session_token,
        httponly=True,
        samesite="lax",
        secure=settings.env == "production",
        path="/",
        max_age=settings.session_ttl_days * 86400,
    )
    return response


@router.post("/logout")
def logout(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        token = authorization[7:]
    with SessionLocal() as db:
        revoke_session(db, token)
    response = JSONResponse(content={"logged_out": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/me")
def me(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "NOT_AUTHENTICATED", "No valid session.", instance="/api/v1/auth/me")
    return {"user_id": user.id, "email": user.email, "display_name": user.display_name}


@router.get("/oidc/login")
def oidc_login(request: Request):
    if not settings.oidc_issuer_url:
        return problem(501, "OIDC_NOT_CONFIGURED", "No OIDC issuer configured; use magic-link sign-in.", instance="/api/v1/auth/oidc/login")
    redirect_uri = str(request.url_for("oidc_callback"))
    params = (
        f"response_type=code&client_id={settings.oidc_client_id}"
        f"&redirect_uri={redirect_uri}&scope=openid%20email"
    )
    return RedirectResponse(url=f"{settings.oidc_issuer_url.rstrip('/')}/authorize?{params}")


@router.get("/oidc/callback", name="oidc_callback")
def oidc_callback(code: str | None = None):
    return problem(
        501,
        "OIDC_CALLBACK_NOT_IMPLEMENTED",
        "OIDC code exchange is configured per deployment; magic-link sign-in is the supported flow in this build.",
        instance="/api/v1/auth/oidc/callback",
    )
