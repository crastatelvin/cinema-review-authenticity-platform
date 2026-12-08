from celery import Celery

from app.core.config import settings
from app.services.analysis_service import run_job

celery_app = Celery(
    "cinema_review",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

# Job semantics (P1-38, plan §11.4): late ack + reject-on-lost so a dead
# worker redelivers instead of losing the run; visibility timeout above
# the slowest stage; named queue for interactive runs.
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_transport_options={"visibility_timeout": 3600},
    task_default_queue="celery",
    beat_schedule={
        "check-monitors": {
            "task": "app.tasks.celery_app.check_monitors",
            "schedule": 300.0,
        }
    },
)


@celery_app.task
def check_monitors() -> list[int]:
    from app.db.session import SessionLocal
    from app.services.monitors import run_due_monitors

    with SessionLocal() as db:
        return run_due_monitors(db)

_TRANSIENT_MARKERS = ("connection", "timeout", "timed out", "redis", "operationalerror", "temporarily")


def is_transient_error(message: str) -> bool:
    lowered = (message or "").lower()
    return any(marker in lowered for marker in _TRANSIENT_MARKERS)


@celery_app.task
def health_ping() -> str:
    return "ok"


@celery_app.task
def run_analysis_job(job_id: int) -> str:
    run_job(job_id)
    return f"processed:{job_id}"


@celery_app.task(bind=True, max_retries=4)
def deliver_webhook(self, delivery_id: int) -> str:
    import asyncio

    from app.db.models import WebhookDelivery
    from app.db.session import SessionLocal
    from app.services.webhooks import MAX_ATTEMPTS, attempt_delivery

    with SessionLocal() as db:
        delivery = db.get(WebhookDelivery, delivery_id)
        if delivery is None:
            return "missing"
        delivered = asyncio.run(attempt_delivery(db, delivery))
        if delivered:
            return "delivered"
        if delivery.attempts < MAX_ATTEMPTS:
            raise self.retry(countdown=min(900, 60 * (2 ** (delivery.attempts - 1))))
        return "failed"


@celery_app.task(bind=True, max_retries=3)
def process_v2_run(self, run_id: int) -> str:
    # Imported here to avoid a cycle: run_execution imports models/session.
    from app.services.run_execution import execute_run, get_run_error

    result = execute_run(run_id)
    if result == "failed" and is_transient_error(get_run_error(run_id) or ""):
        # Transient infra failure: retry with exponential backoff; after
        # max_retries the task fails and the run row stays `failed`
        # (the DLQ-equivalent record — see plan §11.4).
        raise self.retry(countdown=min(60, 5 * (2 ** self.request.retries)))
    return result
