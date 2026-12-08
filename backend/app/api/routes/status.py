"""Public status endpoint (P3-18). No auth: capability-free health facts."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1", tags=["v1-status"])


def _check_database() -> str:
    try:
        import app.db.session as session_module
        from sqlalchemy import text

        with session_module.SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "down"


_REDIS_CLIENT = None


def _check_redis() -> str:
    global _REDIS_CLIENT
    try:
        if _REDIS_CLIENT is None:
            import redis

            from app.core.config import settings

            _REDIS_CLIENT = redis.Redis.from_url(
                settings.redis_url, socket_connect_timeout=1, socket_timeout=1
            )
        _REDIS_CLIENT.ping()
        return "ok"
    except Exception:
        _REDIS_CLIENT = None
        return "down"


_WORKER_CACHE: dict = {"value": "unknown", "at": 0.0}
_WORKER_CACHE_LOCK = __import__("threading").Lock()
_STATUS_CACHE_LOCK = __import__("threading").Lock()
_WORKER_TTL_SECONDS = 10.0


def _inspect_worker() -> str:
    try:
        from app.tasks.celery_app import celery_app

        inspected = celery_app.control.inspect(timeout=0.2).ping()
        return "ok" if inspected else "unknown"
    except Exception:
        return "unknown"


def _check_worker() -> str:
    # Celery inspect() is not safe to call concurrently from many threads
    # (shared reply queue deadlocks under load — found by the P4-02 load
    # test); and a synchronous refresh every TTL creates lock convoys.
    # Policy: serve cache while fresh; when stale, return the stale value
    # immediately and refresh on a background thread (stale-while-
    # revalidate). Only the very first call computes inline.
    import threading as _threading
    import time as _time

    now = _time.monotonic()
    age = now - _WORKER_CACHE["at"]
    if age < _WORKER_TTL_SECONDS:
        return _WORKER_CACHE["value"]
    if _WORKER_CACHE["at"] > 0:
        if _WORKER_CACHE_LOCK.acquire(blocking=False):
            def _refresh():
                try:
                    _WORKER_CACHE["value"] = _inspect_worker()
                    _WORKER_CACHE["at"] = _time.monotonic()
                finally:
                    _WORKER_CACHE_LOCK.release()

            _threading.Thread(target=_refresh, daemon=True).start()
        return _WORKER_CACHE["value"]
    with _WORKER_CACHE_LOCK:
        _WORKER_CACHE["value"] = _inspect_worker()
        _WORKER_CACHE["at"] = _time.monotonic()
        return _WORKER_CACHE["value"]


def _compute_status() -> dict:
    components = {
        "database": _check_database(),
        "redis": _check_redis(),
        "worker": _check_worker(),
    }
    if components["database"] == "down":
        overall = "down"
    elif any(v != "ok" for v in components.values()):
        overall = "degraded"
    else:
        overall = "ok"
    return {"status": overall, "components": components}


# Whole-payload cache (5s, stale-while-revalidate): the public status page
# tolerates seconds of staleness; /health remains the uncached readiness
# probe. Prevents component-check latency (pool checkout, redis connect,
# celery inspect) from tailing p95 under load (P4-02).
_STATUS_CACHE: dict = {"value": None, "at": 0.0}
_STATUS_TTL_SECONDS = 5.0


@router.get("/status")
def status():
    import threading as _threading
    import time as _time

    now = _time.monotonic()
    if _STATUS_CACHE["value"] is not None and now - _STATUS_CACHE["at"] < _STATUS_TTL_SECONDS:
        return _STATUS_CACHE["value"]
    if _STATUS_CACHE["value"] is not None:
        if _STATUS_CACHE_LOCK.acquire(blocking=False):
            def _refresh():
                try:
                    _STATUS_CACHE["value"] = _compute_status()
                    _STATUS_CACHE["at"] = _time.monotonic()
                finally:
                    _STATUS_CACHE_LOCK.release()

            _threading.Thread(target=_refresh, daemon=True).start()
        return _STATUS_CACHE["value"]
    with _STATUS_CACHE_LOCK:
        _STATUS_CACHE["value"] = _compute_status()
        _STATUS_CACHE["at"] = _time.monotonic()
        return _STATUS_CACHE["value"]
