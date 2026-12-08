"""Orgs API (P3-02): CRUD + memberships with RBAC."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import Membership, Org, User
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.org_service import (
    ROLES,
    add_member,
    create_org,
    list_user_orgs,
    remove_member,
    require_role_at_least,
    set_member_role,
    user_role,
)

router = APIRouter(prefix="/api/v1/orgs", tags=["v1-orgs"])


def _require_user(user):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in with a magic link to manage organizations.", instance="/api/v1/orgs")
    return None


class CreateOrgIn(BaseModel):
    name: str


class MemberIn(BaseModel):
    email: str
    role: str = "member"


class RoleIn(BaseModel):
    role: str


@router.get("")
def my_orgs(user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    with SessionLocal() as db:
        return {"orgs": list_user_orgs(db, user.id)}


@router.post("", status_code=201)
def create(payload: CreateOrgIn, user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    with SessionLocal() as db:
        org = create_org(db, user, payload.name)
        return {"org_id": org.id, "name": org.name, "slug": org.slug, "role": "owner"}


def _load_org(db, org_id: int, user, minimum_role: str):
    org = db.get(Org, org_id)
    if org is None:
        return None, problem(404, "ORG_NOT_FOUND", f"No org with id {org_id}.", instance=f"/api/v1/orgs/{org_id}")
    role = user_role(db, user.id, org_id)
    if role is None:
        return None, problem(404, "ORG_NOT_FOUND", f"No org with id {org_id}.", instance=f"/api/v1/orgs/{org_id}")
    if not require_role_at_least(role, minimum_role):
        return None, problem(403, "INSUFFICIENT_ROLE", f"This action requires role {minimum_role} or above.", instance=f"/api/v1/orgs/{org_id}")
    return org, None


@router.get("/{org_id}")
def get_org(org_id: int, user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    with SessionLocal() as db:
        org, err = _load_org(db, org_id, user, "viewer")
        if err:
            return err
        members = (
            db.query(Membership, User)
            .join(User, User.id == Membership.user_id)
            .filter(Membership.org_id == org_id)
            .all()
        )
        return {
            "org_id": org.id,
            "name": org.name,
            "slug": org.slug,
            "members": [
                {"user_id": m.user_id, "email": u.email, "role": m.role} for m, u in members
            ],
        }


@router.post("/{org_id}/members", status_code=201)
def invite_member(org_id: int, payload: MemberIn, user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    if payload.role not in ROLES:
        return problem(422, "INVALID_ROLE", f"role must be one of {sorted(ROLES)}", instance=f"/api/v1/orgs/{org_id}/members")
    with SessionLocal() as db:
        org, err = _load_org(db, org_id, user, "admin")
        if err:
            return err
        membership = add_member(db, org, payload.email, payload.role)
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="org.member_added", target_type="membership", target_id=membership.id, metadata={"email": payload.email, "role": payload.role})
        return {"user_id": membership.user_id, "org_id": org_id, "role": membership.role}


@router.patch("/{org_id}/members/{user_id}")
def change_role(org_id: int, user_id: int, payload: RoleIn, user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    if payload.role not in ROLES:
        return problem(422, "INVALID_ROLE", f"role must be one of {sorted(ROLES)}", instance=f"/api/v1/orgs/{org_id}/members/{user_id}")
    with SessionLocal() as db:
        org, err = _load_org(db, org_id, user, "owner")
        if err:
            return err
        try:
            membership = set_member_role(db, org, user_id, payload.role)
        except ValueError as exc:
            return problem(422, "MEMBERSHIP_ERROR", str(exc), instance=f"/api/v1/orgs/{org_id}/members/{user_id}")
        if membership is None:
            return problem(404, "MEMBER_NOT_FOUND", "User is not a member of this org.", instance=f"/api/v1/orgs/{org_id}/members/{user_id}")
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="org.member_role_changed", target_type="membership", target_id=membership.id, metadata={"role": payload.role})
        return {"user_id": user_id, "org_id": org_id, "role": membership.role}


@router.delete("/{org_id}/members/{user_id}")
def remove(org_id: int, user_id: int, user=Depends(get_current_user)):
    denied = _require_user(user)
    if denied:
        return denied
    with SessionLocal() as db:
        org, err = _load_org(db, org_id, user, "owner")
        if err:
            return err
        try:
            removed = remove_member(db, org, user_id)
        except ValueError as exc:
            return problem(422, "MEMBERSHIP_ERROR", str(exc), instance=f"/api/v1/orgs/{org_id}/members/{user_id}")
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="org.member_removed", target_type="membership", target_id=user_id)
        return {"removed": removed}
