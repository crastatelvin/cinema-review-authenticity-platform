"""POST /api/v1/titles/resolve (P1-04)."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from app.schemas import ResolveRequest
from app.services.title_resolution import resolve_input

router = APIRouter(prefix="/api/v1/titles", tags=["v1-titles"])


@router.post("/resolve")
async def resolve_title(payload: ResolveRequest):
    result = await resolve_input(payload.input)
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
