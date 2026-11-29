import json
from datetime import UTC, datetime
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditRecord, Complaint, Notification, StatusHistory, User

STAFF = (
    "department_officer",
    "department_manager",
    "government_administrator",
    "super_administrator",
)
MANAGERS = STAFF[1:]
DEPARTMENT_ROLES = STAFF[:2]
TERMINAL = ("RESOLVED", "CLOSED", "REJECTED", "MERGED")
TRANSITIONS = {
    "SUBMITTED": {"UNDER REVIEW", "ASSIGNED", "REJECTED"},
    "UNDER REVIEW": {"VERIFIED", "ASSIGNED", "REJECTED"},
    "VERIFIED": {"ASSIGNED"},
    "ASSIGNED": {"IN PROGRESS", "UNDER REVIEW"},
    "IN PROGRESS": {"RESOLVED", "UNDER REVIEW"},
    "RESOLVED": {"CLOSED"},
    "REOPENED": {"UNDER REVIEW", "ASSIGNED", "IN PROGRESS"},
}


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def scoped(user: User):
    query = select(Complaint)
    if user.role == "citizen":
        return query.where(Complaint.citizen_id == user.id)
    if user.role in DEPARTMENT_ROLES:
        if not user.department_id:
            raise HTTPException(403, "Department assignment required")
        return query.where(Complaint.department_id == user.department_id)
    if user.role not in STAFF:
        raise HTTPException(403, "Unknown role")
    return query


def get_case(db: Session, user: User, cid: str, lock: bool = False) -> Complaint:
    query = scoped(user).where((Complaint.id == cid) | (Complaint.tracking_id == cid))
    case = db.scalar(query.with_for_update() if lock else query)
    if case is None:
        raise HTTPException(404, "Complaint not found")
    return case


def digest(cid: str, seq: int, prev: str, event: str, payload: str) -> str:
    return sha256(
        json.dumps(
            [cid, seq, prev, event, payload], ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def record_event(
    db: Session,
    case: Complaint,
    actor: str | None,
    event: str,
    note: str,
    at: datetime | None = None,
) -> None:
    stamp = at or datetime.now(UTC)
    db.add(
        StatusHistory(
            complaint_id=case.id,
            actor_id=actor,
            status=case.status,
            note=note,
            created_at=stamp,
        )
    )
    previous = db.scalar(
        select(AuditRecord)
        .where(AuditRecord.complaint_id == case.id, AuditRecord.sequence.is_not(None))
        .order_by(AuditRecord.sequence.desc())
        .limit(1)
    )
    seq = (previous.sequence or 0) + 1 if previous else 1
    prev = previous.event_hash if previous else "0" * 64
    payload = json.dumps(
        {
            "actor": actor,
            "time": utc(stamp).isoformat(),
            "status": case.status,
            "note": note,
            "department": case.department_id,
            "officer": case.officer_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    db.add(
        AuditRecord(
            complaint_id=case.id,
            sequence=seq,
            prev_hash=prev,
            event_type=event,
            payload=payload,
            event_hash=digest(case.id, seq, prev, event, payload),
            status="LOCAL",
            created_at=stamp,
        )
    )
    db.add(
        Notification(
            user_id=case.citizen_id,
            title=event.replace("_", " ").title(),
            message=f"{case.tracking_id}: {note}",
        )
    )


def transition(case: Complaint, target: str) -> None:
    if target not in TRANSITIONS.get(case.status, set()):
        raise HTTPException(409, f"Cannot change {case.status} to {target}")
    case.status = target
    if target == "RESOLVED":
        case.resolved_at = datetime.now(UTC)


def verify_chain(db: Session, cid: str) -> dict:
    rows = db.scalars(
        select(AuditRecord)
        .where(AuditRecord.complaint_id == cid)
        .order_by(AuditRecord.sequence)
    ).all()
    prev = "0" * 64
    seq = 0
    legacy = 0
    for row in rows:
        if row.sequence is None:
            legacy += 1
            continue
        seq += 1
        if (
            row.sequence != seq
            or row.prev_hash != prev
            or row.payload is None
            or row.event_hash != digest(cid, seq, prev, row.event_type, row.payload)
        ):
            return {
                "valid": False,
                "checked": seq,
                "first_broken": row.id,
                "legacy": legacy,
            }
        prev = row.event_hash
    return {
        "valid": bool(seq) and not legacy,
        "checked": seq,
        "first_broken": None,
        "legacy": legacy,
    }
