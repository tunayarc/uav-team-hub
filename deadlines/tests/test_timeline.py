from datetime import date

import pytest

from deadlines.models import DateStatus, Deadline, Kind
from deadlines.timeline import build, date_text, days_text


def d(name, start, end=None, kind=Kind.OFFICIAL, status=DateStatus.ESTIMATED, order=0, pk=None):
    return Deadline(
        pk=pk, name=name, start_date=start, end_date=end, kind=kind, status=status, order=order
    )


CAL = [
    d("Application deadline", date(2027, 2, 28), pk=1),
    d("PSR submission", date(2027, 3, 9), date(2027, 3, 16), pk=2),
    d("Design review", date(2027, 3, 1), kind=Kind.TEAM, status=DateStatus.OFFICIAL, pk=3),
    d("Competition week", date(2027, 9, 8), date(2027, 9, 13), pk=4),
]


@pytest.mark.parametrize(
    ("start", "end", "text"),
    [
        (date(2027, 2, 28), None, "28 Feb 2027"),
        (date(2027, 3, 9), date(2027, 3, 16), "9–16 Mar 2027"),
        (date(2027, 4, 21), date(2027, 5, 8), "21 Apr – 8 May 2027"),
        (date(2026, 12, 28), date(2027, 1, 3), "28 Dec 2026 – 3 Jan 2027"),
        (date(2027, 3, 9), date(2027, 3, 9), "9 Mar 2027"),
    ],
)
def test_date_text(start, end, text):
    assert date_text(start, end) == text


@pytest.mark.parametrize(
    ("today", "text"),
    [
        (date(2027, 3, 1), "in 8 days"),
        (date(2027, 3, 8), "tomorrow"),
        (date(2027, 3, 9), "underway, 7 days left"),
        (date(2027, 3, 15), "underway, 1 day left"),
        (date(2027, 3, 16), "underway, last day today"),
        (date(2027, 3, 17), "yesterday"),
        (date(2027, 3, 26), "10 days ago"),
    ],
)
def test_days_text_for_a_range(today, text):
    assert days_text(CAL[1], today) == text


def test_single_day_is_today():
    assert days_text(CAL[0], date(2027, 2, 28)) == "today"


def test_states_follow_today_and_sort_by_date():
    timeline = build(CAL, date(2027, 3, 2))

    assert [(s.name, s.state) for s in timeline.stages] == [
        ("Application deadline", "done"),
        ("Design review", "done"),
        ("PSR submission", "current"),
        ("Competition week", "upcoming"),
    ]
    assert timeline.next.name == "PSR submission"
    assert (timeline.next.count, timeline.next.unit) == (7, "days to go")


def test_range_stays_current_until_its_last_day():
    timeline = build(CAL, date(2027, 3, 16))

    assert timeline.next.name == "PSR submission"
    assert (timeline.next.count, timeline.next.unit) == (0, "last day")


def test_next_deadline_can_be_a_team_milestone():
    timeline = build(CAL, date(2027, 3, 1))

    assert timeline.next.name == "Design review"
    assert timeline.next.is_team
    assert timeline.next.readout == "Team milestone: Design review, 1 Mar 2027, today"


def test_competition_countdown_is_the_last_competition_stage():
    timeline = build(CAL, date(2026, 12, 5))

    assert timeline.competition.stage.name == "Competition week"
    assert timeline.competition.days == 277
    assert not timeline.competition.underway
    assert timeline.next.readout == "Application deadline, 28 Feb 2027 (estimated), in 85 days"


def test_competition_underway_then_over():
    assert build(CAL, date(2027, 9, 10)).competition.underway
    after = build(CAL, date(2027, 9, 14))
    assert after.competition is None
    assert after.next is None
    assert after.current_index == len(CAL)


def test_empty_calendar():
    timeline = build([], date(2027, 1, 1))

    assert (timeline.stages, timeline.next, timeline.competition) == ([], None, None)


def test_phase_bar_dates_leave_out_the_year():
    stages = build(CAL, date(2027, 1, 1)).stages

    assert [s.short_dates for s in stages] == ["28 Feb", "1 Mar", "9–16 Mar", "8–13 Sep"]
    assert date_text(date(2026, 12, 28), date(2027, 1, 3), year=False) == (
        "28 Dec 2026 – 3 Jan 2027"
    )
