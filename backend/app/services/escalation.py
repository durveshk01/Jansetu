from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, Notification, User
from .workflow import TERMINAL, record_event


def escalate(db: Session, at: datetime, limit: int = 100) -> int:
    due = (
        select(Complaint)
        .where(
            Complaint.deadline < at,
            Complaint.escalated_at.is_(None),
            Complaint.status.not_in(TERMINAL),
        )
        .order_by(Complaint.deadline, Complaint.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    cases = list(db.scalars(due))
    for case in cases:
        case.escalated_at = at
        record_event(
            db,
            case,
            None,
            "SLA_ESCALATED",
            "The service deadline passed. Escalated for department review.",
            at,
        )
        managers = (
            db.scalars(
                select(User.id).where(
                    User.role == "department_manager",
                    User.department_id == case.department_id,
                )
            ).all()
            if case.department_id
            else []
        )
        recipients = (
            managers
            or db.scalars(
                select(User.id).where(
                    User.role.in_(("government_administrator", "super_administrator"))
                )
            ).all()
        )
        for recipient in recipients:
            db.add(
                Notification(
                    user_id=recipient,
                    title="Overdue complaint escalated",
                    message=f"{case.tracking_id} requires service review.",
                )
            )
    db.commit()
    return len(cases)
