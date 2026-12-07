"""Org/membership service (P3-02): personal orgs, RBAC hierarchy."""

from __future__ import annotations

import re

from app.db.models import Membership, Org, User

ROLE_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}
ROLES = set(ROLE_RANK)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "org"


def get_or_create_personal_org(db, user: User) -> Org:
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user.id, Membership.role == "owner")
        .order_by(Membership.created_at)
        .first()
    )
    if membership is not None:
        org = db.get(Org, membership.org_id)
        if org is not None:
            return org
    prefix = _slugify(user.email.split("@")[0])
    slug = f"{prefix}-{user.id}"
    org = Org(name=user.email.split("@")[0].title() or "Personal", slug=slug)
    db.add(org)
    db.flush()
    db.add(Membership(user_id=user.id, org_id=org.id, role="owner"))
    db.commit()
    db.refresh(org)
    return org


def list_user_orgs(db, user_id: int) -> list[dict]:
    rows = (
        db.query(Org, Membership.role)
        .join(Membership, Membership.org_id == Org.id)
        .filter(Membership.user_id == user_id)
        .order_by(Org.created_at)
        .all()
    )
    return [
        {"org_id": org.id, "name": org.name, "slug": org.slug, "role": role} for org, role in rows
    ]


def create_org(db, user: User, name: str) -> Org:
    slug = _slugify(name)
    existing = db.query(Org).filter(Org.slug == slug).one_or_none()
    if existing is not None:
        slug = f"{slug}-{user.id}"
    org = Org(name=name, slug=slug)
    db.add(org)
    db.flush()
    db.add(Membership(user_id=user.id, org_id=org.id, role="owner"))
    db.commit()
    db.refresh(org)
    return org


def user_role(db, user_id: int, org_id: int) -> str | None:
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user_id, Membership.org_id == org_id)
        .one_or_none()
    )
    return membership.role if membership else None


def require_role_at_least(role: str | None, minimum: str) -> bool:
    return role is not None and ROLE_RANK.get(role, -1) >= ROLE_RANK[minimum]


def primary_org_id(db, user_id: int) -> int | None:
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user_id)
        .order_by(Membership.created_at)
        .first()
    )
    return membership.org_id if membership else None


def add_member(db, org: Org, email: str, role: str) -> Membership:
    from app.services.auth_service import get_or_create_user

    user = get_or_create_user(db, email)
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user.id, Membership.org_id == org.id)
        .one_or_none()
    )
    if membership is None:
        membership = Membership(user_id=user.id, org_id=org.id, role=role)
        db.add(membership)
    else:
        membership.role = role
    db.commit()
    db.refresh(membership)
    return membership


def set_member_role(db, org: Org, user_id: int, role: str) -> Membership | None:
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user_id, Membership.org_id == org.id)
        .one_or_none()
    )
    if membership is None:
        return None
    if membership.role == "owner" and role != "owner" and _owner_count(db, org.id) <= 1:
        raise ValueError("cannot demote the last owner")
    membership.role = role
    db.commit()
    db.refresh(membership)
    return membership


def remove_member(db, org: Org, user_id: int) -> bool:
    membership = (
        db.query(Membership)
        .filter(Membership.user_id == user_id, Membership.org_id == org.id)
        .one_or_none()
    )
    if membership is None:
        return False
    if membership.role == "owner" and _owner_count(db, org.id) <= 1:
        raise ValueError("cannot remove the last owner")
    db.delete(membership)
    db.commit()
    return True


def _owner_count(db, org_id: int) -> int:
    return (
        db.query(Membership)
        .filter(Membership.org_id == org_id, Membership.role == "owner")
        .count()
    )
