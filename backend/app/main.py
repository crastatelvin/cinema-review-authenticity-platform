from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from prometheus_fastapi_instrumentator import Instrumentator
import sentry_sdk
import structlog
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.routes.admin import router as admin_router
from app.api.routes.analyze import router as analyze_router
from app.api.routes.annotations import router as annotations_router
from app.api.routes.api_keys import router as api_keys_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat_v1 import router as chat_v1_router
from app.api.routes.billing import router as billing_router
from app.api.routes.datasets import router as datasets_router
from app.api.routes.events import router as events_router
from app.api.routes.chat import router as chat_router
from app.api.routes.health import router as health_router
from app.api.routes.models import router as models_router
from app.api.routes.monitors import router as monitors_router
from app.api.routes.orgs import router as orgs_router
from app.api.routes.reports import router as reports_router
from app.api.routes.runs import comparisons_router, router as runs_router
from app.api.routes.status import router as status_router
from app.api.routes.webhooks import router as webhooks_router
from app.api.routes.titles import router as titles_router
from app.core.config import settings
from app.core import metrics as _metrics  # noqa: F401  (registers series at boot)
from app.core.limiter import limiter
from app.core.logging import configure_logging
from app.core.startup import production_secret_problems, validate_startup_config
from app.security import require_api_key

configure_logging()
logger = structlog.get_logger(__name__)
_secret_problems = production_secret_problems(settings)
if _secret_problems:
    raise RuntimeError("Refusing to start in production: " + "; ".join(_secret_problems))
for _warning in validate_startup_config(settings):
    logger.warning("startup_config_warning", detail=_warning)
if settings.sentry_dsn:
    sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=settings.sentry_traces_sample_rate)

app = FastAPI(title=settings.app_name)
app.state.limiter = limiter


def _rate_limit_handler(request, exc: RateLimitExceeded):
    # RFC 9457 + Retry-After (plan §6.5) instead of SlowAPI's plain text.
    from app.core.problems import problem

    response = problem(
        429,
        "RATE_LIMITED",
        "Rate limit exceeded for this endpoint. Retry after the reset window.",
        instance=str(request.url.path),
        retryable=True,
    )
    response.headers["Retry-After"] = "60"
    return response


app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)


from app.security import _ProblemResponse  # noqa: E402


@app.exception_handler(_ProblemResponse)
async def _problem_response_handler(request, exc: _ProblemResponse):
    return exc.response
app.add_middleware(SlowAPIMiddleware)

origins = [x.strip() for x in settings.allow_cors_origins.split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(analyze_router, dependencies=[Depends(require_api_key)])
app.include_router(chat_router, dependencies=[Depends(require_api_key)])
app.include_router(titles_router, dependencies=[Depends(require_api_key)])
app.include_router(runs_router, dependencies=[Depends(require_api_key)])
app.include_router(comparisons_router, dependencies=[Depends(require_api_key)])
app.include_router(annotations_router, dependencies=[Depends(require_api_key)])
app.include_router(models_router, dependencies=[Depends(require_api_key)])
# Auth routes manage their own credential checks (session cookie or legacy key).
app.include_router(auth_router)
app.include_router(orgs_router)
app.include_router(api_keys_router)
app.include_router(webhooks_router)
app.include_router(monitors_router)
app.include_router(datasets_router)
app.include_router(billing_router)
app.include_router(events_router)
app.include_router(chat_v1_router, dependencies=[Depends(require_api_key)])
app.include_router(status_router)
app.include_router(admin_router)
app.include_router(reports_router)

Instrumentator().instrument(app)


# P0-09: metrics are authenticated, not public. (Instrumentator's
# default expose() mounts /metrics with no auth.)
@app.get("/metrics", dependencies=[Depends(require_api_key)], include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
