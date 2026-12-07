"""RFC 9457 problem+json responses (plan §6.5)."""

from __future__ import annotations

from fastapi.responses import JSONResponse


def problem(
    status_code: int,
    code: str,
    detail: str,
    *,
    instance: str | None = None,
    retryable: bool = False,
) -> JSONResponse:
    content: dict = {
        "type": f"https://cineverity.app/errors/{code.lower().replace('_', '-')}",
        "title": code.replace("_", " ").title(),
        "status": status_code,
        "detail": detail,
        "code": code,
        "retryable": retryable,
    }
    if instance:
        content["instance"] = instance
    return JSONResponse(status_code=status_code, media_type="application/problem+json", content=content)
