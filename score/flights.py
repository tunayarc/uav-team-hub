"""What every logged flight would have scored (SPEC §10c). Reads only, in three queries.

A flight is scored with its own measurements and results. What was not logged is not failed
(D81): it is assumed to have succeeded, and said. The box, the empty mass and the payload come
from our values when the entry has none.
"""

from dataclasses import dataclass, replace
from datetime import date

from django.db.models import Prefetch

from core.dates import short_date
from logbook.models import CapabilityResult, LogEntry, Measurement, Result

from . import formulas
from .formats import number, points
from .models import Origin, Quantity
from .scenarios import ONE, ZERO, Given, Values, field_of, limits_from, over_sentence, own_of
from .values import UNITS_READ, box_volume

TASK_TIME = {1: "task1_time", 2: "task2_time"}
# Read from the flight itself, never from our values.
OF_THE_FLIGHT = {
    1: ("setup1", "time1", "task1", "autonomous1"),
    2: ("setup2", "time2", "task2", "autonomous2", "drop_4x4", "drop_2x2", "detected"),
}
FROM_US = ("box", "mass", "payload")
WHY = {
    formulas.Why.FAILED: "Logged as failed.",
    formulas.Why.SETUP_TOO_LONG: "Setup over the time limit.",
    formulas.Why.TIME_TOO_LONG: "Over the task's time limit.",
    formulas.Why.NO_TASK_1: "Task 1 failed, so Task 2 does not count.",
}


@dataclass(frozen=True)
class Flight:
    entry: LogEntry
    tasks: tuple[int, ...]  # the tasks it flew
    ours: Values  # with our current values for what a flight does not measure
    results: dict  # capability key -> result of this entry

    @property
    def name(self) -> str:
        return f"{self.entry.title}, {short_date(self.entry.date)}"


def flight_entries(today: date):
    """Live flights with a task time, latest first."""
    timed = Measurement.objects.filter(type__code__in=TASK_TIME.values())
    return (
        LogEntry.objects.live()
        .filter(is_flight=True, date__lte=today, pk__in=timed.values("entry"))
        .order_by("-date", "-pk")
        .prefetch_related(
            Prefetch("measurements", Measurement.objects.select_related("type").order_by("-value")),
            Prefetch("results", CapabilityResult.objects.select_related("capability")),
        )
    )


def _measured(entry) -> dict[str, Measurement]:
    """The worst value of each code, in the unit the formula reads."""
    found = {}
    for row in entry.measurements.all():
        if UNITS_READ.get(row.type.code) == row.type.unit:
            found.setdefault(row.type.code, row)
    return found


def read(entry, current: Values) -> Flight:
    found = _measured(entry)
    results = {row.capability.key: row.result for row in entry.results.all()}
    source = f"Flight of {short_date(entry.date)}"
    tasks = tuple(
        task for task, code in TASK_TIME.items() if code in found and found[code].value > 0
    )
    ours = dict(current)

    def put(name, value, origin=Origin.DATA, note=source):
        if value is None:
            ours.pop(name, None)
        else:
            ours[name] = Given(value, origin, note)

    def measured(name, code, positive=True):
        row = found.get(code)
        usable = row is not None and (row.value > 0 or not positive)
        put(name, row.value if usable else None)

    for task in tasks:
        for name in OF_THE_FLIGHT[task]:
            ours.pop(name, None)
        measured(f"setup{task}", "setup_time")
        measured(f"time{task}", TASK_TIME[task])
        done = results.get("f8")
        if done == Result.FAILED:
            put(f"task{task}", ZERO)
        elif done == Result.SUCCESS:
            put(f"task{task}", ONE)
        else:
            why = "Partial" if done == Result.PARTIAL else "Not logged"
            put(f"task{task}", ONE, Origin.ASSUMPTION, why)
        control = [results.get(key) for key in ("to", "land")]
        if any(one in (Result.FAILED, Result.PARTIAL) for one in control):
            put(f"autonomous{task}", ZERO)
        elif all(one == Result.SUCCESS for one in control):
            put(f"autonomous{task}", ONE)
    if 2 in tasks:
        measured("drop_4x4", "drop_error_4x4", positive=False)
        measured("drop_2x2", "drop_error_2x2", positive=False)
        seen = results.get("det")
        if seen in (Result.SUCCESS, Result.FAILED):
            put("detected", ONE if seen == Result.SUCCESS else ZERO)
    if box := box_volume(found):
        put(Quantity.BOX.value, box)
    if (weighing := found.get("takeoff_mass_unloaded")) and weighing.value > 0:
        put("mass", weighing.value)
    return Flight(entry, tasks, ours, results)


def _notes(flight: Flight, task: int, judged: formulas.Task, manual: str) -> list[str]:
    notes = []
    done = flight.results.get("f8")
    if done == Result.PARTIAL:
        notes.append("Logged as partial: shown as if it succeeded.")
    elif done is None:
        notes.append("Success not logged: shown as if it succeeded.")
    if f"autonomous{task}" not in flight.ours:
        missing = [
            name
            for key, name in (("to", "take-off"), ("land", "landing"))
            if key not in flight.results
        ]
        notes.append(
            f"{' and '.join(missing).capitalize()} not logged: assumed autonomous, "
            f"{manual} with a manual one."
        )
    if task == 2 and "detected" not in flight.ours:
        notes.append("Target detection not logged as success or failure: assumed.")
    return notes


def score(formula, flight: Flight, field: Values, limits: Values) -> dict:
    """{"over": "", "tasks": [{"name", "points", "maximum", "at_least", "why", "notes"}]}."""
    own, bounds = own_of(flight.ours), limits_from(limits)
    if 1 not in flight.tasks:  # our Task 1 of today says nothing about this flight
        own = replace(own, setup1=None, time1=None, task1=formulas.Outcome.SUCCESS)
    over = over_sentence(own, bounds)
    total = formulas.score(formula, own, field_of(field), bounds)
    manual = formulas.score(
        formula, replace(own, autonomous1=False, autonomous2=False), field_of(field), bounds
    )
    tasks = []
    for task in flight.tasks:
        judged, by_hand = (total.task1, manual.task1) if task == 1 else (total.task2, manual.task2)
        tasks.append(
            {
                "number": task,
                "name": f"Task {task}",
                "points": points(judged.points),
                "maximum": number(judged.maximum),
                "at_least": bool(judged.missing) and judged.why is None,
                "failed": judged.why is not None,
                "why": WHY.get(judged.why, ""),
                "notes": [] if judged.why else _notes(flight, task, judged, points(by_hand.points)),
            }
        )
    return {"over": over, "tasks": tasks, "total": total, "ours": ourselves(flight)}


def ourselves(flight: Flight) -> str:
    """Which of the aircraft's values are today's and not the flight's, in words."""
    parts = [
        f"{Quantity(name).label.lower().removesuffix(', both together')} "
        f"({flight.ours[name].origin})"
        for name in FROM_US
        if name in flight.ours and not flight.ours[name].source.startswith("Flight of")
    ]
    return f"From our values: {', '.join(parts)}." if parts else ""
