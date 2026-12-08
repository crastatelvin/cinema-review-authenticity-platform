"""Reports + corrections API (P3-08/P3-14/P3-15).

Mutation endpoints are session-authenticated. The public read/correction
endpoints are capability-based (report token) and mounted without the
API-key dependency.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import Correction, Report, Run
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.org_service import primary_org_id, require_role_at_least, user_role
from app.services.reports import create_report, get_public_report, new_report_version

router = APIRouter(prefix="/api/v1", tags=["v1-reports"])


class CreateReportIn(BaseModel):
    run_id: int
    expires_days: int = 90


class CorrectionIn(BaseModel):
    requester_type: str
    requester_contact: str
    claim: str


class DecideIn(BaseModel):
    status: str
    decision: str | None = None
    notes: str | None = None
    new_version: bool = False


def _render(row: Report, include_token: bool = False) -> dict:
    body = {
        "id": row.id,
        "run_id": row.run_id,
        "org_id": row.org_id,
        "visibility": row.visibility,
        "version": row.version,
        "changelog": row.changelog,
        "snapshot": row.snapshot,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "revoked": row.revoked_at is not None,
    }
    if include_token:
        body["token"] = row.token
        body["url"] = f"/r/{row.token}"
    return body


def _session_org(db, user, run: Run):
    if run.org_id is not None:
        return run.org_id
    return primary_org_id(db, user.id)


@router.post("/reports", status_code=201)
def create(payload: CreateReportIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to create reports.", instance="/api/v1/reports")
    with SessionLocal() as db:
        run = db.get(Run, payload.run_id)
        if run is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {payload.run_id}.", instance="/api/v1/reports")
        org_id = _session_org(db, user, run)
        if run.org_id is not None and user_role(db, user.id, run.org_id) is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {payload.run_id}.", instance="/api/v1/reports")
        row = create_report(db, run, org_id=org_id, expires_days=payload.expires_days)
        from app.services.audit import record as audit_record

        audit_record(db, org_id=org_id, actor_user_id=user.id, actor_type="session", action="report.created", target_type="report", target_id=row.id, metadata={"run_id": run.id})
        return _render(row, include_token=True)


@router.get("/reports")
def list_reports(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list reports.", instance="/api/v1/reports")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"reports": []}
        rows = (
            db.query(Report)
            .filter(Report.org_id == org_id)
            .order_by(Report.id.desc())
            .limit(100)
            .all()
        )
        return {"reports": [_render(r) for r in rows]}


@router.post("/reports/{report_id}/revoke")
def revoke(report_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to revoke reports.", instance="/api/v1/reports")
    with SessionLocal() as db:
        row = db.get(Report, report_id)
        if row is None or (row.org_id is not None and user_role(db, user.id, row.org_id) is None):
            return problem(404, "REPORT_NOT_FOUND", f"No report with id {report_id}.", instance=f"/api/v1/reports/{report_id}")
        if row.org_id is not None and not require_role_at_least(user_role(db, user.id, row.org_id), "admin"):
            return problem(403, "INSUFFICIENT_ROLE", "Revoking reports requires admin role.", instance=f"/api/v1/reports/{report_id}")
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()
        from app.services.audit import record as audit_record

        audit_record(db, org_id=row.org_id, actor_user_id=user.id, actor_type="session", action="report.revoked", target_type="report", target_id=row.id)
        return _render(row)


@router.post("/reports/{report_id}/versions", status_code=201)
def bump_version(report_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to version reports.", instance="/api/v1/reports")
    with SessionLocal() as db:
        row = db.get(Report, report_id)
        if row is None or (row.org_id is not None and user_role(db, user.id, row.org_id) is None):
            return problem(404, "REPORT_NOT_FOUND", f"No report with id {report_id}.", instance=f"/api/v1/reports/{report_id}")
        if row.org_id is not None and not require_role_at_least(user_role(db, user.id, row.org_id), "admin"):
            return problem(403, "INSUFFICIENT_ROLE", "Versioning requires admin role.", instance=f"/api/v1/reports/{report_id}")
        updated = new_report_version(db, row, note="manual refresh")
        return _render(updated)


@router.get("/public/reports/{token}")
def public_report(token: str):
    with SessionLocal() as db:
        row = get_public_report(db, token)
        if row is None:
            return problem(404, "REPORT_NOT_FOUND", "Report not found, expired, or revoked.", instance=f"/r/{token}")
        body = _render(row)
        body["report_id"] = row.id
        return body


@router.post("/reports/{report_id}/corrections", status_code=201)
def file_correction(report_id: int, payload: CorrectionIn, token: str | None = Query(default=None), user=Depends(get_current_user)):
    with SessionLocal() as db:
        row = db.get(Report, report_id)
        if row is None:
            return problem(404, "REPORT_NOT_FOUND", f"No report with id {report_id}.", instance=f"/api/v1/reports/{report_id}/corrections")
        authed = user is not None and (row.org_id is None or user_role(db, user.id, row.org_id) is not None)
        token_ok = token is not None and get_public_report(db, token) is not None and get_public_report(db, token).id == row.id
        if not (authed or token_ok):
            return problem(401, "SESSION_REQUIRED", "Sign in or supply the report token to file a correction.", instance=f"/api/v1/reports/{report_id}/corrections")
        correction = Correction(
            run_id=row.run_id,
            report_id=row.id,
            requester_type=payload.requester_type,
            requester_contact=payload.requester_contact,
            claim=payload.claim,
            status="open",
        )
        db.add(correction)
        db.commit()
        db.refresh(correction)
        return {"correction_id": correction.id, "status": correction.status, "report_id": row.id}


@router.get("/corrections")
def list_corrections(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list corrections.", instance="/api/v1/corrections")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"corrections": []}
        rows = (
            db.query(Correction)
            .join(Report, Correction.report_id == Report.id)
            .filter(Report.org_id == org_id)
            .order_by(Correction.id.desc())
            .limit(100)
            .all()
        )
        return {
            "corrections": [
                {
                    "id": r.id,
                    "report_id": r.report_id,
                    "run_id": r.run_id,
                    "requester_type": r.requester_type,
                    "requester_contact": r.requester_contact,
                    "claim": r.claim,
                    "status": r.status,
                    "decision": r.decision,
                    "decided_at": r.decided_at.isoformat() if r.decided_at else None,
                }
                for r in rows
            ]
        }


@router.patch("/corrections/{correction_id}")
def decide_correction(correction_id: int, payload: DecideIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to decide corrections.", instance="/api/v1/corrections")
    if payload.status not in {"open", "upheld", "rejected"}:
        return problem(422, "INVALID_STATUS", "status must be open, upheld, or rejected.", instance=f"/api/v1/corrections/{correction_id}")
    with SessionLocal() as db:
        correction = db.get(Correction, correction_id)
        if correction is None:
            return problem(404, "CORRECTION_NOT_FOUND", f"No correction with id {correction_id}.", instance=f"/api/v1/corrections/{correction_id}")
        report = db.get(Report, correction.report_id) if correction.report_id else None
        if report is not None and report.org_id is not None:
            role = user_role(db, user.id, report.org_id)
            if not require_role_at_least(role, "admin"):
                return problem(403, "INSUFFICIENT_ROLE", "Deciding corrections requires admin role.", instance=f"/api/v1/corrections/{correction_id}")
        correction.status = payload.status
        correction.decision = payload.decision
        correction.notes = payload.notes
        if payload.status in {"upheld", "rejected"}:
            correction.decided_at = datetime.now(timezone.utc)
        db.commit()
        from app.services.audit import record as audit_record

        audit_record(
            db,
            org_id=report.org_id if report else None,
            actor_user_id=user.id,
            actor_type="session",
            action="correction.decided",
            target_type="correction",
            target_id=correction.id,
            metadata={"status": payload.status},
        )
        new_version = None
        if payload.new_version and payload.status == "upheld" and report is not None:
            updated = new_report_version(db, report, note=f"correction {correction.id} upheld")
            new_version = updated.version
        return {
            "correction_id": correction.id,
            "status": correction.status,
            "decided_at": correction.decided_at.isoformat() if correction.decided_at else None,
            "report_version": new_version,
        }
