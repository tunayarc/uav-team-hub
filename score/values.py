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

from .formats import number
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


def box_volume(found) -> Decimal | None:
    """Litres of the cylinder, from the two measurements; None without both."""
    diameter, length = found.get("box_diameter"), found.get("box_length")
    if not diameter or not length or diameter.value <= 0 or length.value <= 0:
        return None
    litres = round(PI * (diameter.value / 2) ** 2 * length.value / 10**6, 3)
    return litres if litres > 0 else None


def _box(found):
    if (litres := box_volume(found)) is None:
        return None
    sources = (_logged(found["box_diameter"]), _logged(found["box_length"]))
    return litres, sources, "Cylinder from diameter and length."


def _mass(weighing, estimate: Estimate | None) -> OwnValue:
    """Only a logged weighing of the unloaded aircraft is data. The weighed parts are a floor
    (a part may not be filed yet): they raise a lower figure, and alone they are no value."""
    quantity = Quantity.MASS.value
    parts = aircraft_mass(without=Category.PAYLOAD)
    floor = parts.total_g
    weighed = Source(f"Weighed parts on the aircraft ({len(parts.weighed_units)})")
    if weighing and weighing.value > 0:
        if floor <= weighing.value:
            return OwnValue(
                quantity, weighing.value, "data", (_logged(weighing),), estimate=estimate
            )
        value = max(floor, estimate.value) if estimate else floor
        note = (
            f"The last weighing, {number(weighing.value)} g on "
            f"{short_date(weighing.entry.date)}, is lighter than the parts: weigh again."
        )
    elif estimate and floor <= estimate.value:
        return OwnValue(quantity, estimate.value, "estimate", estimate=estimate)
    elif estimate:
        value, note = floor, "The parts weighed so far are heavier than the estimate."
    else:
        note = f"Parts weighed so far: {number(floor)} g" if floor else ""
        return OwnValue(quantity, note=note)
    sources = (weighed,) if value == floor else ()
    return OwnValue(quantity, value, "estimate", sources, note, estimate)


def _payload():
    """The sum of the two payloads. The rules ask for equal ones (p. 27) and real ones never weigh
    exactly the same, so a difference is a note; any other number of them is no value."""
    parts = aircraft_mass(category=Category.PAYLOAD)
    if not parts.units:
        return None, "No payload part is on the aircraft."
    if parts.unweighed:
        return None, "A payload on the aircraft is not weighed."
    if parts.units != 2:
        only = "Only one payload is" if parts.units == 1 else f"{parts.units} payloads are"
        return None, f"{only} on the aircraft: the rules ask for two equal ones (p. 27)."
    source, note = Source("Two payloads on the aircraft"), ""
    if difference := parts.masses[0] - parts.masses[1]:  # heaviest first
        note = f"They differ by {number(difference)} g. V7 asks for equal payloads (p. 27)."
    return (parts.total_g, (source,), note), ""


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
        note = notes.get(quantity, "")
        if quantity == Quantity.MASS:
            values[quantity] = _mass(found.get("takeoff_mass_unloaded"), estimate)
        elif data.get(quantity):
            value, sources, note = data[quantity]
            values[quantity] = OwnValue(quantity, value, "data", sources, note, estimate)
        elif estimate:
            values[quantity] = OwnValue(
                quantity, estimate.value, "estimate", note=note, estimate=estimate
            )
        else:
            values[quantity] = OwnValue(quantity, note=note)
    return values


def as_own(values: dict[str, OwnValue]) -> Own:
    """For the formula: what nobody has stays `None`, never 0."""
    numbers = {q: one.value for q, one in values.items() if q != "autonomous"}
    autonomous = values["autonomous"].value
    autonomous = None if autonomous is None else autonomous == 1
    return Own(**numbers, autonomous1=autonomous, autonomous2=autonomous)
