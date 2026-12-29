"""Our values: from the log and the inventory where they are, else a member's estimate
(docs/plans/milestone-3c.md, "Our values"). Reads only, in a fixed number of queries.

"Latest" is the rule checks' own (`rules.checks`), so the two cannot disagree.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from core.dates import short_date
from inventory.mass import aircraft_mass
from inventory.models import Category
from logbook.models import Result
from rules.checks import live_measurements, live_results

from .formulas import Own
from .models import DIVISORS, OWN_QUANTITIES, Estimate, Quantity

# Measurement code -> the unit the formula needs. A type whose unit was changed is not read.
UNITS_READ = {
    "takeoff_mass_unloaded": "g",
    "setup_time": "s",
    "task1_time": "s",
    "task2_time": "s",
    "drop_error_4x4": "m",
    "drop_error_2x2": "m",
    "box_diameter": "mm",
    "box_length": "mm",
}
PI = Decimal("3.14159265358979323846")


@dataclass(frozen=True)
class Source:
    """Where a value from data was read: a log entry, or parts in the inventory."""

    text: str
    entry_id: int | None = None


@dataclass(frozen=True)
class OwnValue:
    quantity: str
    value: Decimal | None = None
    origin: str = ""  # "data", "estimate" or "" (missing)
    sources: tuple[Source, ...] = ()
    note: str = ""  # why it is missing, or what to know about it
    estimate: Estimate | None = None  # shown beside data too

    @property
    def label(self) -> str:
        return Quantity(self.quantity).label


def _found(rows) -> dict[str, object]:
    """The first row of each code: `rows` come latest first."""
    found = {}
    for row in rows:
        if row.type.unit == UNITS_READ[row.type.code]:
            found.setdefault(row.type.code, row)
    return found


def _logged(row) -> Source:
    return Source(f"{row.type.label}, {short_date(row.entry.date)}", row.entry_id)


def _from_log(quantity: str, row, note: str = ""):
    if row is None:
        return None
    if quantity in DIVISORS and row.value <= 0:
        return None
    return row.value, (_logged(row),), note


def _box(found):
    diameter, length = found.get("box_diameter"), found.get("box_length")
    if not diameter or not length or diameter.value <= 0 or length.value <= 0:
        return None
    litres = round(PI * (diameter.value / 2) ** 2 * length.value / 10**6, 3)
    if litres <= 0:
        return None
    return litres, (_logged(diameter), _logged(length)), "Cylinder from diameter and length."


def _mass(found):
    weighing = found.get("takeoff_mass_unloaded")
    parts = aircraft_mass(without=Category.PAYLOAD)
    options = []
    if weighing and weighing.value > 0:
        options.append((weighing.value, (_logged(weighing),), ""))
    if parts.units and not parts.unweighed and parts.total_g > 0:
        source = Source(f"Weighed parts on the aircraft ({parts.units})")
        options.append((parts.total_g, (source,), ""))
    if not options:
        return None, "A part on the aircraft is not weighed." if parts.unweighed else ""
    return max(options, key=lambda one: one[0]), ""


def _payload():
    parts = aircraft_mass(category=Category.PAYLOAD)
    if not parts.units:
        return None, "No payload part is on the aircraft."
    if parts.unweighed:
        return None, "A payload on the aircraft is not weighed."
    source = Source(f"Payload parts on the aircraft ({parts.units})")
    return (parts.total_g, (source,), ""), ""


def _autonomous(today: date):
    latest = {}
    rows = live_results(today).filter(capability__key__in=("to", "land"))
    for row in rows.select_related("capability", "entry"):
        latest.setdefault(row.capability.key, row)
    if not latest:
        return None
    sources = tuple(
        Source(f"{row.capability.label}: {row.get_result_display()}", row.entry_id)
        for _, row in sorted(latest.items(), reverse=True)
    )
    if any(row.result != Result.SUCCESS for row in latest.values()):
        return Decimal(0), sources, ""
    return (Decimal(1), sources, "") if len(latest) == 2 else None


def own_values(today: date) -> dict[str, OwnValue]:
    """Every value of ours, by quantity, in the order of `OWN_QUANTITIES`."""
    rows = list(
        live_measurements(today).filter(type__code__in=UNITS_READ).select_related("type", "entry")
    )
    found = _found(rows)
    data, notes = {}, {}

    data["box"] = _box(found)
    data["mass"], notes["mass"] = _mass(found)
    data["payload"], notes["payload"] = _payload()
    data["setup1"] = _from_log("setup1", found.get("setup_time"))
    task2 = {row.entry_id for row in rows if row.type.code == "task2_time"}
    setup2 = _found(row for row in rows if row.entry_id in task2).get("setup_time")
    data["setup2"] = _from_log("setup2", setup2) or _from_log(
        "setup2", found.get("setup_time"), "No setup time with a Task 2 flight: Task 1's."
    )
    data["time1"] = _from_log("time1", found.get("task1_time"))
    data["time2"] = _from_log("time2", found.get("task2_time"))
    for quantity, code in (("drop_4x4", "drop_error_4x4"), ("drop_2x2", "drop_error_2x2")):
        data[quantity] = _from_log(quantity, found.get(code))
    data["autonomous"] = _autonomous(today)

    estimates = {
        one.quantity: one
        for one in Estimate.objects.select_related("updated_by")
        if one.value is not None
    }
    values = {}
    for quantity in OWN_QUANTITIES:
        estimate = estimates.get(quantity)
        if data.get(quantity):
            value, sources, note = data[quantity]
            values[quantity] = OwnValue(quantity, value, "data", sources, note, estimate)
        elif estimate:
            values[quantity] = OwnValue(quantity, estimate.value, "estimate", estimate=estimate)
        else:
            values[quantity] = OwnValue(quantity, note=notes.get(quantity, ""))
    return values


def as_own(values: dict[str, OwnValue]) -> Own:
    """For the formula: what nobody has stays `None`, never 0."""
    numbers = {q: one.value for q, one in values.items() if q != "autonomous"}
    autonomous = values["autonomous"].value
    autonomous = None if autonomous is None else autonomous == 1
    return Own(**numbers, autonomous1=autonomous, autonomous2=autonomous)
