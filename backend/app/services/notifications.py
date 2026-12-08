"""Email notifications (P3-17): SMTP in prod, outbox file in dev, suppressions."""

from __future__ import annotations

import hashlib
import hmac
import smtplib
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings
from app.db.models import EmailDelivery, EmailSuppression


def unsubscribe_token(email: str) -> str:
    return hmac.new(settings.cursor_signing_key.encode(), email.lower().encode(), hashlib.sha256).hexdigest()[:32]


def verify_unsubscribe(email: str, token: str) -> bool:
    return hmac.compare_digest(unsubscribe_token(email), token or "")


def is_suppressed(db, email: str) -> bool:
    return (
        db.query(EmailSuppression)
        .filter(EmailSuppression.email == email.lower())
        .one_or_none()
        is not None
    )


def add_suppression(db, email: str, reason: str = "unsubscribe") -> None:
    email = email.lower()
    if is_suppressed(db, email):
        return
    db.add(EmailSuppression(email=email, reason=reason))
    db.commit()


def send_email(db, recipient: str, subject: str, body: str, monitor_id: int | None = None) -> EmailDelivery:
    recipient = recipient.strip().lower()
    row = EmailDelivery(
        monitor_id=monitor_id,
        recipient=recipient,
        subject=subject[:256],
        body_preview=body[:500],
        status="pending",
    )
    db.add(row)
    db.commit()
    if is_suppressed(db, recipient):
        row.status = "suppressed"
        db.commit()
        return row
    try:
        if settings.smtp_host:
            message = EmailMessage()
            message["From"] = settings.smtp_from
            message["To"] = recipient
            message["Subject"] = subject
            message.set_content(body)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
                if settings.smtp_username:
                    smtp.starttls()
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
        elif settings.email_outbox_path:
            path = Path(settings.email_outbox_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(f"TO:{recipient}\tSUBJECT:{subject}\n{body}\n---\n")
        row.status = "delivered"
    except Exception as exc:
        row.status = "failed"
        row.error = f"{type(exc).__name__}: {exc}"
    db.commit()
    db.refresh(row)
    return row


def monitor_alert_body(query: str, run_id: int, risk, threshold) -> tuple[str, str]:
    subject = f"Cineverity monitor alert: {query}"
    body = (
        f"Monitored title '{query}' (run {run_id}) reached risk {risk} "
        f"(threshold {threshold}).\n"
        "This is an automated alert from Cineverity monitors.\n"
    )
    return subject, body
