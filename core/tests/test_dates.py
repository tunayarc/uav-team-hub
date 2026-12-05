from datetime import UTC, date, datetime

from django.utils import timezone

from core.dates import day_label, full_datetime, human_datetime

TODAY = date(2026, 12, 5)


def test_local_time_is_cyprus_winter_and_summer():
    winter = datetime(2026, 12, 5, 18, 33, tzinfo=UTC)
    summer = datetime(2026, 7, 14, 18, 33, tzinfo=UTC)

    assert human_datetime(winter, TODAY) == "5 Dec, 20:33"  # UTC+2
    assert human_datetime(summer, TODAY) == "14 Jul, 21:33"  # UTC+3
    assert full_datetime(winter) == "Saturday 5 December 2026, 20:33 (UTC+2)"
    assert full_datetime(summer) == "Tuesday 14 July 2026, 21:33 (UTC+3)"
    assert timezone.get_current_timezone_name() == "Asia/Famagusta"


def test_year_appears_only_for_other_years():
    assert human_datetime(datetime(2025, 11, 26, 10, 0, tzinfo=UTC), TODAY) == "26 Nov 2025, 12:00"


def test_day_labels():
    assert day_label(TODAY, TODAY) == ("Today", "Saturday 5 December")
    assert day_label(date(2026, 12, 4), TODAY) == ("Yesterday", "Friday 4 December")
    assert day_label(date(2026, 12, 1), TODAY) == ("Tuesday", "1 December")
    assert day_label(date(2026, 11, 26), TODAY) == ("26 Nov", "Thursday 26 November")
    assert day_label(date(2025, 11, 26), TODAY) == ("26 Nov 2025", "Wednesday 26 November 2025")
