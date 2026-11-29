import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Attachment, Complaint, Department, Feedback, User
from ..schemas import ComplaintIn, FeedbackIn, StatusIn
from ..security import current_user, get_db, roles
from ..services.ai import classify, priority
from ..services.complaints import serialize
from ..services.workflow import STAFF, get_case, record_event, scoped, transition
from ..settings import settings

router = APIRouter(prefix="/api/complaints")


@router.post("")
def create(
    data: ComplaintIn,
    user: User = Depends(roles("citizen")),
    db: Session = Depends(get_db),
):
    ai = classify(data.description, data.category)
    pr = priority(data.description, ai["category"], data.affected_people)
    dept = db.scalar(select(Department).where(Department.name == ai["department"]))
    case = Complaint(
        **data.model_dump(exclude={"category"}),
        category=ai["category"],
        priority=pr["priority"],
        priority_reason=pr["reason"],
        department_id=dept.id if dept else None,
        citizen_id=user.id,
        tracking_id="JS-" + secrets.token_hex(6).upper(),
        deadline=datetime.now(UTC) + timedelta(hours=pr["sla_hours"]),
    )
    db.add(case)
    db.flush()
    record_event(
        db, case, user.id, "COMPLAINT_REGISTERED", "Complaint received for review."
    )
    db.commit()
    return serialize(case, db)


@router.get("")
def listing(
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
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
    return {
        "items": [serialize(c, db, False) for c in rows[:limit]],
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
    transition(case, data.status)
    record_event(db, case, user.id, "STATUS_UPDATED", data.note or case.status)
    db.commit()
    return serialize(case, db)


@router.post("/{cid}/reopen")
def reopen(
    cid: str,
    data: dict,
    user: User = Depends(roles("citizen")),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid, True)
    if case.status not in {"RESOLVED", "CLOSED"}:
        raise HTTPException(409, "Only resolved or closed complaints can be reopened")
    case.status = "REOPENED"
    case.resolved_at = case.escalated_at = None
    case.deadline = datetime.now(UTC) + timedelta(
        hours=priority(case.description, case.category, case.affected_people)[
            "sla_hours"
        ]
    )
    record_event(db, case, user.id, "REOPENED", str(data.get("reason", ""))[:2000])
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
    db.merge(Feedback(complaint_id=case.id, rating=data.rating, comment=data.comment))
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
        .where(Attachment.complaint_id == case.id)
        .order_by(Attachment.created_at, Attachment.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {"id": a.id, "filename": a.filename, "content_type": a.content_type}
        for a in rows
    ]


@router.post("/{cid}/attachments")
async def upload(
    cid: str,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    if file.content_type not in (
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/pdf",
        "audio/webm",
        "audio/wav",
    ):
        raise HTTPException(415, "Unsupported attachment type")
    config = settings()
    if (
        config.demo_enabled
        and (
            db.scalar(
                select(func.count())
                .select_from(Attachment)
                .where(Attachment.complaint_id == case.id)
            )
            or 0
        )
        >= 3
    ):
        raise HTTPException(429, "Demo limit is three attachments per complaint")
    limit = (
        min(config.max_upload_mb, 2) if config.demo_enabled else config.max_upload_mb
    )
    raw = await file.read(limit * 1024**2 + 1)
    if len(raw) > limit * 1024**2:
        raise HTTPException(413, "Attachment exceeds configured size limit")
    fid = str(uuid4())
    name = Path(file.filename or "attachment").name[:255]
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
                content_type=file.content_type,
                path=str(dest) if dest is not None else "",
                content=raw if dest is None else None,
            )
        )
        db.commit()
    except Exception:
        if dest is not None:
            dest.unlink(missing_ok=True)
        raise
    return {"id": fid, "filename": name, "private": True, "bytes": len(raw)}


@router.get("/{cid}/attachments/{aid}")
def download(
    cid: str,
    aid: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    attachment = db.get(Attachment, aid)
    if not attachment or attachment.complaint_id != case.id:
        raise HTTPException(404, "Attachment unavailable")
    if not attachment.path and attachment.content is not None:
        return Response(
            attachment.content,
            media_type=attachment.content_type,
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + quote(attachment.filename, safe="")
            },
        )
    if not Path(attachment.path).is_file():
        raise HTTPException(404, "Attachment unavailable")
    return FileResponse(
        attachment.path,
        filename=attachment.filename,
        media_type=attachment.content_type,
    )
