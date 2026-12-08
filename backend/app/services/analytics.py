from datetime import UTC, datetime
from math import ceil, floor
from typing import cast

from sqlalchemy import Float, Select, case, distinct, func, select
from sqlalchemy.orm import Session, aliased

from ..models import Complaint, Department
from ..settings import settings
from .workflow import TERMINAL, utc

PUBLIC_MIN_CITIZENS = 5


def aggregate(
    db: Session, query: Select[tuple[Complaint]], *, public: bool = False
) -> dict:
    cases = query.subquery()
    c = aliased(Complaint, cases)
    resolved_state = c.status.in_(("RESOLVED", "CLOSED"))
    pending_state = c.status.not_in(TERMINAL)
    overdue_state = (
        pending_state & c.paused_at.is_(None) & (c.deadline < datetime.now(UTC))
    )

    def count_when(condition):
        return func.count(case((condition, 1)))

    total, resolved, pending, overdue = db.execute(
        select(
            func.count(c.id),
            func.count(case((resolved_state, 1))),
            func.count(case((pending_state, 1))),
            func.count(case((overdue_state, 1))),
        )
    ).one()
    qualified = func.count(distinct(c.citizen_id)) >= PUBLIC_MIN_CITIZENS

    def grouped(*fields):
        q = select(*fields, func.count(c.id)).group_by(*fields).order_by(*fields)
        return db.execute(q.having(qualified) if public else q)

    # Keep exact interpolation portable across SQLite and PostgreSQL.
    times = []
    eligible = met = 0
    enough = (
        not public
        or (
            db.scalar(
                select(func.count(distinct(c.citizen_id))).where(
                    c.resolved_at.is_not(None)
                )
            )
            or 0
        )
        >= PUBLIC_MIN_CITIZENS
    )
    timed_count = 0
    pg_p50 = pg_p90 = None
    use_database_percentiles = db.get_bind().dialect.name == "postgresql"
    if enough and use_database_percentiles:
        hours = func.greatest(
            0, func.extract("epoch", c.resolved_at - c.created_at) / 3600.0
        )
        metrics = (
            db.execute(
                select(
                    func.count(c.id),
                    func.count(c.deadline),
                    func.count(case((c.resolved_at <= c.deadline, 1))),
                    func.percentile_cont(0.5).within_group(hours),
                    func.percentile_cont(0.9).within_group(hours),
                ).where(c.resolved_at.is_not(None))
            )
            .tuples()
            .one()
        )
        timed_count, eligible, met, median, upper = cast(
            tuple[int, int, int, float | None, float | None], metrics
        )
        pg_p50 = round(float(median), 2) if median is not None else None
        pg_p90 = round(float(upper), 2) if upper is not None else None
    elif enough:
        for created, finished, deadline in db.execute(
            select(c.created_at, c.resolved_at, c.deadline)
            .where(c.resolved_at.is_not(None))
            .execution_options(yield_per=256)
        ):
            if finished is None:
                continue
            times.append(max(0, (utc(finished) - utc(created)).total_seconds() / 3600))
            if deadline:
                eligible += 1
                met += int(utc(finished) <= utc(deadline))
        timed_count = len(times)
    times.sort()

    def percentile(p: float):
        if not times:
            return None
        idx = (len(times) - 1) * p
        return round(
            times[floor(idx)]
            + (times[ceil(idx)] - times[floor(idx)]) * (idx - floor(idx)),
            2,
        )

    year, month = (
        func.extract("year", c.created_at),
        func.extract("month", c.created_at),
    )
    a, b = (
        func.floor(c.latitude * 10, type_=Float),
        func.floor(c.longitude * 10, type_=Float),
    )
    grid = (
        select(a, b, func.count(c.id))
        .where(c.latitude.is_not(None), c.longitude.is_not(None))
        .group_by(a, b)
    )
    grid = (
        grid.having(qualified if public else func.count(c.id) >= 5)
        .order_by(func.count(c.id).desc(), a, b)
        .limit(20)
    )
    resolved_contributors = func.count(distinct(case((resolved_state, c.citizen_id))))
    open_contributors = func.count(distinct(case((~resolved_state, c.citizen_id))))
    resolved_count = count_when(resolved_state)
    if public:
        safe = (
            (resolved_contributors == 0)
            | (resolved_contributors >= PUBLIC_MIN_CITIZENS)
        ) & ((open_contributors == 0) | (open_contributors >= PUBLIC_MIN_CITIZENS))
        resolved_count = case((safe, resolved_count))
    departments = (
        select(Department.name, func.count(c.id), resolved_count)
        .select_from(Department)
        .join(c, c.department_id == Department.id)
        .group_by(Department.name)
        .order_by(Department.name)
    )
    if public:
        departments = departments.having(qualified)

    return {
        "total": total,
        "resolved": resolved,
        "pending": pending,
        "overdue": overdue,
        "resolution_rate": round(100 * resolved / total, 1) if total else None,
        "resolutions_with_timestamp": timed_count if enough else None,
        "p50_hours": pg_p50 if use_database_percentiles else percentile(0.5),
        "p90_hours": pg_p90 if use_database_percentiles else percentile(0.9),
        "sla_compliance": round(100 * met / eligible, 1)
        if eligible
        and (
            not public
            or (
                db.scalar(
                    select(func.count(distinct(c.citizen_id))).where(
                        c.resolved_at.is_not(None), c.deadline.is_not(None)
                    )
                )
                or 0
            )
            >= PUBLIC_MIN_CITIZENS
        )
        else None,
        "data_mode": "demonstration" if settings().demo_enabled else "operational",
        "minimum_contributors": PUBLIC_MIN_CITIZENS if public else None,
        "trends": [
            {"month": f"{int(y):04d}-{int(m):02d}", "category": cat, "count": n}
            for y, m, cat, n in grouped(year, month, c.category)
        ],
        "categories": dict(grouped(c.category).all()),
        "departments": [
            {"name": name, "total": n, "resolved": done}
            for name, n, done in db.execute(departments)
        ],
        "hotspots": [
            {"cell": f"{x / 10:.1f}, {y / 10:.1f}", "count": n}
            for x, y, n in db.execute(grid)
        ],
    }
