"""Public report snapshots (P3-08/P3-15).

Snapshot = aggregates only (risk, CI, band, coverage, per-platform,
waterfall top signals) + generated_at + methodology version. Never
full review text, never individual accusations (plan §14.2).
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from app.db.models import Report, Run

METHODOLOGY_VERSION = "1.0"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def build_snapshot(run: Run) -> dict:
    stats = run.stats or {}
    aggregation = stats.get("aggregation") or {}
    waterfall = stats.get("waterfall") or []
    return {
        "run_id": run.id,
        "input_value": run.input_value,
        "generated_at": _now().isoformat(),
        "methodology_version": METHODOLOGY_VERSION,
        "status": run.status,
        "risk_overall": aggregation.get("risk_overall"),
        "band": aggregation.get("band"),
        "ci_low": aggregation.get("ci_low"),
        "ci_high": aggregation.get("ci_high"),
        "coverage": stats.get("coverage"),
        "platforms": aggregation.get("platforms") or {},
        "top_signals": waterfall[:5],
        "n_reviews": aggregation.get("n_reviews"),
    }


def create_report(db, run: Run, org_id: int | None, expires_days: int = 90) -> Report:
    token = secrets.token_urlsafe(24)
    now = _now()
    row = Report(
        run_id=run.id,
        org_id=org_id,
        token=token,
        visibility="public",
        version=1,
        changelog=[{"version": 1, "at": now.isoformat(), "note": "initial"}],
        snapshot=build_snapshot(run),
        expires_at=now + timedelta(days=expires_days),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def new_report_version(db, report: Report, note: str) -> Report:
    run = db.get(Run, report.run_id)
    report.snapshot = build_snapshot(run) if run is not None else report.snapshot
    report.version += 1
    changelog = list(report.changelog or [])
    changelog.append({"version": report.version, "at": _now().isoformat(), "note": note})
    report.changelog = changelog
    db.commit()
    db.refresh(report)
    return report


def get_public_report(db, token: str) -> Report | None:
    row = db.query(Report).filter(Report.token == token).one_or_none()
    if row is None or row.revoked_at is not None:
        return None
    if row.expires_at is not None and row.expires_at < _now():
        return None
    return row
