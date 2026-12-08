from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, User
from .delivery import notify, review_recipients
from .workflow import TERMINAL, record_event


def escalate(
    db: Session,
    at: datetime,
    limit: int = 100,
    *,
    cid: str | None = None,
    actor: str | None = None,
) -> int:
    due = (
        select(Complaint)
        .where(
            Complaint.deadline < at,
            Complaint.paused_at.is_(None),
            Complaint.escalated_at.is_(None),
            Complaint.status.not_in(TERMINAL),
            Complaint.citizen_id.not_in(
                select(User.id).where(
                    User.verification_account.is_(True), User.disabled.is_(True)
                )
            ),
        )
        .order_by(Complaint.deadline, Complaint.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    if cid:
        due = due.where(Complaint.id == cid)
    cases = list(db.scalars(due))
    for case in cases:
        case.escalated_at = at
        record_event(
            db,
            case,
            actor,
            "SLA_ESCALATED",
            "The service deadline passed. Escalated for department review.",
            at,
        )
        for recipient in review_recipients(db, case):
            notify(
                db,
                recipient,
                "Overdue complaint escalated",
                f"{case.tracking_id} requires service review.",
                "SLA_ESCALATED",
                at,
            )
    db.commit()
    return len(cases)
