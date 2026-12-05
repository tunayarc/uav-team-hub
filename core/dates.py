"""How dates and times read on the site (DESIGN.md §8): human, local time (Cyprus).

Storage is UTC; settings.TIME_ZONE (Asia/Famagusta) is the team's local time.
"""

from datetime import date, datetime, timedelta

from django.utils import timezone

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def local(moment: datetime) -> datetime:
    return timezone.localtime(moment)


def short_date(day: date, today: date | None = None) -> str:
    """'5 Dec', or '5 Dec 2025' when the year is not this year."""
    today = today or timezone.localdate()
    text = f"{day.day} {MONTHS[day.month - 1]}"
    return text if day.year == today.year else f"{text} {day.year}"


def human_datetime(moment: datetime, today: date | None = None) -> str:
    """'5 Dec, 20:33' in local time; the year only when it is not this year."""
    moment = local(moment)
    return f"{short_date(moment.date(), today)}, {moment:%H:%M}"


def full_datetime(moment: datetime) -> str:
    """'Saturday 5 December 2026, 20:33 (UTC+2)', in local time."""
    moment = local(moment)
    offset = moment.utcoffset() or timedelta()
    hours = int(offset.total_seconds() // 3600)
    return (
        f"{WEEKDAYS[moment.weekday()]} {moment.day} {MONTHS_LONG[moment.month - 1]} "
        f"{moment.year}, {moment:%H:%M} (UTC{hours:+d})"
    )


def day_label(day: date, today: date | None = None) -> tuple[str, str]:
    """A heading for a day of events, and a smaller line under it.

    ('Today', 'Saturday 5 December'), ('Yesterday', 'Friday 4 December'),
    ('Tuesday', '1 December') within the last week, else ('26 Nov', 'Thursday 26 November'),
    with the year on both when it is not this year.
    """
    today = today or timezone.localdate()
    weekday = WEEKDAYS[day.weekday()]
    long = f"{day.day} {MONTHS_LONG[day.month - 1]}"
    age = (today - day).days
    if age == 0:
        return "Today", f"{weekday} {long}"
    if age == 1:
        return "Yesterday", f"{weekday} {long}"
    if 1 < age < 7:
        return weekday, long
    year = "" if day.year == today.year else f" {day.year}"
    return short_date(day, today), f"{weekday} {long}{year}"
