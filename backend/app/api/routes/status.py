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


def _check_redis() -> str:
    try:
        import redis

        from app.core.config import settings

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        return "ok"
    except Exception:
        return "down"


def _check_worker() -> str:
    try:
        from app.tasks.celery_app import celery_app

        inspected = celery_app.control.inspect(timeout=1.0).ping()
        return "ok" if inspected else "unknown"
    except Exception:
        return "unknown"


@router.get("/status")
def status():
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
