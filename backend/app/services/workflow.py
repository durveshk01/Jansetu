import json
from datetime import UTC, datetime
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from ..models import AuditRecord, Complaint, StatusHistory, User
from .delivery import notify, review_recipients
from .sla import deadline_after, remaining_time, utc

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
    "SUBMITTED": {"RECEIVED", "UNDER REVIEW", "ASSIGNED", "REJECTED"},
    "RECEIVED": {"UNDER REVIEW", "ASSIGNED", "REJECTED"},
    "UNDER REVIEW": {"VERIFIED", "ASSIGNED", "AWAITING INFORMATION", "REJECTED"},
    "VERIFIED": {"ASSIGNED"},
    "ASSIGNED": {"IN PROGRESS", "UNDER REVIEW"},
    "IN PROGRESS": {"RESOLVED", "UNDER REVIEW", "AWAITING INFORMATION"},
    "AWAITING INFORMATION": {"UNDER REVIEW", "IN PROGRESS"},
    "RESOLVED": {"CLOSED"},
    "REOPENED": {"UNDER REVIEW", "ASSIGNED", "IN PROGRESS"},
}


def reporting_cases(verification: bool = False):
    return select(Complaint).where(
        Complaint.citizen_id.in_(
            select(User.id).where(User.verification_account == verification)
        )
    )


def scoped(user: User):
    query = select(Complaint)
    if user.role == "citizen":
        return query.where(Complaint.citizen_id == user.id)
    query = reporting_cases(user.verification_account)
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
    *,
    public: bool = True,
    reference: str | None = None,
) -> None:
    stamp = at or datetime.now(UTC)
    old_status = inspect(case).attrs.status.history.deleted
    before = (
        old_status[0]
        if old_status
        else (None if event == "COMPLAINT_REGISTERED" else case.status)
    )
    case.version += 1
    db.flush()
    if public:
        db.add(
            StatusHistory(
                complaint_id=case.id,
                actor_id=actor,
                status=case.status,
                previous_status=before,
                event_type=event,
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
            "previous_status": before,
            "reference": reference,
            "deadline": utc(case.deadline).isoformat() if case.deadline else None,
            "paused_at": utc(case.paused_at).isoformat() if case.paused_at else None,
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
    if public:
        notify(
            db,
            case.citizen_id,
            event.replace("_", " ").title(),
            f"{case.tracking_id}: {note}",
            event,
            stamp,
        )
        if actor == case.citizen_id and event in {"PUBLIC_UPDATE", "REOPENED"}:
            title = "Citizen replied" if event == "PUBLIC_UPDATE" else "Reopened"
            for recipient in review_recipients(db, case, prefer_assignee=True):
                notify(
                    db, recipient, title, f"{case.tracking_id}: {note}", event, stamp
                )


def transition(case: Complaint, target: str, at: datetime | None = None) -> None:
    if target not in TRANSITIONS.get(case.status, set()):
        raise HTTPException(409, f"Cannot change {case.status} to {target}")
    stamp = at or datetime.now(UTC)
    if target == "AWAITING INFORMATION":
        case.paused_at = stamp
    elif case.paused_at:
        if case.deadline:
            case.deadline = deadline_after(
                stamp, remaining_time(case.paused_at, case.deadline)
            )
        case.paused_at = None
    case.status = target
    if target == "RESOLVED":
        case.resolved_at = stamp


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
