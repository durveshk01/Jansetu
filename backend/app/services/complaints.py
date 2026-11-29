from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, Department, StatusHistory
from .workflow import TERMINAL, utc


def serialize(
    c: Complaint,
    db: Session,
    detail: bool = True,
    timeline_limit: int = 50,
    timeline_offset: int = 0,
) -> dict:
    department = db.get(Department, c.department_id) if c.department_id else None
    result = {
        key: getattr(c, key)
        for key in (
            "id",
            "tracking_id",
            "title",
            "description",
            "category",
            "priority",
            "priority_reason",
            "status",
            "department_id",
            "officer_id",
            "location_text",
            "latitude",
            "longitude",
            "merged_into_id",
        )
    }
    result.update(
        department=department.name if department else None,
        created_at=utc(c.created_at),
        deadline=utc(c.deadline) if c.deadline else None,
        overdue=bool(
            c.deadline
            and utc(c.deadline) < datetime.now(UTC)
            and c.status not in TERMINAL
        ),
        escalated=bool(c.escalated_at),
    )
    if detail:
        rows = db.scalars(
            select(StatusHistory)
            .where(StatusHistory.complaint_id == c.id)
            .order_by(StatusHistory.created_at.desc(), StatusHistory.id.desc())
            .offset(timeline_offset)
            .limit(timeline_limit + 1)
        ).all()
        result["timeline_has_older"] = len(rows) > timeline_limit
        result["timeline"] = [
            {"status": h.status, "note": h.note, "created_at": utc(h.created_at)}
            for h in reversed(rows[:timeline_limit])
        ]
    return result
