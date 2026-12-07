"""Auth service (P3-01): magic links, sessions, OIDC-ready config.

Magic-link flow: request_link(email) -> token delivered out-of-band
(dev: logged/file outbox + dev_token in response when ENV=development)
-> verify_link(token) -> session token (hashed at rest).
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import settings
from app.db.models import MagicLink, Session, User


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_user(db, email: str) -> User:
    email = email.strip().lower()
    user = db.query(User).filter(User.email == email).one_or_none()
    if user is None:
        user = User(email=email)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def _deliver(email: str, token: str) -> None:
    """Delivery hook: dev outbox file / log. Production wires email (P3-17)."""
    if settings.magic_link_outbox_path:
        path = Path(settings.magic_link_outbox_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"{email}\t{token}\n")


def request_magic_link(db, email: str) -> str:
    email = email.strip().lower()
    get_or_create_user(db, email)
    token = secrets.token_urlsafe(32)
    db.add(
        MagicLink(
            email=email,
            token_hash=_hash_token(token),
            expires_at=_now() + timedelta(minutes=settings.magic_link_ttl_minutes),
        )
    )
    db.commit()
    _deliver(email, token)
    return token


def verify_magic_link(db, token: str, user_agent: str | None = None) -> tuple[User, str] | None:
    row = (
        db.query(MagicLink)
        .filter(MagicLink.token_hash == _hash_token(token), MagicLink.used_at.is_(None))
        .one_or_none()
    )
    if row is None or row.expires_at < _now():
        return None
    row.used_at = _now()
    user = get_or_create_user(db, row.email)
    # Every account gets a personal org with owner membership (P3-02).
    from app.services.org_service import get_or_create_personal_org

    get_or_create_personal_org(db, user)
    session_token = secrets.token_urlsafe(32)
    db.add(
        Session(
            user_id=user.id,
            token_hash=_hash_token(session_token),
            expires_at=_now() + timedelta(days=settings.session_ttl_days),
            user_agent=(user_agent or "")[:512] or None,
        )
    )
    db.commit()
    return user, session_token


def get_user_by_session(db, session_token: str | None) -> User | None:
    if not session_token:
        return None
    row = db.query(Session).filter(Session.token_hash == _hash_token(session_token)).one_or_none()
    if row is None or row.expires_at < _now():
        return None
    row.last_seen_at = _now()
    db.commit()
    return db.get(User, row.user_id)


def revoke_session(db, session_token: str | None) -> None:
    if not session_token:
        return
    row = db.query(Session).filter(Session.token_hash == _hash_token(session_token)).one_or_none()
    if row is not None:
        db.delete(row)
        db.commit()
