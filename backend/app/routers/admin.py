import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Complaint, Department, InternalComment, User
from ..schemas import AssignIn
from ..security import get_db, roles
from ..services.complaints import serialize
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
        .where(User.role == "department_officer", User.department_id == department_id)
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
        ):
            raise HTTPException(422, "Choose an officer from this department")
    if case.status != "ASSIGNED":
        transition(case, "ASSIGNED")
    case.department_id, case.officer_id = did, data.officer_id
    record_event(
        db, case, user.id, "ASSIGNED", data.note or "Department assignment updated."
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
    case = get_case(db, user, cid)
    db.add(InternalComment(complaint_id=case.id, author_id=user.id, text=data.text))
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


@router.post("/api/admin/escalations")
def run_escalations(authorization: str = Header(""), db: Session = Depends(get_db)):
    token = settings().escalation_token
    if not token or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + token.get_secret_value()).encode()
    ):
        raise HTTPException(403, "Scheduler credential required")
    return {"escalated": escalate(db, datetime.now(UTC))}


@router.get("/api/admin/dashboard")
def dashboard(user: User = Depends(roles(*STAFF)), db: Session = Depends(get_db)):
    from collections import Counter

    counts: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    now = datetime.now(UTC)
    for c in db.scalars(scoped(user).execution_options(yield_per=200)):
        counts["total"] += 1
        counts["resolved"] += int(c.status in ("RESOLVED", "CLOSED"))
        counts["pending"] += int(c.status not in TERMINAL)
        counts["overdue"] += int(
            bool(c.status not in TERMINAL and c.deadline and utc(c.deadline) < now)
        )
        categories[c.category] += 1
    return {
        **{k: counts[k] for k in ("total", "pending", "overdue", "resolved")},
        "by_category": dict(categories),
    }


@router.get("/api/citizens/dashboard")
def citizen_dashboard(
    user: User = Depends(roles("citizen")), db: Session = Depends(get_db)
):
    return dashboard(user, db)
