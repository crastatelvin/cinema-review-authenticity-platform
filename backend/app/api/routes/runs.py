"""POST /api/v1/runs + GET /api/v1/runs/{id} (P1-04, contract §6.5)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse

from app.core.problems import problem
from app.db.models import ApiIdempotency, Run, Title
from app.db.session import SessionLocal
from app.schemas import CreateRunRequest
from app.services.title_resolution import resolve_input
from app.tasks.celery_app import process_v2_run

router = APIRouter(prefix="/api/v1/runs", tags=["v1-runs"])

_ORG_ID = 0  # single-tenant placeholder until orgs land (P3)
_IDEMPOTENCY_TTL = timedelta(hours=24)


def _request_hash(payload: CreateRunRequest) -> str:
    canonical = json.dumps(payload.model_dump(), sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _upsert_title(db, candidate) -> Title:
    title = None
    if candidate is not None and candidate.tmdb_id is not None:
        title = db.query(Title).filter(Title.tmdb_id == candidate.tmdb_id).one_or_none()
    if title is None:
        title = Title(
            tmdb_id=candidate.tmdb_id if candidate else None,
            imdb_id=candidate.imdb_id if candidate else None,
            name=candidate.name if candidate else "",
            original_name=candidate.original_name if candidate else None,
            year=candidate.year if candidate else None,
            original_language=candidate.original_language if candidate else None,
        )
        db.add(title)
        db.flush()
    return title


@router.post("", status_code=201)
async def create_run(
    payload: CreateRunRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    request_hash = _request_hash(payload)
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        if idempotency_key:
            stored = (
                db.query(ApiIdempotency)
                .filter(
                    ApiIdempotency.org_id == _ORG_ID,
                    ApiIdempotency.key == idempotency_key,
                    ApiIdempotency.expires_at > now,
                )
                .one_or_none()
            )
            if stored is not None:
                if stored.request_hash != request_hash:
                    return problem(
                        409,
                        "IDEMPOTENCY_KEY_REUSED",
                        "Idempotency-Key was already used with a different request body.",
                        instance="/api/v1/runs",
                    )
                return JSONResponse(
                    status_code=stored.status,
                    content=stored.response,
                    headers={"Idempotent-Replay": "true"},
                )

        resolution = await resolve_input(payload.query)
        candidate = None
        if resolution.candidates:
            if payload.selected_tmdb_id is not None:
                candidate = next(
                    (c for c in resolution.candidates if c.tmdb_id == payload.selected_tmdb_id),
                    resolution.candidates[0],
                )
            else:
                candidate = resolution.candidates[0]
        if resolution.input_type == "name" and candidate is None:
            return problem(
                422,
                "TITLE_NOT_RESOLVED",
                f"Could not resolve a title for {payload.query!r}. "
                "Check the spelling or supply a review-page URL.",
                instance="/api/v1/runs",
            )

        title = _upsert_title(db, candidate) if candidate else None
        run = Run(
            title_id=title.id if title else None,
            input_type=resolution.input_type,
            input_value=payload.query,
            status="queued",
            seed=42,
        )
        db.add(run)
        db.flush()
        response_body = {"run_id": run.id, "status": "queued", "estimated_seconds": 45}
        if idempotency_key:
            db.add(
                ApiIdempotency(
                    org_id=_ORG_ID,
                    key=idempotency_key,
                    request_hash=request_hash,
                    response=response_body,
                    status=201,
                    created_at=now,
                    expires_at=now + _IDEMPOTENCY_TTL,
                )
            )
        db.commit()
        run_id = run.id

    process_v2_run.delay(run_id)
    return JSONResponse(status_code=201, content=response_body)


@router.get("/{run_id}")
def get_run(run_id: int):
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}")
        return {
            "run_id": run.id,
            "status": run.status,
            "input_type": run.input_type,
            "input_value": run.input_value,
            "title_id": run.title_id,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "stats": run.stats,
        }
