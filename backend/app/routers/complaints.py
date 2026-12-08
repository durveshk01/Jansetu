import secrets
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Attachment, Complaint, Department, Feedback, User
from ..schemas import ComplaintIn, FeedbackIn, ReasonIn, StatusIn
from ..security import current_user, get_db, roles
from ..services.ai import CATEGORIES, classify, priority
from ..services.complaints import serialize
from ..services.evidence import checked_name, private_path, read_evidence
from ..services.sla import PRIORITY_HOURS, case_deadline
from ..services.workflow import STAFF, get_case, record_event, scoped, transition
from ..settings import settings

router = APIRouter(prefix="/api/complaints")


@router.post("")
def create(
    data: ComplaintIn,
    user: User = Depends(roles("citizen")),
    db: Session = Depends(get_db),
):
    key = str(data.submission_key) if data.submission_key else None
    fingerprint = sha256(
        data.model_dump_json(exclude={"submission_key"}).encode()
    ).hexdigest()

    def prior_submission():
        previous = db.scalar(scoped(user).where(Complaint.submission_key == key))
        if previous and previous.submission_hash != fingerprint:
            raise HTTPException(
                409, "Submission key already used for a different report"
            )
        return previous

    if key and (previous := prior_submission()):
        return serialize(previous, db)
    if data.category not in {*CATEGORIES, "Other civic problems"}:
        raise HTTPException(422, "Choose a supported complaint category")
    ai = classify(data.description, data.category)
    pr = priority(data.description, ai["category"], data.affected_people)
    dept = db.scalar(select(Department).where(Department.name == ai["department"]))
    case = Complaint(
        **data.model_dump(exclude={"category", "submission_key"}),
        submission_key=key,
        submission_hash=fingerprint if key else None,
        recommendation={**ai, **pr, "classification_reason": ai["reason"]},
        category=ai["category"],
        priority=pr["priority"],
        priority_reason=pr["reason"],
        department_id=dept.id if dept else None,
        citizen_id=user.id,
        tracking_id="JS-" + secrets.token_hex(6).upper(),
        deadline=case_deadline(
            datetime.now(UTC), ai["category"], ai["department"], pr["sla_hours"]
        ),
    )
    db.add(case)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if key and (previous := prior_submission()):
            return serialize(previous, db)
        raise
    record_event(
        db, case, user.id, "COMPLAINT_REGISTERED", "Complaint received for review."
    )
    db.commit()
    return serialize(case, db)


@router.get("")
def listing(
    status: str | None = None,
    category: str | None = None,
    search: str | None = Query(None, max_length=180),
    district: str | None = Query(None, max_length=100),
    locality: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = scoped(user)
    if status:
        query = query.where(Complaint.status == status)
    if category:
        query = query.where(Complaint.category == category)
    if district:
        query = query.where(Complaint.district == district)
    if locality:
        query = query.where(Complaint.locality == locality)
    if search:
        query = query.where(
            Complaint.title.icontains(search, autoescape=True)
            | Complaint.tracking_id.icontains(search, autoescape=True)
        )
    rows = db.scalars(
        query.order_by(Complaint.created_at.desc(), Complaint.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    department_ids = {c.department_id for c in rows[:limit] if c.department_id}
    names = (
        dict(
            db.execute(
                select(Department.id, Department.name).where(
                    Department.id.in_(department_ids)
                )
            )
            .tuples()
            .all()
        )
        if department_ids
        else {}
    )
    return {
        "items": [
            serialize(c, db, False, department_names=names) for c in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.get("/{cid}")
def detail(
    cid: str,
    timeline_limit: int = Query(50, ge=1, le=200),
    timeline_offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    result = serialize(
        case, db, timeline_limit=timeline_limit, timeline_offset=timeline_offset
    )
    feedback = db.get(Feedback, case.id)
    result["feedback"] = (
        {"rating": feedback.rating, "comment": feedback.comment} if feedback else None
    )
    return result


@router.post("/{cid}/update-status")
def update_status(
    cid: str,
    data: StatusIn,
    user: User = Depends(roles(*STAFF)),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if data.status == "ASSIGNED":
        raise HTTPException(409, "Choose a department using assignment")
    if user.role == "department_officer" and case.officer_id not in (None, user.id):
        raise HTTPException(403, "This complaint is assigned to a different officer")
    transition(case, data.status)
    if (
        data.status in {"REJECTED", "RESOLVED", "AWAITING INFORMATION"}
        and not data.note.strip()
    ):
        raise HTTPException(
            422,
            "Provide resolution details, a rejection reason, or the information requested",
        )
    record_event(db, case, user.id, "STATUS_UPDATED", data.note or case.status)
    db.commit()
    return serialize(case, db)


@router.post("/{cid}/updates")
def public_update(
    cid: str,
    data: ReasonIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if not data.reason.strip():
        raise HTTPException(422, "Enter an update")
    if user.role == "citizen":
        if case.status != "AWAITING INFORMATION":
            raise HTTPException(409, "No outstanding information request")
        transition(case, "UNDER REVIEW")
    record_event(db, case, user.id, "PUBLIC_UPDATE", data.reason)
    db.commit()
    return serialize(case, db)


@router.post("/{cid}/reopen")
def reopen(
    cid: str,
    data: ReasonIn,
    user: User = Depends(roles("citizen")),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if case.status not in {"RESOLVED", "CLOSED"}:
        raise HTTPException(409, "Only resolved or closed complaints can be reopened")
    if not data.reason:
        raise HTTPException(422, "Provide a reason to reopen this complaint")
    case.status = "REOPENED"
    case.resolved_at = case.escalated_at = None
    department = db.get(Department, case.department_id) if case.department_id else None
    hours = PRIORITY_HOURS.get(case.priority)
    if hours is None:  # Unrecognized priorities on older records.
        hours = priority(case.description, case.category, case.affected_people)[
            "sla_hours"
        ]
    case.deadline = case_deadline(
        datetime.now(UTC),
        case.category,
        department.name if department else "",
        hours,
    )
    record_event(db, case, user.id, "REOPENED", data.reason)
    db.commit()
    return serialize(case, db)


@router.post("/{cid}/feedback")
def feedback(
    cid: str,
    data: FeedbackIn,
    user: User = Depends(roles("citizen")),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if case.status not in {"RESOLVED", "CLOSED"}:
        raise HTTPException(409, "Feedback is available after resolution")
    existing = db.get(Feedback, case.id)
    if not existing or (existing.rating, existing.comment) != (
        data.rating,
        data.comment,
    ):
        db.merge(
            Feedback(complaint_id=case.id, rating=data.rating, comment=data.comment)
        )
        record_event(
            db,
            case,
            user.id,
            "FEEDBACK",
            f"Resolution rated {data.rating}/5.",
            public=False,
        )
    db.commit()
    return {"saved": True, **data.model_dump()}


@router.get("/{cid}/attachments")
def attachments(
    cid: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    rows = db.scalars(
        select(Attachment)
        .where(Attachment.complaint_id == case.id, Attachment.deleted_at.is_(None))
        .order_by(Attachment.created_at, Attachment.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": a.id,
            "filename": a.filename,
            "content_type": a.content_type,
            "sha256": a.sha256,
            "can_delete": a.uploader_id == user.id
            or user.role in ("government_administrator", "super_administrator"),
        }
        for a in rows
    ]


@router.post("/{cid}/attachments")
async def upload(
    cid: str,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    config = settings()
    limit = config.upload_limit_mb
    raw = await file.read(limit * 1024**2 + 1)
    if len(raw) > limit * 1024**2:
        raise HTTPException(413, "Attachment exceeds configured size limit")
    fid = str(uuid4())
    mime = file.content_type or ""
    name = checked_name(file.filename or "", mime, raw)
    checksum = sha256(raw).hexdigest()
    current = select(Attachment).where(
        Attachment.complaint_id == case.id, Attachment.deleted_at.is_(None)
    )
    existing = db.scalar(
        current.where(
            Attachment.uploader_id == user.id,
            Attachment.sha256 == checksum,
            Attachment.filename == name,
        )
    )
    if existing:
        return {
            "id": existing.id,
            "filename": name,
            "private": True,
            "bytes": len(raw),
            "sha256": checksum,
        }
    if (
        config.demo_enabled
        and (db.scalar(current.with_only_columns(func.count(Attachment.id))) or 0) >= 3
    ):
        raise HTTPException(429, "Demo limit is three attachments per complaint")
    dest = (
        Path(config.upload_dir) / fid
        if config.attachment_storage == "filesystem"
        else None
    )
    try:
        if dest is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        db.add(
            Attachment(
                id=fid,
                complaint_id=case.id,
                filename=name,
                content_type=mime,
                sha256=checksum,
                uploader_id=user.id,
                path=str(dest) if dest is not None else "",
                content=raw if dest is None else None,
            )
        )
        record_event(
            db,
            case,
            user.id,
            "EVIDENCE_ADDED",
            "Evidence attached.",
            reference=f"{fid}:{checksum}",
        )
        db.commit()
    except Exception:
        if dest is not None:
            dest.unlink(missing_ok=True)
        raise
    return {
        "id": fid,
        "filename": name,
        "private": True,
        "bytes": len(raw),
        "sha256": checksum,
    }


@router.get("/{cid}/attachments/{aid}")
def download(
    cid: str,
    aid: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    attachment = db.get(Attachment, aid)
    if not attachment or attachment.complaint_id != case.id or attachment.deleted_at:
        raise HTTPException(404, "Attachment unavailable")
    raw = read_evidence(attachment)
    return Response(
        raw,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(attachment.filename, safe=""),
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{cid}/attachments/{aid}")
def remove_attachment(
    cid: str,
    aid: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    item = db.get(Attachment, aid)
    if not item or item.complaint_id != case.id:
        raise HTTPException(404, "Attachment unavailable")
    if user.id != item.uploader_id and user.role not in (
        "government_administrator",
        "super_administrator",
    ):
        raise HTTPException(403, "Evidence owner or administrator required")
    if not item.deleted_at:
        item.deleted_at = datetime.now(UTC)
        item.content = None
        record_event(
            db,
            case,
            user.id,
            "EVIDENCE_REMOVED",
            "Evidence withdrawn.",
            reference=item.id,
        )
        db.commit()
    if item.path:
        private_path(item).unlink(missing_ok=True)
        item.path = ""
        db.commit()
    return Response(status_code=204)
