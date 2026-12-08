"""POST /api/v1/titles/resolve + /plan (P1-04/P3-04)."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.problems import problem
from app.schemas import ResolveRequest
from app.services.source_planner import UnknownTitleError, plan_sources
from app.services.title_resolution import resolve_input

router = APIRouter(prefix="/api/v1/titles", tags=["v1-titles"])


class PlanIn(BaseModel):
    input: str
    selected_tmdb_id: int | None = None


@router.post("/resolve")
async def resolve_title(payload: ResolveRequest, request: Request):
    result = await resolve_input(
        payload.input,
        tmdb_api_key=(request.headers.get("x-cv-provider-tmdb") or None),
    )
    data = asdict(result)
    return {
        "input_type": data["input_type"],
        "input_value": data["input_value"],
        "platform": data["platform"],
        "title_hint": data["title_hint"],
        "imdb_id_hint": data["imdb_id_hint"],
        "tmdb_available": data["tmdb_available"],
        "candidates": data["candidates"],
    }


@router.post("/plan")
async def plan_title(payload: PlanIn, request: Request):
    """Resolve + source plan preview for the wizard (P3-04)."""
    resolution = await resolve_input(
        payload.input,
        tmdb_api_key=(request.headers.get("x-cv-provider-tmdb") or None),
    )
    candidate = None
    if resolution.candidates:
        if payload.selected_tmdb_id is not None:
            candidate = next(
                (c for c in resolution.candidates if c.tmdb_id == payload.selected_tmdb_id),
                resolution.candidates[0],
            )
        else:
            candidate = resolution.candidates[0]
    try:
        plan = plan_sources(resolution, candidate)
    except UnknownTitleError as exc:
        return problem(422, "TITLE_NOT_RESOLVED", str(exc), instance="/api/v1/titles/plan")
    return {
        "input_type": resolution.input_type,
        "platform": resolution.platform,
        "selected": asdict(candidate) if candidate else None,
        "sources": [
            {"key": s.key, "mode": s.mode, "enabled": s.enabled, "reason": s.reason} for s in plan.sources
        ],
    }
