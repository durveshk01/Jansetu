from datetime import UTC, datetime, time, timedelta, timezone

from ..settings import settings

IST = timezone(timedelta(hours=5, minutes=30))
PRIORITY_HOURS = {"Critical": 4, "High": 24, "Medium": 72, "Low": 168}


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def deadline_after(start: datetime, duration: timedelta) -> datetime:
    cursor = utc(start)
    holidays = settings().sla_holidays
    if not holidays or duration <= timedelta():
        return cursor + duration
    while duration > timedelta():
        day = cursor.astimezone(IST).date()
        midnight = datetime.combine(day + timedelta(days=1), time.min, IST).astimezone(
            UTC
        )
        if day not in holidays:
            available = midnight - cursor
            if duration <= available:
                return cursor + duration
            duration -= available
        cursor = midnight
    return cursor


def remaining_time(start: datetime, deadline: datetime) -> timedelta:
    start, deadline = utc(start), utc(deadline)
    remaining = deadline - start
    for day in settings().sla_holidays:
        midnight = datetime.combine(day, time.min, IST).astimezone(UTC)
        overlap = min(deadline, midnight + timedelta(days=1)) - max(start, midnight)
        remaining -= max(timedelta(), overlap)
    return remaining


def case_deadline(
    start: datetime, category: str, department: str, default_hours: int
) -> datetime:
    config = settings()
    targets = [
        v
        for v in (
            config.sla_category_hours.get(category),
            config.sla_department_hours.get(department),
        )
        if v is not None
    ]
    hours = min(targets) if targets else default_hours
    if default_hours <= 24:
        hours = min(hours, default_hours)
    return deadline_after(start, timedelta(hours=hours))
