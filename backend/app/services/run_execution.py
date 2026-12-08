"""Staged run orchestration (P1-05, plan §11).

Pipeline: resolve -> plan -> fetch -> normalize -> dedupe -> cluster
-> score -> calibrate -> aggregate -> explain -> persist.

Every stage writes a ``run_stages`` row; every significant transition
writes a ``run_events`` row (the replayable source of truth) and a
best-effort entry on the Redis stream ``run:{id}:events``. The DB —
not Redis — backs the SSE replay endpoint, so events survive Redis
outages (plan §11.2/§11.4).

The cluster stage runs real MinHash+embedding clustering (P2-06).
Calibration has no standalone pass: S1 calibration lives in the
deception predictor (P2-04) when an approved model is active, so the
calibrate stage records ``skipped`` with that reason, never silently.
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime, timezone

import httpx

import redis
import structlog

from app.core.config import settings
from app.db.models import (
    Cluster,
    Movie,
    Platform,
    Review,
    ReviewEmbedding,
    ReviewFlag,
    ReviewSignal,
    Run,
    RunEvent,
    RunScore,
    RunStage,
    Title,
    TitleRelease,
)
from app.db.session import SessionLocal
from app.db.vector_store import EMBEDDING_MODEL, encode_texts
from app.engine.aggregation import aggregate_run
from app.engine.baselines import expected_language_distribution, get_baseline
from app.engine.clustering import cluster_reviews
from app.engine.scoring import WEIGHTS_VERSION
from app.services.model_registry import get_active_model
from app.engine.explanations import run_waterfall
from app.engine.language_mix import language_mix_analysis
from app.engine.quality import validate_row
from app.engine.scoring import platform_divergences
from app.engine.signals import compute_signals, content_hash_for, identity_key_for
from app.engine.temporal import temporal_analysis
from app.ml.duplicate import duplicate_fraction
from app.services.normalization import normalize_row
from app.services.analysis_service import (
    SOURCE_TIMEOUT_SECONDS,
    analyze_reviews,
    review_to_row,
)
from app.services.source_planner import plan_sources
from app.services.title_resolution import ResolutionResult, TitleCandidate, detect_platform

logger = structlog.get_logger(__name__)

STAGES = (
    "resolve",
    "plan",
    "fetch",
    "normalize",
    "dedupe",
    "cluster",
    "score",
    "calibrate",
    "aggregate",
    "explain",
    "persist",
)

TERMINAL_RUN_STATUSES = {"completed", "failed", "cancelled"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        settings.redis_url, socket_connect_timeout=2, socket_timeout=2, decode_responses=True
    )


class _Emitter:
    """Persists run events (DB) and mirrors them to Redis Streams."""

    def __init__(self, db, run_id: int):
        self.db = db
        self.run_id = run_id
        self.seq = 0

    def emit(self, event_type: str, payload: dict) -> int:
        self.seq += 1
        # Heartbeat (P1-38): every event refreshes run.stats.heartbeat_at
        # so stuck detection can spot a dead worker.
        run_row = self.db.get(Run, self.run_id)
        if run_row is not None:
            stats = dict(run_row.stats or {})
            stats["heartbeat_at"] = _now().isoformat()
            run_row.stats = stats
        self.db.add(
            RunEvent(run_id=self.run_id, seq=self.seq, type=event_type, payload=payload)
        )
        self.db.commit()
        try:
            _redis_client().xadd(
                f"run:{self.run_id}:events",
                {"seq": str(self.seq), "type": event_type, "payload": json.dumps(payload)},
                maxlen=10000,
                approximate=True,
            )
        except Exception as exc:  # Redis is a mirror; the DB row above is authoritative.
            logger.warning("redis_stream_unavailable", run_id=self.run_id, error=str(exc))
        return self.seq


def _start_stage(db, run_id: int, stage: str, source_key: str | None = None) -> RunStage:
    row = RunStage(run_id=run_id, stage=stage, source_key=source_key, status="running", started_at=_now())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _finish_stage(db, row: RunStage, status: str, counts: dict | None = None, error: str | None = None) -> None:
    row.status = status
    row.finished_at = _now()
    if counts is not None:
        row.counts = counts
    if error is not None:
        row.error = error
    db.commit()


def compute_coverage(
    planned_keys: list[str],
    succeeded_keys: list[str],
    failures: list[dict],
    skipped: list[dict],
    review_count: int,
) -> dict:
    """Aggregate coverage status for a run (P1-06, plan §11.4 taxonomy).

    status: ``ok`` (everything planned succeeded), ``partial`` (some
    reviews collected but sources failed/skipped), ``failed`` (no
    reviews at all). ``insufficient_coverage`` is an aggregation-level
    verdict added in P1-21 when review counts are too small to score.
    """
    if review_count == 0:
        status = "failed"
    elif failures or skipped:
        status = "partial"
    else:
        status = "ok"
    return {
        "status": status,
        "requested": len(planned_keys),
        "succeeded": succeeded_keys,
        "failed": failures,
        "skipped": skipped,
        "reviews": review_count,
        "coverage_ratio": round(len(succeeded_keys) / len(planned_keys), 3) if planned_keys else 0.0,
    }


def _source_class(key: str):
    """Map a planned source key to its adapter class (None if not built yet)."""
    from app.scrapers.api_sources import OMDBSource, RedditSource, TMDBSource, YouTubeSource
    from app.scrapers.scraped_sources import (
        BollywoodHungamaSource,
        BookMyShowSource,
        GenericReviewPageSource,
        IMDBSource,
        KoimoiSource,
        LetterboxdSource,
        MetacriticSource,
        RottenTomatoesSource,
        TimesOfIndiaSource,
    )

    return {
        "tmdb": TMDBSource,
        "reddit": RedditSource,
        "omdb": OMDBSource,
        "youtube": YouTubeSource,
        "imdb": IMDBSource,
        "bookmyshow": BookMyShowSource,
        "koimoi": KoimoiSource,
        "bollywood_hungama": BollywoodHungamaSource,
        "times_of_india": TimesOfIndiaSource,
        "rotten_tomatoes": RottenTomatoesSource,
        "metacritic": MetacriticSource,
        "letterboxd": LetterboxdSource,
        "generic_web": GenericReviewPageSource,
    }.get(key)


def classify_fetch_error(result: BaseException) -> str:
    """Map a fetch exception to the §11.4 status taxonomy (P1-29)."""
    if getattr(result, "status_code", None) == 429:
        return "rate_limited"
    if isinstance(result, httpx.HTTPStatusError):
        code = result.response.status_code if result.response is not None else None
        if code in (401, 403):
            return "blocked"
        if code == 429:
            return "rate_limited"
    if isinstance(result, (asyncio.TimeoutError, TimeoutError)):
        return "failed"
    return "failed"


class _RunCancelled(Exception):
    """Raised at stage boundaries when cancellation was requested (P1-38)."""


def _check_cancelled(db, run: Run) -> None:
    db.refresh(run)
    stats = run.stats or {}
    if stats.get("cancel_requested") or run.status == "cancelled":
        raise _RunCancelled(run.id)


def get_run_error(run_id: int) -> str | None:
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        return (run.stats or {}).get("error") if run is not None else None


def detect_stuck_runs(timeout_minutes: int = 30, session_factory=None) -> list[int]:
    """Mark runs whose heartbeat went silent as failed (P1-38).

    Returns the ids transitioned. Intended for a periodic sweeper
    (Celery beat in P3 monitors); safe to call any time.
    """
    from datetime import timedelta

    Session = session_factory or SessionLocal
    cutoff = _now() - timedelta(minutes=timeout_minutes)
    stuck: list[int] = []
    with Session() as db:
        runs = db.query(Run).filter(Run.status == "running").all()
        for run in runs:
            heartbeat_raw = (run.stats or {}).get("heartbeat_at")
            heartbeat = None
            if heartbeat_raw:
                try:
                    heartbeat = datetime.fromisoformat(heartbeat_raw)
                except ValueError:
                    heartbeat = None
            if heartbeat is None:
                heartbeat = run.started_at
            if heartbeat is not None and heartbeat.tzinfo is None:
                heartbeat = heartbeat.replace(tzinfo=timezone.utc)
            if heartbeat is None or heartbeat < cutoff:
                run.status = "failed"
                stats = dict(run.stats or {})
                stats["error"] = f"stuck: no heartbeat for {timeout_minutes} minutes"
                run.stats = stats
                run.finished_at = _now()
                max_seq = (
                    db.query(RunEvent.seq)
                    .filter(RunEvent.run_id == run.id)
                    .order_by(RunEvent.seq.desc())
                    .first()
                )
                next_seq = (max_seq[0] + 1) if max_seq else 1
                db.add(
                    RunEvent(
                        run_id=run.id,
                        seq=next_seq,
                        type="run.failed",
                        payload={"error": stats["error"]},
                    )
                )
                stuck.append(run.id)
        db.commit()
    return stuck


def _dispatch_webhook(db, run, event_type: str, payload: dict) -> None:
    """Best-effort outbound webhook dispatch (P3-16); never fails a run."""
    try:
        from app.services.webhooks import dispatch_event

        dispatch_event(db, run.org_id, event_type, payload)
    except Exception as exc:
        logger.warning("webhook_dispatch_failed", run_id=run.id, error=str(exc))


def _run_sync(coro):
    """Run a coroutine from sync code, even inside a running event loop.

    Celery workers have no running loop, but in-process callers (tests,
    future sync triggers) do — ``asyncio.run`` would raise there.
    Falls back to a dedicated thread with its own loop.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    outcome: dict = {}

    def _target():
        try:
            outcome["value"] = asyncio.run(coro)
        except BaseException as exc:  # propagated to the calling thread below
            outcome["error"] = exc

    thread = threading.Thread(target=_target)
    thread.start()
    thread.join()
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


async def _fetch_enabled_sources(query: str, keys: list[str], generic_query: str | None = None, byok: dict | None = None):
    """Fetch each enabled source in isolation; returns (results, classes).

    ``generic_query`` overrides the fetch URL for generic_web (Wikipedia
    fallback articles for name inputs carry no URL in the run input).
    """
    sources = []
    for key in keys:
        cls = _source_class(key)
        instance = cls() if cls else None
        if instance is not None and byok:
            # BYOK overrides (browser-only keys relayed ephemerally per run).
            if key in ("tmdb", "youtube", "omdb") and byok.get(key):
                instance.api_key = byok[key]
            if key == "reddit":
                instance.client_id_override = byok.get("reddit_id")
                instance.client_secret_override = byok.get("reddit_secret")
        sources.append((key, instance))
    tasks = [
        asyncio.wait_for(
            src.fetch_reviews(generic_query if (source_key == "generic_web" and generic_query) else query),
            timeout=SOURCE_TIMEOUT_SECONDS,
        )
        if src
        else None
        for source_key, src in sources
    ]
    results = []
    for task in tasks:
        if task is None:
            results.append(None)
        else:
            results.append(task)
    gathered = await asyncio.gather(*[t for t in tasks if t is not None], return_exceptions=True)
    merged = []
    gi = iter(gathered)
    for task in results:
        merged.append(None if task is None else next(gi))
    return sources, merged


def _annotate_release_timing(db, run: Run, rows: list[dict]) -> None:
    """Attach release-relative hours vs the earliest known release (P1-21).

    P1-34 supplies the full per-market calendar; earliest overall is
    the conservative basis until then. Only exact/day precision rows
    are annotated (approximate buckets are not instants).
    """
    from datetime import datetime as _dt
    from datetime import time as _time
    from datetime import timezone as _tz

    if not run.title_id:
        return
    release = (
        db.query(TitleRelease)
        .filter(TitleRelease.title_id == run.title_id)
        .order_by(TitleRelease.release_date)
        .first()
    )
    if release is None:
        return
    earliest_release = _dt.combine(release.release_date, _time.min, tzinfo=_tz.utc)
    release_basis = f"release:{release.region}:{release.kind}:{release.release_date.isoformat()}"
    for row in rows:
        if row.get("release_relative_hours") is not None:
            continue
        posted_at = row.get("posted_at")
        if posted_at is not None and row.get("timestamp_precision") in {"exact", "day"}:
            aware = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=_tz.utc)
            row["release_relative_hours"] = (aware - earliest_release).total_seconds() / 3600
            row["release_basis"] = release_basis


def aggregation_context(db, run: Run, title) -> dict:
    """Baseline/rival context for aggregation (shared by execute + replay)."""
    from datetime import timedelta

    from app.engine.baselines import get_rating_shape_baseline

    expected_language = title.original_language if title else None
    baseline_row = get_baseline(db, "language", expected_language, "reviews_per_hour_mean")
    genre = None
    if title is not None and isinstance(title.extra_metadata, dict) and title.extra_metadata.get("genres"):
        genre = str(title.extra_metadata["genres"][0])
    rival_titles: list[str] = []
    if title is not None:
        own_releases = (
            db.query(TitleRelease)
            .filter(TitleRelease.title_id == title.id)
            .order_by(TitleRelease.release_date)
            .all()
        )
        if own_releases:
            lo = own_releases[0].release_date - timedelta(days=60)
            hi = own_releases[-1].release_date + timedelta(days=60)
            rival_titles = [
                row.name
                for row in db.query(Title)
                .join(TitleRelease, TitleRelease.title_id == Title.id)
                .filter(
                    Title.id != title.id,
                    TitleRelease.release_date >= lo,
                    TitleRelease.release_date <= hi,
                )
                .distinct()
                .all()
            ]
    return {
        "expected_language": expected_language,
        "expected_per_hour": baseline_row.value if baseline_row else None,
        "baseline_source": (
            f"{baseline_row.dimension}:{baseline_row.cohort_key}@{baseline_row.version}" if baseline_row else None
        ),
        "rating_baseline": get_rating_shape_baseline(db, expected_language, genre),
        "rival_titles": rival_titles,
    }


def _persist_reviews(db, run: Run, rows: list[dict], signal_results=None, embedding_vectors=None, clusters=None) -> dict:
    """Insert v2 reviews + signals + flags for this run (P1-14).

    A legacy ``movies`` mirror row is written because reviews.movie_id
    is still NOT NULL until the v1 tables retire; v2 linkage is via
    reviews.run_id -> runs.title_id.
    """
    _annotate_release_timing(db, run, rows)
    if signal_results is None:
        signal_results = compute_signals(rows)
    now = _now()

    # Identity lifecycle (P1-41): match this run's reviews against the
    # latest prior snapshot for the same title. Edits keep identity
    # (basis excludes content); vanished reviews are marked deleted.
    lifecycle = {"edited": 0, "removed": 0, "unchanged": 0, "new": 0}
    prior_by_identity: dict[str, Review] = {}
    if run.title_id:
        prior_rows = (
            db.query(Review)
            .join(Run, Review.run_id == Run.id)
            .filter(
                Run.title_id == run.title_id,
                Review.run_id != run.id,
                Review.identity_key.isnot(None),
            )
            .order_by(Review.id)
            .all()
        )
        for prior in prior_rows:
            prior_by_identity[prior.identity_key] = prior
    seen_identities: set[str] = set()

    movie = Movie(title=run.input_value)
    db.add(movie)
    db.flush()

    signal_count = 0
    flag_count = 0
    embedding_count = 0
    review_objs: list = []
    for index, (row, (signals, flags)) in enumerate(zip(rows, signal_results)):
        content_hash = content_hash_for(row)
        identity_key = identity_key_for(row)
        prior = prior_by_identity.get(identity_key)
        first_seen = prior.first_seen_at if (prior is not None and prior.first_seen_at) else now
        if prior is not None:
            seen_identities.add(identity_key)
            if prior.content_hash != content_hash:
                lifecycle["edited"] += 1
                prior.is_deleted = True
            else:
                lifecycle["unchanged"] += 1
                prior.last_seen_at = now
        else:
            lifecycle["new"] += 1
        try:
            platform = Platform(row.get("platform") or "generic_web")
        except ValueError:
            logger.warning("unknown_platform_mapped_generic", platform=row.get("platform"))
            platform = Platform.generic_web
        s1_value = next((s.value for s in signals if s.signal == "S1"), None)
        review = Review(
            movie_id=movie.id,
            run_id=run.id,
            platform=platform,
            source_url=row.get("source_url"),
            author=None,  # v2: hashed only
            author_hash=row.get("author_hash"),
            language=row.get("language") or "en",
            script=row.get("script"),
            rating=row.get("rating"),
            rating_scale=row.get("rating_scale"),
            verified=row.get("verified"),
            text=row.get("text") or "",
            posted_at=row.get("posted_at"),
            timestamp_precision=row.get("timestamp_precision"),
            fake_probability=s1_value,
            content_hash=content_hash,
            identity_key=identity_key,
            first_seen_at=first_seen,
            last_seen_at=now,
            is_deleted=False,
            external_id=row.get("external_id"),
            release_relative_hours=row.get("release_relative_hours"),
            release_basis=row.get("release_basis"),
            raw_hash=row.get("raw_hash"),
        )
        db.add(review)
        db.flush()
        review_objs.append(review)
        if embedding_vectors and index < len(embedding_vectors):
            vector = embedding_vectors[index]
            db.add(
                ReviewEmbedding(
                    review_id=review.id,
                    embedding=[float(x) for x in vector],
                    model=EMBEDDING_MODEL,
                    dim=len(vector),
                )
            )
            embedding_count += 1
        for signal in signals:
            db.add(
                ReviewSignal(
                    review_id=review.id,
                    signal=signal.signal,
                    value=signal.value,
                    confidence=signal.confidence,
                    available=True,
                    evidence=signal.evidence,
                    model_version=signal.model_version,
                )
            )
            signal_count += 1
        for flag in flags:
            db.add(
                ReviewFlag(
                    review_id=review.id,
                    code=flag.code,
                    severity=flag.severity,
                    weight=flag.weight,
                    evidence=flag.evidence,
                )
            )
            flag_count += 1
    for identity, prior in prior_by_identity.items():
        if identity not in seen_identities and not prior.is_deleted:
            prior.is_deleted = True
            lifecycle["removed"] += 1
    clusters_written = 0
    for cluster in clusters or []:
        cluster_row = Cluster(
            run_id=run.id,
            method=cluster.method,
            size=len(cluster.indices),
            cohesion=cluster.cohesion,
            representative_review_id=review_objs[cluster.representative_index].id,
        )
        db.add(cluster_row)
        db.flush()
        for idx in cluster.indices:
            review_objs[idx].cluster_id = cluster_row.id
        clusters_written += 1
    db.commit()
    return {
        "reviews_persisted": len(rows),
        "signals": signal_count,
        "flags": flag_count,
        "embeddings_written": embedding_count,
        "clusters_written": clusters_written,
        "lifecycle": lifecycle,
    }


def execute_run(run_id: int) -> str:
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is None:
            logger.warning("run_not_found", run_id=run_id)
            return "missing"
        run.status = "running"
        run.started_at = _now()
        db.commit()

        # Pin the active approved deception model to this run (P2-12).
        active_model = get_active_model(db, "cineverity-deception", "deception")
        if active_model is not None:
            run.model_version_id = active_model.id
            db.commit()

        emitter = _Emitter(db, run.id)
        current_stage: RunStage | None = None
        try:
            # --- resolve (already resolved at creation; recorded here) ---
            current_stage = _start_stage(db, run.id, "resolve")
            emitter.emit("stage", {"stage": "resolve", "status": "started"})
            _finish_stage(db, current_stage, "completed", {"title_id": run.title_id})
            emitter.emit("stage", {"stage": "resolve", "status": "completed", "title_id": run.title_id})

            # --- plan ---
            current_stage = _start_stage(db, run.id, "plan")
            emitter.emit("stage", {"stage": "plan", "status": "started"})
            title = db.get(Title, run.title_id) if run.title_id else None
            if title is None and run.input_type == "name":
                # Monitor-created runs (P3-06) carry no title yet: resolve now.
                from app.services.title_resolution import resolve_input, upsert_title

                resolved = _run_sync(resolve_input(run.input_value))
                if resolved.candidates:
                    title = upsert_title(db, resolved.candidates[0])
                    run.title_id = title.id
                    db.commit()
            candidate = (
                TitleCandidate(
                    tmdb_id=title.tmdb_id,
                    imdb_id=title.imdb_id,
                    name=title.name,
                    original_name=title.original_name,
                    year=title.year,
                    release_date=None,
                    original_language=title.original_language,
                    poster_url=None,
                    popularity=0.0,
                    confidence=1.0,
                    wiki_url=(title.extra_metadata or {}).get("wiki_url") if title.extra_metadata else None,
                )
                if title
                else None
            )
            resolution = ResolutionResult(
                input_type=run.input_type,
                input_value=run.input_value,
                platform=detect_platform(run.input_value) if run.input_type == "url" else None,
            )
            plan = plan_sources(resolution, candidate)
            skipped = [
                {
                    "key": s.key,
                    "reason": s.reason,
                    "status": "not_authorized" if s.mode in {"partner", "corpus"} else "skipped",
                }
                for s in plan.sources
                if not s.enabled
            ]
            _finish_stage(db, current_stage, "completed", {"planned": plan.keys(), "skipped": skipped})
            emitter.emit("stage", {"stage": "plan", "status": "completed", "planned": plan.keys()})

            # --- fetch (per-source stage rows) ---
            current_stage = _start_stage(db, run.id, "fetch")
            emitter.emit("stage", {"stage": "fetch", "status": "started"})
            from app.services.byok import load_and_clear_run_keys

            _byok = load_and_clear_run_keys(run.id)
            sources, results = _run_sync(
                _fetch_enabled_sources(
                    run.input_value,
                    plan.enabled_keys,
                    generic_query=candidate.wiki_url if candidate else None,
                    byok=_byok or None,
                )
            )
            rows: list[dict] = []
            source_failures: list[dict] = []
            provider_ratings: dict = {}
            succeeded_keys: list[str] = []
            adapter_skipped: list[dict] = []
            for (key, instance), result in zip(sources, results):
                _check_cancelled(db, run)
                stage_row = _start_stage(db, run.id, "fetch", source_key=key)
                if instance is None:
                    _finish_stage(db, stage_row, "skipped", {}, "adapter not yet available (see plan)")
                    adapter_skipped.append({"key": key, "reason": "adapter not yet available"})
                    continue
                ratings = getattr(instance, "provider_ratings", None)
                if ratings:
                    provider_ratings[key] = ratings
                if isinstance(result, BaseException):
                    error = f"{type(result).__name__}: {result}"
                    status = classify_fetch_error(result)
                    _finish_stage(db, stage_row, status, {}, error)
                    source_failures.append({"platform": key, "error": error, "status": status})
                    continue
                coverage_note = getattr(instance, "coverage_note", None)
                if coverage_note and not result:
                    _finish_stage(db, stage_row, "skipped", {}, coverage_note)
                    adapter_skipped.append({"key": key, "reason": coverage_note})
                    continue
                reviews = [review_to_row(rv) for rv in result]
                rows.extend(reviews)
                succeeded_keys.append(key)
                _finish_stage(db, stage_row, "completed", {"reviews": len(reviews)})
                emitter.emit(
                    "stage",
                    {"stage": "fetch", "source": key, "status": "completed", "count": len(reviews)},
                )
            _finish_stage(
                db,
                current_stage,
                "completed",
                {"reviews": len(rows), "failures": source_failures},
            )
            emitter.emit("stage", {"stage": "fetch", "status": "completed", "count": len(rows)})

            # --- normalize (P1-07: script/language, rating scale, author hash) ---
            current_stage = _start_stage(db, run.id, "normalize")
            rows = [normalize_row(r) for r in rows]
            # Quality gate (P1-40): quarantine bad rows with reasons,
            # degrade (null/redact) repairable ones — never silent drops.
            quality: dict[str, dict[str, int]] = {"quarantined": {}, "degraded": {}}
            kept_rows = []
            for row in rows:
                outcome = validate_row(row)
                bucket = quality[outcome["status"]] if outcome["status"] != "ok" else None
                if bucket is not None:
                    for reason in outcome["reasons"]:
                        bucket[reason] = bucket.get(reason, 0) + 1
                if outcome["status"] != "quarantined":
                    kept_rows.append(row)
            rows = kept_rows
            _annotate_release_timing(db, run, rows)
            _finish_stage(db, current_stage, "completed", {"reviews": len(rows), "quality": quality})

            # --- dedupe (exact fraction; near-duplicate clustering next) ---
            _check_cancelled(db, run)
            current_stage = _start_stage(db, run.id, "dedupe")
            dup_fraction = duplicate_fraction([r["text"] for r in rows])
            _finish_stage(db, current_stage, "completed", {"duplicate_fraction": dup_fraction})

            # --- cluster (MinHash + embedding near-duplicates, P2-06) ---
            # Embeddings are computed here and reused by scoring/signals.
            _check_cancelled(db, run)
            current_stage = _start_stage(db, run.id, "cluster")
            emitter.emit("stage", {"stage": "cluster", "status": "started"})
            embedding_vectors = None
            clusters_found = []
            try:
                embedding_vectors = encode_texts([r.get("text") or "" for r in rows])
            except Exception as exc:  # embeddings are enrichment, never fatal
                logger.warning("embedding_failed", run_id=run.id, error=str(exc))
                embedding_vectors = None
            try:
                clusters_found = cluster_reviews(
                    [r.get("text") or "" for r in rows], embedding_vectors=embedding_vectors
                )
            except Exception as exc:
                logger.warning("clustering_failed", run_id=run.id, error=str(exc))
                clusters_found = []
            _finish_stage(
                db,
                current_stage,
                "completed",
                {
                    "clusters": len(clusters_found),
                    "reviews_clustered": sum(len(c.indices) for c in clusters_found),
                },
            )
            emitter.emit(
                "stage",
                {"stage": "cluster", "status": "completed", "clusters": len(clusters_found)},
            )

            # --- score / aggregate / explain (legacy engine until P1-14+) ---
            _check_cancelled(db, run)
            current_stage = _start_stage(db, run.id, "score")
            if not rows:
                raise ValueError(
                    "No reviews fetched from enabled sources for the provided input. "
                    f"Source failures: {source_failures}"
                )
            analysis = analyze_reviews(rows)
            # Approved deception artifact when registered (P2-03), else interim.
            from app.engine.deception_predictor import predictor_for_model

            try:
                deception_predictor = predictor_for_model(active_model)
            except Exception as exc:
                logger.warning("deception_predictor_load_failed", run_id=run.id, error=str(exc))
                deception_predictor = None
            if deception_predictor is None:
                # Governance (P2-18): unapproved/missing models never run silently.
                logger.warning(
                    "no_approved_deception_model_fallback_interim",
                    run_id=run.id,
                    active_model=active_model.version if active_model else None,
                )
            sentiment_predictor = None
            sentiment_model_label = "lexicon-fallback"
            try:
                from app.engine.sentiment_predictor import sentiment_predictor_for_model

                active_sentiment = get_active_model(db, "cineverity-sentiment", "sentiment")
                sentiment_predictor = sentiment_predictor_for_model(active_sentiment)
                if sentiment_predictor is not None and active_sentiment is not None:
                    sentiment_model_label = f"{active_sentiment.name}@{active_sentiment.version}"
            except Exception as exc:
                logger.warning("sentiment_predictor_load_failed", run_id=run.id, error=str(exc))
                sentiment_predictor = None
            cluster_sizes = {
                idx: len(cluster.indices) for cluster in clusters_found for idx in cluster.indices
            }
            signal_results = compute_signals(
                rows,
                embedding_vectors=embedding_vectors,
                deception_predictor=deception_predictor,
                sentiment_predictor=sentiment_predictor,
                cluster_sizes=cluster_sizes,
            )
            _finish_stage(
                db,
                current_stage,
                "completed",
                {
                    "authenticity_score": analysis.get("authenticity_score"),
                    "signals": sum(len(s) for s, _f in signal_results),
                },
            )

            current_stage = _start_stage(db, run.id, "calibrate")
            _finish_stage(db, current_stage, "skipped", {}, "no standalone calibration pass — S1 calibration lives in the deception predictor (P2-04) when an approved model is active")

            _check_cancelled(db, run)
            current_stage = _start_stage(db, run.id, "aggregate")
            agg_reviews = [
                {**row, "signals": {s.signal: s.value for s in signals}}
                for row, (signals, _flags) in zip(rows, signal_results)
            ]
            context = aggregation_context(db, run, title)
            expected_per_hour = context["expected_per_hour"]
            baseline_source = context["baseline_source"]
            aggregation = aggregate_run(
                agg_reviews,
                expected_language=context["expected_language"],
                seed=run.seed or 42,
                expected_per_hour=expected_per_hour,
                rating_baseline=context["rating_baseline"],
                rival_titles=context["rival_titles"],
            )
            waterfall = run_waterfall(signal_results)
            from app.engine.coordination_graph import build_coordination_graph

            coordination = build_coordination_graph(rows)
            _finish_stage(
                db,
                current_stage,
                "completed",
                {"risk_overall": aggregation["risk_overall"], "status": aggregation["status"]},
            )

            current_stage = _start_stage(db, run.id, "explain")
            _finish_stage(db, current_stage, "completed", {"has_summary": bool(analysis.get("summary"))})

            # --- persist (P1-14: reviews + per-review signals/flags) ---
            _check_cancelled(db, run)
            current_stage = _start_stage(db, run.id, "persist")
            coverage = compute_coverage(
                plan.keys(), succeeded_keys, source_failures, skipped + adapter_skipped, len(rows)
            )
            persisted = _persist_reviews(db, run, rows, signal_results, embedding_vectors, clusters_found)
            temporal = temporal_analysis(
                rows,
                analysis_timezone=run.timezone or "Asia/Kolkata",
                expected_per_hour=expected_per_hour,
                baseline_source=baseline_source,
            )
            # S8 from v2 platform risks when available (P1-21), else legacy.
            v2_risks = {
                p: d["risk"]
                for p, d in aggregation["platforms"].items()
                if d.get("risk") is not None
            }
            legacy_risks = {
                p["platform"]: 100.0 - float(p["score"]) for p in analysis.get("platforms", [])
            }
            divergence = platform_divergences(v2_risks or legacy_risks)
            if aggregation["risk_overall"] is not None:
                db.query(RunScore).filter(RunScore.run_id == run.id).update({"is_current": False})
                db.add(
                    RunScore(
                        run_id=run.id,
                        weights_version=aggregation["weights_version"],
                        risk_overall=aggregation["risk_overall"],
                        ci_low=aggregation["ci_low"],
                        ci_high=aggregation["ci_high"],
                        is_current=True,
                    )
                )
            language_mix = language_mix_analysis(
                rows,
                title.original_language if title else None,
                expected_distribution=expected_language_distribution(
                    db, title.original_language if title else None
                ),
            )
            run.stats = {
                **({"monitor_id": (run.stats or {}).get("monitor_id")} if (run.stats or {}).get("monitor_id") else {}),
                "reviews": len(rows),
                "authenticity_score": analysis.get("authenticity_score"),
                "source_failures": source_failures,
                "coverage": coverage,
                "temporal": temporal,
                "divergence": divergence,
                "language_mix": language_mix,
                "aggregation": aggregation,
                "waterfall": waterfall,
                "coordination": coordination,
                "coordination": coordination,
                "quality": quality,
                "model_versions": {
                    "deception": (
                        f"{active_model.name}@{active_model.version}"
                        if active_model is not None
                        else "interim-v1 (unregistered interim)"
                    ),
                    "sentiment": sentiment_model_label,
                    "embeddings": EMBEDDING_MODEL,
                    "weights": WEIGHTS_VERSION,
                },
                "persisted": persisted,
                **({"provider_ratings": provider_ratings} if provider_ratings else {}),
            }
            run.status = "completed"
            run.finished_at = _now()
            try:
                from app.services.cost import estimate_run_cost

                run.stats["cost_usd"] = estimate_run_cost(len(rows))
            except Exception:
                pass
            db.commit()
            _finish_stage(db, current_stage, "completed", {"reviews": len(rows), **persisted})
            emitter.emit(
                "run.completed",
                {
                    "reviews": len(rows),
                    "authenticity_score": analysis.get("authenticity_score"),
                    "coverage_status": coverage["status"],
                },
            )
            _dispatch_webhook(db, run, "run.completed", {"run_id": run.id, "status": "completed", "reviews": len(rows)})
            try:
                from app.services.cost import cost_alert_threshold, estimate_run_cost

                _cost = estimate_run_cost(len(rows))
                if _cost > cost_alert_threshold():
                    logger.warning("run_cost_outlier", run_id=run.id, cost_usd=_cost, threshold_usd=cost_alert_threshold())
                    _dispatch_webhook(db, run, "run.cost_alert", {"run_id": run.id, "cost_usd": _cost, "threshold_usd": cost_alert_threshold(), "reviews": len(rows)})
            except Exception:
                pass
            try:
                from app.core.metrics import record_run_terminal

                record_run_terminal("completed", reviews=len(rows))
            except Exception:
                pass
            try:
                if run.org_id is not None:
                    from app.db.models import ProductEvent

                    db.add(ProductEvent(org_id=run.org_id, user_id=None, event_type="run_completed", metadata_={"run_id": run.id}))
                    db.commit()
            except Exception:
                db.rollback()
            try:
                from app.services.monitors import maybe_alert

                maybe_alert(db, run)
            except Exception as exc:
                logger.warning("monitor_alert_failed", run_id=run.id, error=str(exc))
            return "completed"
        except _RunCancelled:
            logger.warning("run_cancelled", run_id=run.id)
            if current_stage is not None and current_stage.status == "running":
                _finish_stage(db, current_stage, "skipped", {}, "cancelled")
            run.status = "cancelled"
            run.finished_at = _now()
            db.commit()
            emitter.emit("run.cancelled", {})
            return "cancelled"
        except Exception as exc:
            logger.warning("run_failed", run_id=run.id, error=str(exc))
            if current_stage is not None and current_stage.status == "running":
                _finish_stage(db, current_stage, "failed", {}, str(exc))
            run.status = "failed"
            failed_coverage = compute_coverage(
                plan.keys() if "plan" in locals() else [],
                succeeded_keys if "succeeded_keys" in locals() else [],
                source_failures if "source_failures" in locals() else [],
                (skipped + adapter_skipped)
                if ("skipped" in locals() and "adapter_skipped" in locals())
                else [],
                0,
            )
            run.stats = {"error": str(exc), "coverage": failed_coverage}
            run.finished_at = _now()
            db.commit()
            emitter.emit("run.failed", {"error": str(exc)})
            _dispatch_webhook(db, run, "run.failed", {"run_id": run.id, "status": "failed", "error": str(exc)})
            try:
                from app.core.metrics import record_run_terminal

                record_run_terminal("failed")
            except Exception:
                pass
            return "failed"
