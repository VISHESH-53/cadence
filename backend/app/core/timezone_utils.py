"""Timezone, DST-safe recurrence expansion, and habit schedule/streak utilities."""

from __future__ import annotations

import calendar
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def safe_zone(tz_name: str | None) -> ZoneInfo:
    """Resolve an IANA timezone name, falling back safely to UTC."""
    if not tz_name:
        return ZoneInfo("UTC")
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return ZoneInfo("UTC")


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def user_today(tz_name: str | None, now_utc: datetime | None = None) -> date:
    now = ensure_utc(now_utc) or datetime.now(UTC)
    return now.astimezone(safe_zone(tz_name)).date()


def local_day_bounds_utc(target_date: date, tz_name: str | None) -> tuple[datetime, datetime]:
    """Return inclusive start and exclusive end UTC datetimes for a user's local calendar day."""
    tz = safe_zone(tz_name)
    start_local = datetime.combine(target_date, time.min, tzinfo=tz)
    end_local = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=tz)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def local_wall_to_utc(local_date: date, local_time: time, tz_name: str | None) -> datetime:
    """Attach user's IANA timezone to wall clock time and convert to UTC (DST-safe)."""
    tz = safe_zone(tz_name)
    return datetime.combine(local_date, local_time, tzinfo=tz).astimezone(UTC)


def _add_months(d: date, months: int, anchor_day: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(anchor_day, last_day))


def expand_recurrence_dates(
    *,
    start_date: date,
    range_start: date,
    range_end: date,
    frequency: str,
    interval: int = 1,
    by_weekdays: list[int] | None = None,
    until_date: date | None = None,
    count_limit: int | None = None,
    exception_dates: set[str] | None = None,
    max_occurrences: int = 400,
) -> list[date]:
    """Expand recurrence rule into local calendar dates within [range_start, range_end].

    Weekday encoding follows Python standard: 0=Monday .. 6=Sunday.
    Preserves wall-clock date across DST shifts when callers combine with local_time via zoneinfo.
    """
    if interval < 1 or range_end < range_start:
        return []
    effective_end = min(range_end, until_date) if until_date else range_end
    if effective_end < start_date:
        return []

    exceptions = exception_dates or set()
    results: list[date] = []
    emitted_total = 0

    def _record(candidate: date) -> bool:
        nonlocal emitted_total
        if candidate < start_date:
            return True
        if until_date and candidate > until_date:
            return False
        if candidate > effective_end and not count_limit:
            return False
        emitted_total += 1
        if candidate.isoformat() not in exceptions and range_start <= candidate <= effective_end:
            results.append(candidate)
        if count_limit is not None and emitted_total >= count_limit:
            return False
        if len(results) >= max_occurrences:
            return False
        return True

    if frequency == "daily":
        cursor = start_date
        if not count_limit and cursor < range_start:
            skip_steps = (range_start - cursor).days // interval
            cursor = cursor + timedelta(days=skip_steps * interval)
        while cursor <= effective_end:
            if not _record(cursor):
                break
            cursor += timedelta(days=interval)

    elif frequency == "weekdays":
        cursor = start_date
        while cursor <= effective_end:
            if cursor.weekday() < 5:
                if not _record(cursor):
                    break
            cursor += timedelta(days=1)

    elif frequency == "weekly":
        days_set = sorted({d for d in (by_weekdays or [start_date.weekday()]) if 0 <= d <= 6})
        if not days_set:
            days_set = [start_date.weekday()]
        week_monday = start_date - timedelta(days=start_date.weekday())
        step = 0
        while True:
            current_monday = week_monday + timedelta(weeks=step * interval)
            if current_monday > effective_end:
                break
            stop = False
            for wd in days_set:
                candidate = current_monday + timedelta(days=wd)
                if candidate < start_date:
                    continue
                if candidate > effective_end:
                    stop = True
                    break
                if not _record(candidate):
                    stop = True
                    break
            if stop:
                break
            step += 1

    elif frequency == "monthly":
        anchor_day = start_date.day
        step = 0
        while True:
            candidate = _add_months(start_date, step * interval, anchor_day)
            if candidate > effective_end:
                break
            if not _record(candidate):
                break
            step += 1

    elif frequency == "yearly":
        step = 0
        while True:
            year = start_date.year + step * interval
            last_day = calendar.monthrange(year, start_date.month)[1]
            candidate = date(year, start_date.month, min(start_date.day, last_day))
            if candidate > effective_end:
                break
            if not _record(candidate):
                break
            step += 1

    return results


def is_habit_scheduled_on(
    *,
    check_date: date,
    habit_start: date,
    frequency_type: str,
    interval_days: int,
    target_weekdays: list[int] | None,
    rest_weekdays: list[int] | None,
) -> bool:
    """Return True if a habit is expected on check_date according to its schedule and rest days."""
    if check_date < habit_start:
        return False
    wd = check_date.weekday()
    if rest_weekdays and wd in rest_weekdays:
        return False
    if frequency_type == "daily":
        return True
    if frequency_type == "weekdays":
        return wd < 5
    if frequency_type == "weekly_days":
        return bool(target_weekdays) and wd in target_weekdays
    if frequency_type == "custom_interval":
        step = max(1, interval_days)
        return (check_date - habit_start).days % step == 0
    return True


def compute_habit_streaks(
    *,
    completed_dates: set[date],
    habit_start: date,
    today: date,
    frequency_type: str,
    interval_days: int,
    target_weekdays: list[int] | None,
    rest_weekdays: list[int] | None,
    lookback_days: int = 366,
) -> tuple[int, int, float]:
    """Compute (current_streak, longest_streak, 30d_completion_pct) honoring schedule & rest days.

    Historical completed dates are never altered when a schedule changes.
    """
    earliest = max(habit_start, today - timedelta(days=lookback_days))
    if completed_dates:
        earliest = min(earliest, min(completed_dates))
    earliest = max(earliest, habit_start - timedelta(days=365)) if habit_start > earliest else earliest

    # Build chronological list of scheduled days from habit_start..today (capped for perf)
    scan_start = max(habit_start, today - timedelta(days=lookback_days))
    scheduled_days: list[date] = []
    cursor = scan_start
    while cursor <= today:
        if is_habit_scheduled_on(
            check_date=cursor,
            habit_start=habit_start,
            frequency_type=frequency_type,
            interval_days=interval_days,
            target_weekdays=target_weekdays,
            rest_weekdays=rest_weekdays,
        ):
            scheduled_days.append(cursor)
        cursor += timedelta(days=1)

    # Longest streak across scheduled days (plus bonus if completed on a rest day!)
    longest = 0
    run = 0
    for d in scheduled_days:
        if d in completed_dates:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    # Current streak counting backwards from today; if today is scheduled & not yet done, grace to previous scheduled day
    current = 0
    for idx in range(len(scheduled_days) - 1, -1, -1):
        d = scheduled_days[idx]
        if d in completed_dates:
            current += 1
        elif d == today and current == 0:
            continue
        else:
            break

    # 30-day completion rate
    window_start = max(habit_start, today - timedelta(days=29))
    recent_scheduled = [d for d in scheduled_days if d >= window_start]
    if not recent_scheduled:
        pct = 100.0 if completed_dates else 0.0
    else:
        done_recent = sum(1 for d in recent_scheduled if d in completed_dates)
        pct = round((done_recent / len(recent_scheduled)) * 100.0, 1)

    return current, longest, pct
