"""Time helpers. Users see Asia/Tashkent (UTC+5, no DST); the database stores UTC."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

TASHKENT = ZoneInfo("Asia/Tashkent")

PreferredTime = Literal["morning", "afternoon", "evening"]

# Inclusive start, exclusive end, in Tashkent local time.
TIME_WINDOWS: dict[str, tuple[time, time]] = {
    "morning": (time(6, 0), time(12, 0)),
    "afternoon": (time(12, 0), time(17, 0)),
    "evening": (time(17, 0), time(23, 0)),
}


def utcnow() -> datetime:
    return datetime.now(UTC)


def to_tashkent(moment: datetime) -> datetime:
    return moment.astimezone(TASHKENT)


def tashkent_now(now: datetime | None = None) -> datetime:
    return to_tashkent(now or utcnow())


def iso_weekday(day: date) -> int:
    """Monday=1 … Sunday=7 (same convention as ``groups.weekdays``)."""
    return day.isoweekday()


def next_lesson_date(
    weekdays: Sequence[int], start_time: time, now: datetime | None = None
) -> date:
    """Nearest lesson day in Tashkent.

    Today counts when it is a lesson day and the lesson has not started yet.
    """
    local_now = tashkent_now(now)
    today = local_now.date()
    lesson_days = set(weekdays)
    if not lesson_days:
        return today
    for offset in range(8):
        candidate = today + timedelta(days=offset)
        if iso_weekday(candidate) not in lesson_days:
            continue
        if offset == 0 and local_now.time() >= start_time:
            continue
        return candidate
    return today  # unreachable for non-empty weekdays


def in_window(start_time: time, preferred: str | None) -> bool:
    if preferred is None or preferred not in TIME_WINDOWS:
        return False
    lo, hi = TIME_WINDOWS[preferred]
    return lo <= start_time < hi


def format_hhmm(value: time) -> str:
    return value.strftime("%H:%M")
