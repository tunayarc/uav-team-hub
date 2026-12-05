"""Where the team stands in the calendar today: the phase bar and the two countdowns.

Pure functions of a list of deadlines and today's date (Istanbul), so they are
tested without the database or a clock.

Rules (DESIGN.md, "Phase bar and countdowns"):
- A date is done once its last day has passed. The first date that is not done
  is current; the rest are upcoming.
- The next deadline is the current date, whatever its kind.
- The competition is the last competition stage in the calendar.
"""

from dataclasses import dataclass
from datetime import date

from .models import Deadline, Kind

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def date_text(start: date, end: date | None, *, year: bool = True) -> str:
    """'28 Feb 2027', '9–16 Mar 2027', '21 Apr – 8 May 2027', '28 Dec 2026 – 3 Jan 2027'.

    With year=False the year is left out unless the range crosses one ('9–16 Mar')."""

    def one(d: date, with_year: bool) -> str:
        return f"{d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if with_year else "")

    if end is None or end == start:
        return one(start, year)
    if start.year != end.year:
        return f"{one(start, True)} – {one(end, True)}"
    if start.month != end.month:
        return f"{one(start, False)} – {one(end, year)}"
    return f"{start.day}–{one(end, year)}"


def _days(n: int) -> str:
    return "1 day" if n == 1 else f"{n} days"


def days_text(deadline: Deadline, today: date) -> str:
    """How far away a date is, in words: 'in 85 days', 'today', 'underway, 3 days left'."""
    start, last = deadline.start_date, deadline.last_date
    if today < start:
        n = (start - today).days
        return "tomorrow" if n == 1 else f"in {_days(n)}"
    if today > last:
        n = (today - last).days
        return "yesterday" if n == 1 else f"{_days(n)} ago"
    if start == last:
        return "today"
    left = (last - today).days
    return "underway, last day today" if left == 0 else f"underway, {_days(left)} left"


def count(deadline: Deadline, today: date) -> tuple[int, str]:
    """The countdown number and its unit: (85, "days to go"), (3, "days left"), (0, "today")."""
    start, last = deadline.start_date, deadline.last_date
    if today < start:
        n = (start - today).days
        return n, "day to go" if n == 1 else "days to go"
    if today > last:
        n = (today - last).days
        return n, "day ago" if n == 1 else "days ago"
    left = (last - today).days
    if left == 0:
        return 0, "last day" if start != last else "today"
    return left, "day left" if left == 1 else "days left"


@dataclass(frozen=True)
class Stage:
    deadline: Deadline
    state: str  # "done", "current" or "upcoming"
    dates: str
    when: str
    count: int = 0
    unit: str = ""

    @property
    def name(self) -> str:
        return self.deadline.name

    @property
    def short_dates(self) -> str:
        """The dates without the year, for the phase bar."""
        return date_text(self.deadline.start_date, self.deadline.end_date, year=False)

    @property
    def is_team(self) -> bool:
        return self.deadline.kind == Kind.TEAM

    @property
    def is_estimated(self) -> bool:
        return self.deadline.is_estimated

    @property
    def readout(self) -> str:
        """The one line shown when a stage is hovered, focused or tapped."""
        kind = "Team milestone: " if self.is_team else ""
        estimated = " (estimated)" if self.is_estimated else ""
        return f"{kind}{self.name}, {self.dates}{estimated}, {self.when}"


@dataclass(frozen=True)
class Competition:
    stage: Stage
    days: int  # days to the first day; 0 while it is underway

    @property
    def underway(self) -> bool:
        return self.stage.state == "current" and self.days == 0


@dataclass(frozen=True)
class Timeline:
    stages: list[Stage]
    next: Stage | None
    competition: Competition | None

    @property
    def current_index(self) -> int:
        """Position of the current stage, or len(stages) when everything is done."""
        return next(
            (i for i, s in enumerate(self.stages) if s.state == "current"), len(self.stages)
        )


def build(deadlines: list[Deadline], today: date) -> Timeline:
    ordered = sorted(deadlines, key=lambda d: (d.start_date, d.order, d.pk or 0))
    stages, found_current = [], False
    for deadline in ordered:
        if deadline.last_date < today:
            state = "done"
        elif not found_current:
            state, found_current = "current", True
        else:
            state = "upcoming"
        n, unit = count(deadline, today)
        stages.append(
            Stage(
                deadline,
                state,
                date_text(deadline.start_date, deadline.end_date),
                days_text(deadline, today),
                n,
                unit,
            )
        )
    current = next((s for s in stages if s.state == "current"), None)
    official = [s for s in stages if not s.is_team]
    competition = None
    if official and official[-1].state != "done":
        last = official[-1]
        competition = Competition(last, max(0, (last.deadline.start_date - today).days))
    return Timeline(stages, current, competition)
