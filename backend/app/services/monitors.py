"""Monitor scheduling + alerting (P3-06)."""

from __future__ import annotations

from datetime import datetime, timezone

from croniter import croniter

from app.db.models import Monitor, Run


def _now() -> datetime:
    return datetime.now(timezone.utc)


def next_run_at(schedule_cron: str, after: datetime | None = None) -> datetime:
    after = after or _now()
    return croniter(schedule_cron, after).get_next(datetime)


def create_monitor(db, *, org_id: int, user_id: int | None, query: str, schedule_cron: str, webhook_endpoint_id: int | None = None, email_recipients: list[str] | None = None, alert_threshold: float | None = None, title_id: int | None = None) -> Monitor:
    # Validate cron eagerly so bad schedules fail at creation time.
    next_run_at(schedule_cron)
    row = Monitor(
        org_id=org_id,
        user_id=user_id,
        title_id=title_id,
        query=query,
        schedule_cron=schedule_cron,
        webhook_endpoint_id=webhook_endpoint_id,
        email_recipients=email_recipients or [],
        alert_threshold=alert_threshold,
        active=True,
        next_run_at=next_run_at(schedule_cron),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def run_due_monitors(db, now: datetime | None = None, dispatch=None) -> list[int]:
    """Create runs for due monitors. ``dispatch(run_id)`` enqueues work."""
    now = now or _now()
    due = (
        db.query(Monitor)
        .filter(Monitor.active.is_(True), Monitor.next_run_at.isnot(None), Monitor.next_run_at <= now)
        .all()
    )
    if dispatch is None:
        from app.tasks.celery_app import process_v2_run

        dispatch = lambda run_id: process_v2_run.apply_async((run_id,), queue="interactive")  # noqa: E731
    run_ids: list[int] = []
    for monitor in due:
        run = Run(
            org_id=monitor.org_id,
            title_id=monitor.title_id,
            input_type="url" if monitor.query.startswith("http") else "name",
            input_value=monitor.query,
            status="queued",
            seed=42,
            stats={"monitor_id": monitor.id},
        )
        db.add(run)
        db.flush()
        monitor.last_run_id = run.id
        monitor.last_checked_at = now
        monitor.next_run_at = next_run_at(monitor.schedule_cron, after=now)
        db.commit()
        dispatch(run.id)
        run_ids.append(run.id)
    return run_ids


def maybe_alert(db, run: Run) -> dict:
    """Fire webhook/email alerts when a monitor-triggered run crosses threshold."""
    stats = run.stats or {}
    monitor_id = stats.get("monitor_id")
    if not monitor_id:
        return {"alerted": False, "reason": "not_monitor_triggered"}
    monitor = db.get(Monitor, monitor_id)
    if monitor is None or not monitor.active:
        return {"alerted": False, "reason": "monitor_inactive"}
    aggregation = stats.get("aggregation") or {}
    risk = aggregation.get("risk_overall")
    threshold = monitor.alert_threshold
    if risk is None or (threshold is not None and float(risk) < float(threshold)):
        return {"alerted": False, "reason": "below_threshold", "risk": risk}

    from app.services.notifications import monitor_alert_body, send_email, unsubscribe_token
    from app.services.webhooks import dispatch_event, enqueue_event

    payload = {
        "monitor_id": monitor.id,
        "run_id": run.id,
        "query": monitor.query,
        "risk_overall": risk,
        "threshold": threshold,
    }
    dispatch_event(db, monitor.org_id, "monitor.alert", payload)
    subject, body = monitor_alert_body(monitor.query, run.id, risk, threshold)
    for recipient in monitor.email_recipients or []:
        token = unsubscribe_token(recipient)
        send_email(
            db,
            recipient,
            subject,
            body + f"Unsubscribe: /api/v1/notifications/unsubscribe?email={recipient}&token={token}\n",
            monitor_id=monitor.id,
        )
    return {"alerted": True, "risk": risk}
