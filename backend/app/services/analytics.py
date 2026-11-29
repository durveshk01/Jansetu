from collections import Counter
from math import ceil, floor

from sqlalchemy import Select
from sqlalchemy.orm import Session

from ..models import Complaint
from .workflow import utc


def aggregate(db: Session, query: Select[tuple[Complaint]]) -> dict:
    total = resolved = met = eligible = 0
    times: list[float] = []
    trends: Counter[tuple[str, str]] = Counter()
    grids: Counter[tuple[int, int]] = Counter()
    projection = query.with_only_columns(
        Complaint.created_at,
        Complaint.resolved_at,
        Complaint.deadline,
        Complaint.category,
        Complaint.latitude,
        Complaint.longitude,
    ).execution_options(yield_per=256)
    for created, finished, deadline, category, lat, lon in db.execute(projection):
        total += 1
        trends[(created.strftime("%Y-%m"), category)] += 1
        if finished:
            resolved += 1
            times.append(max(0, (utc(finished) - utc(created)).total_seconds() / 3600))
            if deadline:
                eligible += 1
                met += int(utc(finished) <= utc(deadline))
        if lat is not None and lon is not None:
            grids[(floor(lat * 10), floor(lon * 10))] += 1
    times.sort()

    def percentile(p: float) -> float | None:
        if not times:
            return None
        idx = (len(times) - 1) * p
        return round(
            times[floor(idx)]
            + (times[ceil(idx)] - times[floor(idx)]) * (idx - floor(idx)),
            2,
        )

    return {
        "total": total,
        "resolutions_with_timestamp": resolved,
        "p50_hours": percentile(0.5),
        "p90_hours": percentile(0.9),
        "sla_compliance": round(100 * met / eligible, 1) if eligible else None,
        "trends": [
            {"month": m, "category": c, "count": n}
            for (m, c), n in sorted(trends.items())
        ],
        "hotspots": [
            {"cell": f"{a / 10:.1f}, {b / 10:.1f}", "count": n}
            for (a, b), n in grids.most_common(20)
            if n >= 5
        ],
    }
