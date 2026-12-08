"""AI chat API (P3-10): tool-calling assistant over stored run data.

POST /api/v1/chat         JSON answer (tool loop, max 3 rounds)
POST /api/v1/chat/stream  SSE deltas (falls back to template agent
                          streaming when no provider is configured)
GET  /api/v1/ai/providers configured provider names/models (no keys)

Guardrail: the model explains stored aggregates via tools; it never
computes the risk score itself (plan §12.3).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agents.chat_agent import chat_reply
from app.db.models import Run
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.ai_gateway import chat, chat_stream, list_providers

router = APIRouter(prefix="/api/v1", tags=["v1-chat"])

_SYSTEM = (
    "You explain Cineverity review-authenticity analyses. You may call "
    "get_run_summary to fetch stored aggregates. Cite only values the "
    "tool returns; never invent risk numbers. Risk is a coordination "
    "signal, not proof of manipulation."
)


class ChatIn(BaseModel):
    message: str
    run_id: int | None = None
    provider: str | None = None


def _tool_result(db, run_id: int) -> dict:
    run = db.get(Run, run_id)
    if run is None:
        return {"error": f"run {run_id} not found"}
    stats = run.stats or {}
    return {
        "run_id": run.id,
        "status": run.status,
        "coverage": stats.get("coverage"),
        "aggregation": stats.get("aggregation"),
    }


async def _run_tool_loop(message: str, run_id: int | None, provider: str | None, byok_key: str | None = None) -> str:
    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": message},
    ]
    with SessionLocal() as db:
        for _round in range(3):
            assistant = await chat(messages, provider_name=provider, byok_key=byok_key)
            tool_calls = assistant.get("tool_calls") or []
            if not tool_calls:
                return assistant.get("content") or ""
            messages.append(assistant)
            for call in tool_calls:
                fn = call.get("function") or {}
                if fn.get("name") != "get_run_summary":
                    result = {"error": f"unknown tool {fn.get('name')}"}
                else:
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except ValueError:
                        args = {}
                    result = _tool_result(db, int(args.get("run_id", run_id or 0)))
                messages.append(
                    {"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)}
                )
    return "I could not finish that analysis within the tool-call limit."


@router.get("/ai/providers")
def providers(user=Depends(get_current_user)):
    return {"providers": list_providers()}


@router.post("/chat")
async def chat_endpoint(payload: ChatIn, request: Request, user=Depends(get_current_user)):
    byok_key = request.headers.get("x-cv-provider-openai") or None
    if not list_providers() and not byok_key:
        # Template fallback (existing deterministic agent).
        text = chat_reply(payload.message)
        return {"provider": "template", "reply": text}
    reply = await _run_tool_loop(payload.message, payload.run_id, payload.provider, byok_key=byok_key)
    return {"provider": payload.provider or "default", "reply": reply}


@router.post("/chat/stream")
async def chat_stream_endpoint(payload: ChatIn, request: Request, user=Depends(get_current_user)):
    byok_key = request.headers.get("x-cv-provider-openai") or None

    async def generate():
        if not list_providers() and not byok_key:
            text = chat_reply(payload.message)
            for token in text.split():
                yield f"data: {token} \n\n"
            return
        messages = [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": payload.message},
        ]
        async for delta in chat_stream(messages, provider_name=payload.provider, byok_key=byok_key):
            yield f"data: {delta} \n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
