"""POST /api/v1/runs + GET /api/v1/runs/{id} (P1-04, contract §6.5)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import String, and_, cast, case, exists, func, or_, select

from app.core.config import settings
from app.core.problems import problem
from app.db.models import ApiIdempotency, Review, ReviewFlag, ReviewSignal, Run, RunEvent, RunStage, Title
from app.db.session import SessionLocal
from app.engine.aggregation import band_for
from app.engine.explanations import explain_review
from app.engine.scoring import PRIOR_WEIGHTS, score_review
from app.schemas import CreateRunRequest
from app.security import require_scope
from app.services.run_execution import TERMINAL_RUN_STATUSES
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
            extra_metadata={
                k: v
                for k, v in {
                    "genres": candidate.genre_ids if candidate else None,
                    "wiki_url": candidate.wiki_url if candidate else None,
                }.items()
                if v
            }
            or None,
        )
        db.add(title)
        db.flush()
    return title


@router.post("", status_code=201, dependencies=[Depends(require_scope("runs:create"))])
async def create_run(
    payload: CreateRunRequest,
    request: Request,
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
        # Stamp the creator's primary org when signed in (P3-02).
        org_id = None
        current_user = None
        try:
            from app.security import get_current_user
            from app.services.org_service import primary_org_id

            current_user = get_current_user(request)
            if current_user is not None:
                org_id = primary_org_id(db, current_user.id)
        except Exception:
            org_id = None
            current_user = None
        if org_id is not None:
            from app.services.billing import plan_limit_exceeded

            if plan_limit_exceeded(db, org_id):
                return problem(
                    429,
                    "PLAN_LIMIT_EXCEEDED",
                    "Daily run limit for this organization's plan reached. Upgrade the plan to continue.",
                    instance="/api/v1/runs",
                    retryable=True,
                )
        run = Run(
            title_id=title.id if title else None,
            org_id=org_id,
            input_type=resolution.input_type,
            input_value=payload.query,
            status="queued",
            seed=42,
        )
        db.add(run)
        db.flush()
        # BYOK: park browser-supplied provider keys in Redis (10-min TTL,
        # read+deleted by the executor) — never persisted to the DB.
        try:
            from app.services.byok import keys_from_headers, store_run_keys

            store_run_keys(run.id, keys_from_headers(request.headers))
        except Exception:
            pass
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
        if current_user is not None:
            # Product analytics (P3-20): activation funnel events.
            from app.db.models import ProductEvent

            first = (
                db.query(ProductEvent)
                .filter(ProductEvent.user_id == current_user.id, ProductEvent.event_type == "run_created")
                .count()
                == 0
            )
            db.add(ProductEvent(org_id=org_id, user_id=current_user.id, event_type="run_created", metadata_={"run_id": run_id}))
            if first:
                db.add(ProductEvent(org_id=org_id, user_id=current_user.id, event_type="first_run_created", metadata_={"run_id": run_id}))
            db.commit()

    process_v2_run.apply_async((run_id,), queue="interactive")
    return JSONResponse(status_code=201, content=response_body)


@router.post("/{run_id}/cancel", status_code=202)
def cancel_run(run_id: int):
    """Request cancellation (P1-38): executor checks at stage boundaries."""
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}/cancel")
        if run.status in TERMINAL_RUN_STATUSES:
            return problem(409, "RUN_ALREADY_FINISHED", f"Run {run_id} is already {run.status}.", instance=f"/api/v1/runs/{run_id}/cancel")
        stats = dict(run.stats or {})
        stats["cancel_requested"] = True
        run.stats = stats
        if run.status == "queued":
            run.status = "cancelled"
            run.finished_at = datetime.now(timezone.utc)
        db.commit()
        return JSONResponse(status_code=202, content={"run_id": run.id, "status": run.status})


@router.post("/{run_id}/replay")
def replay(run_id: int):
    """Rescore a run from stored reviews/signals (P2-19)."""
    from app.services.replay import replay_run

    with SessionLocal() as db:
        result = replay_run(db, run_id)
    if result is None:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}/replay")
    return result


@router.get("/{run_id}/events")
async def run_events(run_id: int, request: Request):
    """SSE stream of run events, resumable via Last-Event-ID (P1-05).

    Events are read from the run_events table (source of truth), so
    replay works after the fact and across restarts — not only live.
    """
    with SessionLocal() as db:
        if db.get(Run, run_id) is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}")

    last = 0
    header = request.headers.get("Last-Event-ID")
    if header:
        try:
            last = int(header)
        except ValueError:
            last = 0

    async def generate():
        nonlocal last
        while True:
            with SessionLocal() as db:
                events = (
                    db.query(RunEvent)
                    .filter(RunEvent.run_id == run_id, RunEvent.seq > last)
                    .order_by(RunEvent.seq)
                    .limit(500)
                    .all()
                )
                run = db.get(Run, run_id)
                terminal = run is None or run.status in TERMINAL_RUN_STATUSES
                pending = [(e.seq, e.type, e.payload) for e in events]
            for seq, event_type, payload in pending:
                yield f"id: {seq}\nevent: {event_type}\ndata: {json.dumps(payload or {})}\n\n"
                last = seq
            if terminal and not pending:
                break
            if await request.is_disconnected():
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("")
def list_runs(
    request: Request,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Recent runs for the dashboard (P3-04). Session users see their org's runs."""
    from app.security import get_current_user
    from app.services.org_service import primary_org_id

    with SessionLocal() as db:
        query = db.query(Run)
        try:
            user = get_current_user(request)
        except Exception:
            user = None
        if user is not None:
            org_id = primary_org_id(db, user.id)
            if org_id is not None:
                query = query.filter(Run.org_id == org_id)
        total = query.count()
        rows = query.order_by(Run.id.desc()).offset(offset).limit(limit).all()
        runs = []
        for run in rows:
            stats = run.stats or {}
            aggregation = stats.get("aggregation") or {}
            runs.append(
                {
                    "run_id": run.id,
                    "status": run.status,
                    "input_type": run.input_type,
                    "input_value": run.input_value,
                    "org_id": run.org_id,
                    "risk_overall": aggregation.get("risk_overall"),
                    "band": aggregation.get("band"),
                    "coverage_status": (stats.get("coverage") or {}).get("status"),
                    "created_at": run.created_at.isoformat() if run.created_at else None,
                }
            )
        return {"runs": runs, "total": total, "limit": limit, "offset": offset}


class ComparisonIn(BaseModel):
    run_ids: list[int]


comparisons_router = APIRouter(prefix="/api/v1/comparisons", tags=["v1-comparisons"])


@comparisons_router.post("")
def compare_runs(payload: ComparisonIn, request: Request):
    """Multi-run comparison summary (P3-05)."""
    if not payload.run_ids or len(payload.run_ids) > 5:
        return problem(422, "INVALID_RUN_IDS", "Provide 1-5 run ids.", instance="/api/v1/comparisons")
    with SessionLocal() as db:
        summaries = []
        for run_id in payload.run_ids:
            run = db.get(Run, run_id)
            if run is None or not _run_visible(db, run, request):
                return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance="/api/v1/comparisons")
            stats = run.stats or {}
            aggregation = stats.get("aggregation") or {}
            summaries.append(
                {
                    "run_id": run.id,
                    "status": run.status,
                    "input_value": run.input_value,
                    "risk_overall": aggregation.get("risk_overall"),
                    "band": aggregation.get("band"),
                    "ci_low": aggregation.get("ci_low"),
                    "ci_high": aggregation.get("ci_high"),
                    "coverage_status": (stats.get("coverage") or {}).get("status"),
                    "platforms": {
                        platform: data.get("risk")
                        for platform, data in (aggregation.get("platforms") or {}).items()
                    },
                }
            )
        base = summaries[0]["risk_overall"]
        for summary in summaries:
            summary["delta_vs_first"] = (
                round(summary["risk_overall"] - base, 2)
                if summary["risk_overall"] is not None and base is not None
                else None
            )
        return {"comparisons": summaries}


def _run_visible(db, run, request: Request) -> bool:
    """Org visibility (P3-02): org-scoped runs are member-only; legacy
    runs (org_id NULL) and legacy-key callers keep access."""
    if run.org_id is None:
        return True
    from app.security import get_current_user
    from app.services.org_service import user_role

    try:
        user = get_current_user(request)
    except Exception:
        return True  # legacy-key path has no session; keep prior behavior
    if user is None:
        # No session: legacy API key already authorized at the router
        # dependency layer; treat as operator access in this build.
        return True
    return user_role(db, user.id, run.org_id) is not None


def _etag(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return '"' + hashlib.sha256(canonical.encode()).hexdigest()[:32] + '"'


def _conditional_json(request: Request, payload: dict):
    """ETag / If-None-Match handling (P1-39, plan §6.5 caching)."""
    etag = _etag(payload)
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    return JSONResponse(content=payload, headers={"ETag": etag})


@router.get("/{run_id}")
def get_run(run_id: int, request: Request):
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None or not _run_visible(db, run, request):
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}")
        stage_rows = (
            db.query(RunStage)
            .filter(RunStage.run_id == run_id)
            .order_by(RunStage.id)
            .all()
        )
        payload = {
            "run_id": run.id,
            "status": run.status,
            "input_type": run.input_type,
            "input_value": run.input_value,
            "title_id": run.title_id,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "stats": run.stats,
            "coverage": (run.stats or {}).get("coverage"),
            "stages": [
                {
                    "stage": s.stage,
                    "source_key": s.source_key,
                    "status": s.status,
                    "started_at": s.started_at.isoformat() if s.started_at else None,
                    "finished_at": s.finished_at.isoformat() if s.finished_at else None,
                    "counts": s.counts,
                    "error": s.error,
                }
                for s in stage_rows
            ],
        }
        return _conditional_json(request, payload)


# --- Review explorer (P1-22, contract §6.1/§6.4/§6.5) --------------------

_FLAG_LABELS = {
    "template_phrase": "PR template reuse",
    "rating_text_mismatch": "Rating contradicts review text",
    "exact_duplicate": "Exact duplicate text",
    "pre_release_review": "Posted before release",
    "deceptive_probability_high": "High deceptive-review probability",
}


def _encode_cursor(risk: float | None, review_id: int) -> str:
    payload = json.dumps({"risk": risk, "id": review_id}, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(
        settings.cursor_signing_key.encode(), encoded.encode(), hashlib.sha256
    ).hexdigest()[:16]
    return f"{encoded}.{signature}"


def _decode_cursor(cursor: str) -> tuple[float | None, int] | None:
    try:
        encoded, signature = cursor.split(".", 1)
        expected = hmac.new(
            settings.cursor_signing_key.encode(), encoded.encode(), hashlib.sha256
        ).hexdigest()[:16]
        if not hmac.compare_digest(signature, expected):
            return None
        padded = encoded + "=" * (-len(encoded) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode()))
        return data["risk"], int(data["id"])
    except Exception:
        return None


def _review_risks(db, review_ids: list[int]) -> dict[int, float | None]:
    if not review_ids:
        return {}
    rows = (
        db.query(ReviewSignal.review_id, ReviewSignal.signal, ReviewSignal.value)
        .filter(ReviewSignal.review_id.in_(review_ids))
        .all()
    )
    by_review: dict[int, dict[str, float]] = {}
    for review_id, signal, value in rows:
        by_review.setdefault(review_id, {})[signal] = value
    risks: dict[int, float | None] = {}
    for review_id in review_ids:
        scored = score_review(by_review.get(review_id, {}))
        risks[review_id] = scored.risk_raw * 100 if scored.risk_raw is not None else None
    return risks


@router.get("/{run_id}/reviews")
def list_run_reviews(
    run_id: int,
    request: Request,
    platform: list[str] | None = Query(default=None),
    lang: str | None = Query(default=None),
    q: str | None = Query(default=None),
    signal: str | None = Query(default=None),
    min_risk: float | None = Query(default=None, ge=0, le=100),
    max_risk: float | None = Query(default=None, ge=0, le=100),
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = Query(default=None),
):
    """Cursor-paginated review explorer (P1-22).

    Risk is computed in SQL (weighted sum over review-level signals,
    renormalized by available weight — same semantics as
    engine.scoring.score_review), so sorting/cursoring happen in the
    database instead of loading the whole run into Python.
    """
    with SessionLocal() as db:
        if db.get(Run, run_id) is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}")

        weighted_sum = func.coalesce(
            func.sum(
                case(
                    *[
                        (ReviewSignal.signal == code, weight * ReviewSignal.value)
                        for code, weight in PRIOR_WEIGHTS.items()
                    ],
                    else_=0,
                )
            ),
            0,
        ).label("weighted_sum")
        available_weight = func.coalesce(
            func.sum(
                case(
                    *[(ReviewSignal.signal == code, weight) for code, weight in PRIOR_WEIGHTS.items()],
                    else_=0,
                )
            ),
            0,
        ).label("available_weight")

        inner = (
            select(
                Review.id.label("review_id"),
                Review.platform.label("platform"),
                Review.language.label("language"),
                Review.script.label("script"),
                Review.rating.label("rating"),
                Review.verified.label("verified"),
                Review.posted_at.label("posted_at"),
                Review.release_relative_hours.label("release_relative_hours"),
                weighted_sum,
                available_weight,
            )
            .outerjoin(
                ReviewSignal,
                and_(ReviewSignal.review_id == Review.id, ReviewSignal.available.is_(True)),
            )
            .where(Review.run_id == run_id)
            .group_by(Review.id)
        )
        if platform:
            inner = inner.where(cast(Review.platform, String).in_([p.lower() for p in platform]))
        if lang:
            inner = inner.where(Review.language == lang)
        if q:
            inner = inner.where(Review.text.ilike(f"%{q}%"))
        if signal:
            from sqlalchemy.orm import aliased

            signal_filter = aliased(ReviewSignal)
            inner = inner.where(
                exists().where(
                    (signal_filter.review_id == Review.id) & (signal_filter.signal == signal)
                )
            )
        subq = inner.subquery()
        risk_expr = (subq.c.weighted_sum / func.nullif(subq.c.available_weight, 0) * 100).label("risk")

        conditioned = select(subq, risk_expr)
        if min_risk is not None:
            conditioned = conditioned.where(subq.c.available_weight > 0, risk_expr >= min_risk)
        if max_risk is not None:
            conditioned = conditioned.where(subq.c.available_weight > 0, risk_expr <= max_risk)

        # Fast path: without risk bounds the total is a plain review
        # count (no signal aggregation needed); §6.5 allows estimates.
        if min_risk is None and max_risk is None:
            count_query = db.query(func.count(Review.id)).filter(Review.run_id == run_id)
            if platform:
                count_query = count_query.filter(cast(Review.platform, String).in_([p.lower() for p in platform]))
            if lang:
                count_query = count_query.filter(Review.language == lang)
            if q:
                count_query = count_query.filter(Review.text.ilike(f"%{q}%"))
            if signal:
                from sqlalchemy.orm import aliased

                sf = aliased(ReviewSignal)
                count_query = count_query.join(sf, sf.review_id == Review.id).filter(sf.signal == signal)
            total_estimate = count_query.scalar()
        else:
            total_estimate = db.execute(
                select(func.count()).select_from(conditioned.subquery())
            ).scalar_one()

        cursor_risk: float | None = None
        cursor_id: int | None = None
        if cursor:
            decoded = _decode_cursor(cursor)
            if decoded is None:
                return problem(400, "INVALID_CURSOR", "Cursor is malformed or its signature does not verify.", instance=f"/api/v1/runs/{run_id}/reviews")
            cursor_risk, cursor_id = decoded
            if cursor_risk is None:
                conditioned = conditioned.where(
                    subq.c.available_weight == 0, subq.c.review_id > cursor_id
                )
            else:
                conditioned = conditioned.where(
                    or_(
                        and_(subq.c.available_weight > 0, risk_expr < cursor_risk),
                        and_(
                            subq.c.available_weight > 0,
                            risk_expr == cursor_risk,
                            subq.c.review_id > cursor_id,
                        ),
                        subq.c.available_weight == 0,
                    )
                )

        unscored_last = case((subq.c.available_weight == 0, 1), else_=0).asc()
        page_query = (
            conditioned.order_by(unscored_last, risk_expr.desc(), subq.c.review_id.asc())
            .limit(limit + 1)
        )
        rows = db.execute(page_query).all()
        has_more = len(rows) > limit
        page = rows[:limit]

        page_ids = [row.review_id for row in page]
        flags_by_review: dict[int, list[dict]] = {}
        signal_values_by_review: dict[int, dict[str, float]] = {}
        signal_evidence_by_review: dict[int, dict[str, dict]] = {}
        if page_ids:
            for flag in db.query(ReviewFlag).filter(ReviewFlag.review_id.in_(page_ids)).all():
                flags_by_review.setdefault(flag.review_id, []).append(
                    {"code": flag.code, "severity": flag.severity, "weight": flag.weight, "evidence": flag.evidence}
                )
            for sig in db.query(ReviewSignal).filter(ReviewSignal.review_id.in_(page_ids)).all():
                signal_values_by_review.setdefault(sig.review_id, {})[sig.signal] = sig.value
                signal_evidence_by_review.setdefault(sig.review_id, {})[sig.signal] = sig.evidence or {}

        rendered = []
        for row in page:
            raw_risk = row.risk if row.available_weight > 0 else None
            risk = round(float(raw_risk), 2) if raw_risk is not None else None
            rendered.append(
                {
                    "review_id": row.review_id,
                    "platform": row.platform.value if hasattr(row.platform, "value") else str(row.platform),
                    "language": row.language,
                    "script": row.script,
                    "rating": row.rating,
                    "verified": row.verified,
                    "posted_at": row.posted_at.isoformat() if row.posted_at else None,
                    "release_relative_hours": row.release_relative_hours,
                    "risk": risk,
                    "band": band_for(raw_risk) if raw_risk is not None else None,
                    "reasons": explain_review(
                        signal_values_by_review.get(row.review_id, {}),
                        signal_evidence_by_review.get(row.review_id, {}),
                        flags_by_review.get(row.review_id, []),
                    )["reasons"],
                }
            )
        next_cursor = None
        if has_more and page:
            last = page[-1]
            last_risk = float(last.risk) if last.available_weight > 0 else None
            next_cursor = _encode_cursor(last_risk, last.review_id)
        return _conditional_json(
            request,
            {
                "items": rendered,
                "next_cursor": next_cursor,
                "has_more": has_more,
                "total_estimate": total_estimate,
            },
        )


EXPORT_COLUMNS = [
    "review_id", "platform", "language", "script", "rating", "verified",
    "posted_at", "risk", "band", "S1", "S2", "S3", "S4", "S5", "flags",
]


def _csv_safe(value):
    """Neutralise spreadsheet formula injection (P4-01)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _export_rows(db, run_id: int) -> list[dict]:
    """Shared row builder for CSV/Parquet/PDF exports (P3-07)."""
    reviews = db.query(Review).filter(Review.run_id == run_id).order_by(Review.id).all()
    ids = [r.id for r in reviews]
    risks = _review_risks(db, ids)
    signals_by_review: dict[int, dict[str, float]] = {}
    if ids:
        for review_id, signal, value in (
            db.query(ReviewSignal.review_id, ReviewSignal.signal, ReviewSignal.value)
            .filter(ReviewSignal.review_id.in_(ids))
            .all()
        ):
            signals_by_review.setdefault(review_id, {})[signal] = value
    flags_by_review: dict[int, list[str]] = {}
    if ids:
        for review_id, code in (
            db.query(ReviewFlag.review_id, ReviewFlag.code).filter(ReviewFlag.review_id.in_(ids)).all()
        ):
            flags_by_review.setdefault(review_id, []).append(code)
    rows = []
    for review in reviews:
        risk = risks.get(review.id)
        signals = signals_by_review.get(review.id, {})
        rows.append(
            {
                "review_id": review.id,
                "platform": review.platform.value if hasattr(review.platform, "value") else str(review.platform),
                "language": review.language,
                "script": review.script or "",
                "rating": review.rating,
                "verified": review.verified,
                "posted_at": review.posted_at.isoformat() if review.posted_at else "",
                "risk": round(risk, 2) if risk is not None else None,
                "band": band_for(risk) if risk is not None else "",
                "S1": signals.get("S1"), "S2": signals.get("S2"), "S3": signals.get("S3"),
                "S4": signals.get("S4"), "S5": signals.get("S5"),
                "flags": ";".join(flags_by_review.get(review.id, [])),
            }
        )
    return rows


def _export_pdf(db, run: Run, rows: list[dict]) -> bytes:
    import io as _io

    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors

    buffer = _io.BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=f"Cineverity run {run.id}")
    stats = run.stats or {}
    aggregation = stats.get("aggregation") or {}
    coverage = stats.get("coverage") or {}
    story = [
        Paragraph(f"Cineverity Report — Run {run.id}", styles["Title"]),
        Paragraph(f"Input: {run.input_value} · Status: {run.status}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph(
            f"Risk overall: {aggregation.get('risk_overall')} ({aggregation.get('band')}) · "
            f"CI {aggregation.get('ci_low')}–{aggregation.get('ci_high')} · "
            f"Coverage: {coverage.get('status')} · Reviews: {len(rows)}",
            styles["Normal"],
        ),
        Spacer(1, 12),
    ]
    platform_rows = [["Platform", "Risk", "Band", "Reviews"]]
    for platform, data in (aggregation.get("platforms") or {}).items():
        platform_rows.append(
            [platform, str(data.get("risk")), str(data.get("band")), str(data.get("n"))]
        )
    if len(platform_rows) > 1:
        table = Table(platform_rows)
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
        story.append(table)
        story.append(Spacer(1, 12))
    story.append(Paragraph("Top flagged reviews", styles["Heading2"]))
    flagged = sorted(
        [r for r in rows if r["flags"]], key=lambda r: (r["risk"] or 0), reverse=True
    )[:10]
    flag_rows = [["Review", "Platform", "Risk", "Flags"]]
    for r in flagged:
        flag_rows.append([str(r["review_id"]), r["platform"], str(r["risk"]), r["flags"]])
    if len(flag_rows) > 1:
        table = Table(flag_rows)
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
        story.append(table)
    else:
        story.append(Paragraph("No flagged reviews in this run.", styles["Normal"]))
    doc.build(story)
    return buffer.getvalue()


@router.get("/{run_id}/export", dependencies=[Depends(require_scope("export:read"))])
def export_run_reviews(run_id: int, format: str = "csv"):
    """Export run reviews with signals/flags as CSV, Parquet, or PDF (P3-07)."""
    import csv
    import io

    if format not in {"csv", "parquet", "pdf"}:
        return problem(400, "UNSUPPORTED_FORMAT", f"Format {format!r} is not available; use csv, parquet, or pdf.", instance=f"/api/v1/runs/{run_id}/export")
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}.", instance=f"/api/v1/runs/{run_id}/export")
        rows = _export_rows(db, run_id)
        if format == "pdf":
            content = _export_pdf(db, run, rows)
            return Response(
                content=content,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="run-{run_id}-report.pdf"'},
            )

    if format == "parquet":
        import pyarrow as pa
        import pyarrow.parquet as pq

        columns = {column: [row[column] for row in rows] for column in EXPORT_COLUMNS}
        table = pa.table(columns)
        sink = io.BytesIO()
        pq.write_table(table, sink)
        return Response(
            content=sink.getvalue(),
            media_type="application/vnd.apache.parquet",
            headers={"Content-Disposition": f'attachment; filename="run-{run_id}-reviews.parquet"'},
        )
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {k: _csv_safe("" if v is None else v) for k, v in row.items()}
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="run-{run_id}-reviews.csv"'},
    )


@router.get("/{run_id}/reviews/{review_id}")
def get_run_review(run_id: int, review_id: int):
    with SessionLocal() as db:
        review = db.query(Review).filter(Review.id == review_id, Review.run_id == run_id).one_or_none()
        if review is None:
            return problem(
                404,
                "REVIEW_NOT_FOUND",
                f"No review {review_id} in run {run_id}.",
                instance=f"/api/v1/runs/{run_id}/reviews/{review_id}",
            )
        risks = _review_risks(db, [review.id])
        risk = risks.get(review.id)
        signals = (
            db.query(ReviewSignal).filter(ReviewSignal.review_id == review.id).order_by(ReviewSignal.signal).all()
        )
        flags = db.query(ReviewFlag).filter(ReviewFlag.review_id == review.id).all()
        return {
            "review_id": review.id,
            "run_id": review.run_id,
            "platform": review.platform.value if hasattr(review.platform, "value") else str(review.platform),
            "language": review.language,
            "script": review.script,
            "rating": review.rating,
            "rating_scale": review.rating_scale,
            "verified": review.verified,
            "author_hash": review.author_hash,
            "text": review.text,
            "posted_at": review.posted_at.isoformat() if review.posted_at else None,
            "timestamp_precision": review.timestamp_precision,
            "release_relative_hours": review.release_relative_hours,
            "release_basis": review.release_basis,
            "source_url": review.source_url,
            "risk": round(risk, 2) if risk is not None else None,
            "band": band_for(risk) if risk is not None else None,
            "signals": [
                {
                    "signal": s.signal,
                    "value": s.value,
                    "confidence": s.confidence,
                    "available": s.available,
                    "evidence": s.evidence,
                    "model_version": s.model_version,
                }
                for s in signals
            ],
            "flags": [
                {
                    "code": f.code,
                    "label": _FLAG_LABELS.get(f.code, f.code.replace("_", " ").title()),
                    "severity": f.severity,
                    "weight": f.weight,
                    "evidence": f.evidence,
                }
                for f in flags
            ],
            "reasons": explain_review(
                {s.signal: s.value for s in signals},
                {s.signal: (s.evidence or {}) for s in signals},
                [
                    {"code": f.code, "severity": f.severity, "weight": f.weight, "evidence": f.evidence}
                    for f in flags
                ],
            )["reasons"],
        }
