import csv
import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Complaint, User
from ..security import get_db, roles
from ..services.workflow import reporting_cases, scoped

router = APIRouter()


@router.get("/api/reports/complaints")
def report(
    user: User = Depends(
        roles("department_manager", "government_administrator", "super_administrator")
    ),
    db: Session = Depends(get_db),
):
    sub = scoped(user).subquery()

    def counts(column):
        return {
            key: count
            for key, count in db.execute(select(column, func.count()).group_by(column))
        }

    statuses = counts(sub.c.status)
    return {
        "total": sum(statuses.values()),
        "status_counts": statuses,
        "priority_counts": counts(sub.c.priority),
    }


@router.get("/api/reports/export")
def export(
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    user: User = Depends(
        roles("department_manager", "government_administrator", "super_administrator")
    ),
    db: Session = Depends(get_db),
):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Tracking ID", "Title", "Category", "Priority", "Status", "Created"])
    for c in db.scalars(
        scoped(user).order_by(Complaint.id).offset(offset).limit(limit)
    ):
        w.writerow(
            [
                c.tracking_id,
                ("'" + c.title)
                if c.title.lstrip().startswith(("=", "+", "-", "@"))
                else c.title,
                c.category,
                c.priority,
                c.status,
                c.created_at.isoformat(),
            ]
        )
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=jansetu-complaints.csv"},
    )


@router.get("/api/transparency")
def transparency(db: Session = Depends(get_db)):
    from ..services.analytics import aggregate

    return aggregate(db, reporting_cases(), public=True)


@router.get("/api/admin/analytics")
def analytics(
    user: User = Depends(
        roles(
            "department_officer",
            "department_manager",
            "government_administrator",
            "super_administrator",
        )
    ),
    db: Session = Depends(get_db),
):
    from ..services.analytics import aggregate

    return aggregate(db, scoped(user))
