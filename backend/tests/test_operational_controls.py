from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Complaint, User
from app.services.limits import count_request
from app.services.workflow import reporting_cases, scoped


def test_rate_window_shared_across_database_sessions():
    key = uuid4().hex
    with SessionLocal() as first:
        assert count_request(first, key, 30) == 1
    with SessionLocal() as second:
        assert count_request(second, key, 30) == 2
        assert count_request(second, key, 31) == 1


def test_verification_reports_are_excluded_from_service_counts():
    from app.seed import seed

    seed()
    with SessionLocal() as db:
        admin = db.scalars(select(User).where(User.email == "admin@jansetu.demo")).one()
        owner = User(
            email=uuid4().hex + "@example.org",
            name="Verification",
            password_hash="unused",
            verification_account=True,
        )
        db.add(owner)
        db.flush()
        case = Complaint(
            tracking_id=uuid4().hex[:24],
            citizen_id=owner.id,
            title="Isolated verification",
            description="Fixture",
            category="Traffic",
            created_at=datetime.now(UTC),
        )
        db.add(case)
        db.flush()
        assert db.scalar(reporting_cases().where(Complaint.id == case.id)) is None
        assert db.scalar(scoped(admin).where(Complaint.id == case.id)) is None
        assert db.scalar(scoped(owner).where(Complaint.id == case.id)).id == case.id
        db.rollback()
