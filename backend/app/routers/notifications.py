from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Notification, User
from ..security import current_user, get_db
from ..services.sla import utc

router = APIRouter()


@router.get("/api/notifications")
def notifications(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "read": n.read,
            "created_at": utc(n.created_at).isoformat(),
            "event_type": n.event_type,
            "email_status": n.email_status,
        }
        for n in db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id)
            .offset(offset)
            .limit(limit)
        ).all()
    ]


@router.patch("/api/notifications/{nid}/read")
def read_notification(
    nid: str, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    n.read = True
    db.commit()
    return {"read": True}
