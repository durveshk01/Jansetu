import heapq
import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Complaint, User
from ..security import current_user, get_db
from ..services.ai import distance_km
from ..services.analytics import PUBLIC_MIN_CITIZENS
from ..services.workflow import TERMINAL, reporting_cases, scoped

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


@router.get("/api/gis/nearby")
def nearby(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    radius_km: float = Query(2, gt=0, le=25),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    lat_delta = math.degrees(radius_km / 6371)
    q = scoped(user).where(
        Complaint.latitude.between(latitude - lat_delta, latitude + lat_delta),
        Complaint.longitude.is_not(None),
        Complaint.status.not_in(TERMINAL),
    )
    if abs(latitude) + lat_delta < 90:
        lon_delta = math.degrees(
            math.asin(
                math.sin(math.radians(lat_delta)) / math.cos(math.radians(latitude))
            )
        )
        left, right = (
            (longitude - lon_delta + 180) % 360 - 180,
            (longitude + lon_delta + 180) % 360 - 180,
        )
        q = q.where(
            Complaint.longitude.between(left, right)
            if left <= right
            else (Complaint.longitude >= left) | (Complaint.longitude <= right)
        )
    rows = db.execute(
        q.with_only_columns(
            Complaint.id, Complaint.tracking_id, Complaint.latitude, Complaint.longitude
        ).execution_options(yield_per=128)
    )
    candidates = (
        (distance_km(latitude, longitude, lat, lon), cid, tracking)
        for cid, tracking, lat, lon in rows
    )
    return [
        {"id": cid, "tracking_id": tracking, "distance_km": round(km, 2)}
        for km, cid, tracking in heapq.nsmallest(
            limit, (row for row in candidates if row[0] <= radius_km)
        )
    ]


@router.get("/api/gis/heatmap")
def heatmap(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return [
        {"category": c, "count": n}
        for c, n in db.execute(
            reporting_cases()
            .with_only_columns(Complaint.category, func.count())
            .group_by(Complaint.category)
            .having(
                func.count(func.distinct(Complaint.citizen_id)) >= PUBLIC_MIN_CITIZENS
            )
            .order_by(Complaint.category)
            .offset(offset)
            .limit(limit)
        ).all()
    ]
