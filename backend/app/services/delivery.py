"""Persistent in-app notices and optional Resend delivery with provider idempotency."""

import json
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, Notification, User
from ..settings import settings
from .sla import utc


def review_recipients(db: Session, case: Complaint, *, prefer_assignee: bool = False):
    owner = db.get(User, case.citizen_id)
    scope = select(User.id).where(
        User.verification_account == bool(owner and owner.verification_account),
        User.disabled.is_(False),
    )
    if case.department_id:
        department = scope.where(User.department_id == case.department_id)
        if prefer_assignee and case.officer_id:
            assignee = db.scalar(
                department.where(
                    User.id == case.officer_id, User.role == "department_officer"
                )
            )
            if assignee:
                return [assignee]
        managers = db.scalars(department.where(User.role == "department_manager")).all()
        if managers:
            return managers
    return db.scalars(
        scope.where(User.role.in_(("government_administrator", "super_administrator")))
    ).all()


def notify(
    db: Session, recipient: str, title: str, message: str, event: str, at: datetime
) -> None:
    user = db.get(User, recipient)
    cfg = settings()
    queued = bool(
        user
        and not user.disabled
        and user.email_verified
        and user.email_updates
        and cfg.email_enabled
    )
    db.add(
        Notification(
            user_id=recipient,
            title=title,
            message=message,
            event_type=event,
            created_at=at,
            email_status="queued" if queued else "disabled",
            email_next_attempt=at if queued else None,
        )
    )


def provider_email(recipient: str, subject: str, message: str, key: str) -> str:
    cfg = settings()
    if not cfg.resend_api_key or not cfg.notification_from:
        raise ValueError("Email is unconfigured")
    body = {
        "from": cfg.notification_from,
        "to": [recipient],
        "subject": subject,
        "text": message,
    }
    request = Request(
        "https://api.resend.com/emails",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + cfg.resend_api_key.get_secret_value(),
            "Content-Type": "application/json",
            "Idempotency-Key": key,
        },
    )
    with urlopen(request, timeout=5) as response:
        value = json.load(response).get("id")
    if not isinstance(value, str) or not 1 <= len(value) <= 120:
        raise ValueError("Missing provider receipt")
    return value


def send_email(notification: Notification, recipient: str) -> str:
    return provider_email(
        recipient,
        "JanSetu account update",
        "There is an update in your JanSetu notification centre. Sign in to view the details.",
        notification.id,
    )


def deliver(db: Session, at: datetime | None = None, limit: int = 8) -> dict[str, int]:
    stamp = at or datetime.now(UTC)
    counts: dict[str, int] = {}
    for _ in range(limit):
        row = db.scalar(
            select(Notification)
            .where(
                Notification.email_status == "queued",
                Notification.email_next_attempt <= stamp,
            )
            .order_by(Notification.email_next_attempt, Notification.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            break
        if row.email_first_attempt is None:
            row.email_first_attempt = stamp
            db.commit()
            row = db.scalar(
                select(Notification)
                .where(
                    Notification.id == row.id,
                    Notification.email_status == "queued",
                    Notification.email_next_attempt <= stamp,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None:
                continue
        owner = db.get(User, row.user_id)
        if (
            not owner
            or owner.disabled
            or not owner.email_verified
            or not owner.email_updates
            or not settings().email_enabled
        ):
            row.email_status = "disabled"
        elif row.email_first_attempt and stamp - utc(
            row.email_first_attempt
        ) >= timedelta(hours=23):
            row.email_status = "unconfirmed"
        else:
            row.email_attempts += 1
            try:
                row.email_provider_id = send_email(row, owner.email)
                row.email_status = "accepted"
            except (OSError, ValueError) as exc:
                if (
                    isinstance(exc, HTTPError)
                    and 400 <= exc.code < 500
                    and exc.code not in (408, 409, 429)
                ):
                    row.email_status = "failed"
                elif row.email_attempts >= 8:
                    row.email_status = "unconfirmed"
                else:
                    row.email_next_attempt = stamp + timedelta(
                        minutes=2**row.email_attempts
                    )
        counts[row.email_status] = counts.get(row.email_status, 0) + 1
        db.commit()
    return counts
