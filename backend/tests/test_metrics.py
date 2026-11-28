from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Complaint, User
from app.services.analytics import aggregate


def test_exact_percentiles_and_sla_denominator():
    with SessionLocal() as db:
        from app.seed import seed

        seed()
        user = db.scalar(select(User).where(User.email == "citizen@jansetu.demo"))
        start = datetime(2025, 3, 1, tzinfo=UTC)
        for i, duration in enumerate((1, 3, 9, 11, None)):
            db.add(
                Complaint(
                    citizen_id=user.id,
                    tracking_id=f"METRICS-{i}",
                    title="Aggregate test",
                    description="Synthetic",
                    category="Traffic",
                    created_at=start,
                    deadline=start + timedelta(hours=8),
                    resolved_at=start + timedelta(hours=duration)
                    if duration is not None
                    else None,
                    latitude=19.02,
                    longitude=72.82,
                )
            )
        db.flush()
        result = aggregate(
            db, select(Complaint).where(Complaint.tracking_id.like("METRICS-%"))
        )
        assert (
            result["total"],
            result["p50_hours"],
            result["p90_hours"],
            result["sla_compliance"],
        ) == (5, 6, 10.4, 50)
        assert result["hotspots"] == [{"cell": "19.0, 72.8", "count": 5}]
        assert result["trends"] == [
            {"month": "2025-03", "category": "Traffic", "count": 5}
        ]
        db.rollback()
