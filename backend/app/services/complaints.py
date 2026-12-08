from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, Department, StatusHistory
from .workflow import TERMINAL, TRANSITIONS, utc


def serialize(
    c: Complaint,
    db: Session,
    detail: bool = True,
    timeline_limit: int = 50,
    timeline_offset: int = 0,
    department_names: dict[str, str] | None = None,
) -> dict:
    department = None
    if c.department_id:
        if department_names is not None:
            department = department_names.get(c.department_id)
        else:
            department = db.scalar(
                select(Department.name).where(Department.id == c.department_id)
            )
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
            "district",
            "locality",
            "latitude",
            "longitude",
            "merged_into_id",
        )
    }
    result.update(
        department=department,
        created_at=utc(c.created_at),
        deadline=utc(c.deadline) if c.deadline else None,
        overdue=bool(
            c.deadline
            and utc(c.deadline) < datetime.now(UTC)
            and not c.paused_at
            and c.status not in TERMINAL
        ),
        escalated=bool(c.escalated_at),
        sla_paused=bool(c.paused_at),
    )
    if detail:
        result["recommendation"] = c.recommendation
        result["next_statuses"] = sorted(
            TRANSITIONS.get(c.status, set()) - {"ASSIGNED"}
        )
        rows = db.scalars(
            select(StatusHistory)
            .where(StatusHistory.complaint_id == c.id)
            .order_by(StatusHistory.created_at.desc(), StatusHistory.id.desc())
            .offset(timeline_offset)
            .limit(timeline_limit + 1)
        ).all()
        result["timeline_has_older"] = len(rows) > timeline_limit
        result["timeline"] = [
            {
                "status": h.status,
                "previous_status": h.previous_status,
                "event_type": h.event_type,
                "note": h.note,
                "created_at": utc(h.created_at),
            }
            for h in reversed(rows[:timeline_limit])
        ]
    return result
