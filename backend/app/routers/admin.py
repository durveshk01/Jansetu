import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case as sql_case
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, aliased

from ..models import (
    AuditRecord,
    Complaint,
    Department,
    InternalComment,
    RateWindow,
    User,
)
from ..schemas import AssignIn
from ..security import get_db, roles
from ..services.ai import CATEGORIES
from ..services.complaints import serialize
from ..services.delivery import deliver, notify
from ..services.escalation import escalate
from ..services.workflow import (
    DEPARTMENT_ROLES,
    MANAGERS,
    STAFF,
    TERMINAL,
    get_case,
    record_event,
    scoped,
    transition,
    utc,
)
from ..settings import settings

router = APIRouter()


class CommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ClassificationIn(BaseModel):
    category: str
    priority: str = Field(pattern="^(Low|Medium|High|Critical)$")
    reason: str = Field(min_length=1, max_length=1000)


class MergeIn(BaseModel):
    target_id: str


@router.get("/api/departments")
def departments(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return [
        {"id": d.id, "name": d.name, "description": d.description}
        for d in db.scalars(
            select(Department).order_by(Department.name).offset(offset).limit(limit)
        )
    ]


@router.get("/api/admin/officers")
def officers(
    department_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    if user.role in DEPARTMENT_ROLES and department_id != user.department_id:
        raise HTTPException(403, "Outside department")
    rows = db.scalars(
        select(User)
        .where(
            User.role == "department_officer",
            User.department_id == department_id,
            User.verification_account == user.verification_account,
            User.disabled.is_(False),
        )
        .order_by(User.name, User.id)
        .offset(offset)
        .limit(limit)
    )
    return [{"id": u.id, "name": u.name} for u in rows]


@router.post("/api/admin/complaints/{cid}/assign")
def assign(
    cid: str,
    data: AssignIn,
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    did = data.department_id or case.department_id
    if not did or not db.get(Department, did):
        raise HTTPException(422, "Choose an existing department")
    if user.role in DEPARTMENT_ROLES and did != user.department_id:
        raise HTTPException(403, "Outside department")
    if user.role == "department_officer" and data.officer_id != user.id:
        raise HTTPException(403, "Officers can only assign a request to themselves")
    if data.officer_id:
        officer = db.get(User, data.officer_id)
        if (
            not officer
            or officer.role != "department_officer"
            or officer.department_id != did
            or officer.disabled
            or officer.verification_account != user.verification_account
        ):
            raise HTTPException(422, "Choose an officer from this department")
    if user.role == "department_officer" and case.officer_id not in (None, user.id):
        raise HTTPException(403, "A supervisor must reassign this complaint")
    if case.status in TERMINAL:
        raise HTTPException(409, "A terminal complaint cannot be assigned")
    if case.status in {"ASSIGNED", "IN PROGRESS", "AWAITING INFORMATION"} and (
        case.department_id,
        case.officer_id,
    ) == (did, data.officer_id):
        return serialize(case, db)
    if case.status not in {"ASSIGNED", "IN PROGRESS", "AWAITING INFORMATION"}:
        transition(case, "ASSIGNED")
    case.department_id, case.officer_id = did, data.officer_id
    record_event(
        db, case, user.id, "ASSIGNED", data.note or "Department assignment updated."
    )
    if case.officer_id:
        notify(
            db,
            case.officer_id,
            "Complaint assigned",
            f"{case.tracking_id} was assigned to you.",
            "ASSIGNED",
            datetime.now(UTC),
        )
    db.commit()
    return serialize(case, db)


@router.post("/api/admin/complaints/{cid}/classification")
def review_classification(
    cid: str,
    data: ClassificationIn,
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if case.status in TERMINAL:
        raise HTTPException(409, "Classification is closed")
    if (
        data.category not in {*CATEGORIES, "Other civic problems"}
        or not data.reason.strip()
    ):
        raise HTTPException(422, "Provide a supported category and review reason")
    previous = f"{case.category} / {case.priority}"
    case.category, case.priority, case.priority_reason = (
        data.category,
        data.priority,
        data.reason.strip(),
    )
    record_event(
        db,
        case,
        user.id,
        "CLASSIFICATION_REVIEWED",
        f"{previous} → {case.category} / {case.priority}. {case.priority_reason}",
    )
    db.commit()
    return serialize(case, db)


@router.post("/api/admin/complaints/{cid}/merge")
def merge(
    cid: str,
    data: MergeIn,
    user: User = Depends(roles(*MANAGERS)),
    db: Session = Depends(get_db),
):
    # Lock both rows in stable order to serialize opposing merge requests.
    identifiers = sorted({cid, data.target_id})
    locked = {key: get_case(db, user, key, True) for key in identifiers}
    case, target = locked[cid], locked[data.target_id]
    if (
        case.id == target.id
        or case.status in TERMINAL
        or target.status in TERMINAL
        or db.scalar(
            select(Complaint.id).where(Complaint.merged_into_id == case.id).limit(1)
        )
    ):
        raise HTTPException(
            409, "Choose two distinct active complaints without nested merges"
        )
    case.merged_into_id, case.status = target.id, "MERGED"
    case.paused_at = None
    record_event(
        db,
        case,
        user.id,
        "MERGED",
        "Department linked this duplicate to an active complaint.",
    )
    db.commit()
    return serialize(case, db)


@router.post("/api/admin/complaints/{cid}/comments")
def comment(
    cid: str,
    data: CommentIn,
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    row = InternalComment(complaint_id=case.id, author_id=user.id, text=data.text)
    db.add(row)
    db.flush()
    record_event(
        db,
        case,
        user.id,
        "INTERNAL_COMMENT",
        "Staff note recorded.",
        public=False,
        reference=row.id,
    )
    db.commit()
    return {"saved": True}


@router.get("/api/admin/complaints/{cid}/comments")
def comments(
    cid: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    rows = db.scalars(
        select(InternalComment)
        .where(InternalComment.complaint_id == case.id)
        .order_by(InternalComment.created_at.desc(), InternalComment.id)
        .offset(offset)
        .limit(limit)
    )
    return [{"id": r.id, "text": r.text, "created_at": utc(r.created_at)} for r in rows]


@router.get("/api/admin/escalations")
def escalation_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Complaint.id, Complaint.tracking_id, AuditRecord.created_at)
        .join(AuditRecord, AuditRecord.complaint_id == Complaint.id)
        .where(
            AuditRecord.event_type == "SLA_ESCALATED",
            Complaint.id.in_(scoped(user).with_only_columns(Complaint.id)),
        )
        .order_by(AuditRecord.created_at.desc(), AuditRecord.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {"id": cid, "tracking_id": tid, "created_at": utc(stamp)}
        for cid, tid, stamp in rows
    ]


@router.post("/api/admin/complaints/{cid}/escalate")
def manual_escalation(
    cid: str, user: User = Depends(roles(*STAFF)), db: Session = Depends(get_db)
):
    case = get_case(db, user, cid, True)
    if case.escalated_at:
        return serialize(case, db)
    if not escalate(db, datetime.now(UTC), cid=case.id, actor=user.id):
        raise HTTPException(409, "Only active overdue complaints can be escalated")
    return serialize(case, db)


@router.post("/api/admin/escalations")
def run_escalations(authorization: str = Header(""), db: Session = Depends(get_db)):
    token = settings().escalation_token
    if not token or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + token.get_secret_value()).encode()
    ):
        raise HTTPException(403, "Scheduler credential required")
    now = datetime.now(UTC)
    db.execute(
        delete(RateWindow).where(RateWindow.minute < int(now.timestamp() // 60) - 1440)
    )
    return {"escalated": escalate(db, now), "email": deliver(db)}


@router.get("/api/admin/dashboard")
def dashboard(user: User = Depends(roles(*STAFF)), db: Session = Depends(get_db)):
    c = aliased(Complaint, scoped(user).subquery())
    pending = c.status.not_in(TERMINAL)
    rows = db.execute(
        select(
            c.category,
            func.count(c.id),
            func.count(sql_case((pending, 1))),
            func.count(sql_case((c.status.in_(("RESOLVED", "CLOSED")), 1))),
            func.count(
                sql_case(
                    (
                        pending
                        & c.paused_at.is_(None)
                        & (c.deadline < datetime.now(UTC)),
                        1,
                    )
                )
            ),
        ).group_by(c.category)
    )
    stats = {"total": 0, "pending": 0, "resolved": 0, "overdue": 0}
    categories = {}
    for category, total, active, done, overdue in rows:
        categories[category] = total
        for key, amount in zip(stats, (total, active, done, overdue), strict=True):
            stats[key] += amount
    return {**stats, "by_category": categories}


@router.get("/api/admin/officer-performance")
def officer_performance(
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    cases = scoped(user).subquery()
    active = cases.c.status.not_in(TERMINAL)
    late = active & cases.c.paused_at.is_(None) & (cases.c.deadline < datetime.now(UTC))
    counts = db.execute(
        select(
            User.id,
            User.name,
            func.count(cases.c.id),
            func.count(sql_case((active, 1))),
            func.count(sql_case((cases.c.status.in_(("RESOLVED", "CLOSED")), 1))),
            func.count(sql_case((late, 1))),
        )
        .join(cases, cases.c.officer_id == User.id)
        .group_by(User.id, User.name)
        .order_by(User.name, User.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            dict(
                zip(
                    ("id", "name", "assigned", "pending", "resolved", "overdue"),
                    row,
                    strict=True,
                )
            )
            for row in counts[:limit]
        ],
        "has_more": len(counts) > limit,
    }


@router.get("/api/citizens/dashboard")
def citizen_dashboard(
    user: User = Depends(roles("citizen")), db: Session = Depends(get_db)
):
    return dashboard(user, db)
