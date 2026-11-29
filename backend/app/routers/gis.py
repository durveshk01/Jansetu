from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Complaint, User
from ..security import current_user, get_db
from ..services.workflow import scoped

router = APIRouter()


@router.get("/api/gis/complaints")
def gis(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    category: str | None = None,
    priority_filter: str | None = Query(None, alias="priority"),
    status: str | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = scoped(user).where(
        Complaint.latitude.is_not(None), Complaint.longitude.is_not(None)
    )
    if category:
        q = q.where(Complaint.category == category)
    if priority_filter:
        q = q.where(Complaint.priority == priority_filter)
    if status:
        q = q.where(Complaint.status == status)
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [c.longitude, c.latitude]},
                "properties": {
                    "id": c.id,
                    "tracking_id": c.tracking_id,
                    "title": c.title,
                    "category": c.category,
                    "priority": c.priority,
                    "status": c.status,
                },
            }
            for c in db.scalars(
                q.order_by(Complaint.id).offset(offset).limit(limit)
            ).all()
        ],
    }


@router.get("/api/gis/heatmap")
def heatmap(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return [
        {"category": c, "count": n}
        for c, n in db.execute(
            select(Complaint.category, func.count())
            .group_by(Complaint.category)
            .order_by(Complaint.category)
            .offset(offset)
            .limit(limit)
        ).all()
    ]
