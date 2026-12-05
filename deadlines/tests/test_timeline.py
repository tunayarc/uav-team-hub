from datetime import date

import pytest

from deadlines.models import DateStatus, Deadline, Kind
from deadlines.timeline import build, date_text, days_text, time_text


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


def test_competition_time_shows_turkish_and_cyprus_time_when_they_differ():
    from datetime import time

    winter = d("Application deadline", date(2027, 2, 28))
    winter.time = time(23, 59)
    summer = d("Video submission", date(2027, 7, 13), date(2027, 7, 17))
    summer.time = time(17, 0)
    midnight = d("Forms", date(2027, 3, 1))
    midnight.time = time(0, 30)
    team = d("Design review", date(2027, 1, 20), kind=Kind.TEAM)
    team.time = time(14, 0)

    assert time_text(winter) == "23:59 Turkish time (22:59 Cyprus time)"
    assert time_text(summer) == "17:00"  # both UTC+3 in summer
    assert time_text(midnight) == "00:30 Turkish time (23:30 Cyprus time, 28 Feb 2027)"
    assert time_text(team) == "14:00"  # team milestones are local time
    assert build([winter], date(2027, 2, 1)).next.readout == (
        "Application deadline, 28 Feb 2027, 23:59 Turkish time (22:59 Cyprus time) "
        "(estimated), in 27 days"
    )


def test_phase_line_spaces_dots_evenly_and_places_today_between_them():
    before = build(CAL, date(2027, 1, 1))
    between = build(CAL, date(2027, 3, 5))  # between Design review (1 Mar) and PSR (9 Mar)
    after = build(CAL, date(2027, 10, 1))

    assert [s.pos for s in before.stages] == [12.5, 37.5, 62.5, 87.5]
    assert [s.edge for s in before.stages] == ["start", "mid", "mid", "end"]
    assert before.today_pos == 0
    assert between.today_pos == 37.5 + 0.5 * 25  # 4 of 8 days from 1 Mar to 9 Mar
    assert after.today_pos == 100


def test_next_label_is_brief():
    stage = build(CAL, date(2027, 1, 18)).next

    assert (stage.name, stage.brief, stage.status_label) == (
        "Application deadline",
        "41 days",
        "Estimated",
    )
