"""Liveness/readiness (P4-03): /health verifies DB reachability."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    checks = {"database": "ok"}
    try:
        from app.db.session import SessionLocal

        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # readiness fails closed
        checks["database"] = f"unavailable: {exc.__class__.__name__}"
        return JSONResponse(status_code=503, content={"status": "degraded", "checks": checks})
    return {"status": "ok", "checks": checks}
