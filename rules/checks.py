"""The automatic checks: five types in code, their parameters in `RuleCheck` (SPEC §10b).

Each function reads the site's data and says what it found: `compliant`, `at_risk` or
`not_checked`, with a reason the page can print. Missing data is never compliant. Nothing
here writes; `rules.services.recheck` stores the result and raises the alerts.

"Latest" is by the entry's date and then by which was written last (D59).
"""

from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import models
from django.db.models import Q
from django.utils import timezone

from audit.actions import Action
from audit.models import AuditEvent
from deadlines.models import Deadline
from inventory.mass import aircraft_mass
from inventory.models import Category, PartType, Status, Unit
from logbook.models import CapabilityResult, Measurement, Result

from .models import CheckType, Compliance, RuleCheck, status_on


class Reason(models.TextChoices):
    """Why a check has its status. Codes are stored, the text is for the pages."""

    OK = "ok", "The rule is met"
    OVER = "over", "Over the limit"
    ERROR = "error", "The check could not run"
    NOTHING_FITTED = "nothing_fitted", "Nothing is on the aircraft"
    UNWEIGHED = "unweighed", "A part on the aircraft is not weighed"
    PAYLOADS_MISSING = "payloads_missing", "The payloads are not all on the aircraft"
    HEAVIER_PAYLOAD = "heavier_payload", "A payload that is not on may be heavier"
    NOT_LOGGED = "not_logged", "No measurement is logged"
    OTHER_UNIT = "other_unit", "The measurement has another unit than the rule"
    TOO_FEW = "too_few", "Fewer units on the aircraft than the rule names"
    FAILED = "failed", "The latest result is Failed"
    PARTIAL = "partial", "The latest result is Partial"
    NO_RESULT = "no_result", "No result is logged"
    NOT_IN_MODEL = "not_in_model", "The capability is no longer in the model"
    NO_INSPECTION = "no_inspection", "No inspection date is on the calendar"
    INSPECTION_AHEAD = "inspection_ahead", "The inspection is still to come"
    INSPECTION_TODAY = (
        "inspection_today",
        "The inspection is today: enter the time it was passed on the calendar",
    )
    PART_CHANGED = "part_changed", "A part that was not fitted at the inspection"
    REVISION_CHANGED = "revision_changed", "The revision of a fitted part has changed"
    CHANGED_THAT_DAY = (
        "changed_that_day",
        "A part changed on the day of the inspection: enter the time it was passed on the calendar",
    )
    PART_EDITED = "part_edited", "The name, make or category of a fitted part was edited"
    SPARE_FITTED = "spare_fitted", "A spare of the same kind is fitted"
    CHANGED_BACK = "changed_back", "A different part was fitted and taken off again"
    PART_OFF = "part_off", "An inspected part is off the aircraft"
    DATE_MOVED = "date_moved", "The inspection was moved to after the change"
    REFILED = "refiled", "A part was filed under another category since the alert"


# The data meets the rule now; only what happened before keeps an open alert open. An admin
# may close such an alert as "Record corrected" (D73).
HISTORY = {Reason.CHANGED_BACK, Reason.DATE_MOVED, Reason.REFILED}


@dataclass(frozen=True)
class Inspection:
    """The calendar's mark, in the team's local time. `at` is when it was passed (D74)."""

    day: date
    at: time | None = None

    @property
    def start(self) -> datetime:
        """Changes before this moment came before the inspection."""
        return timezone.make_aware(datetime.combine(self.day, self.at or time.min))

    @property
    def passed(self) -> datetime:
        """Changes from this moment on came after it. Without a time: when the day is over."""
        if self.at is not None:
            return self.start
        return timezone.make_aware(datetime.combine(self.day + timedelta(days=1), time.min))


@dataclass(frozen=True)
class Found:
    status: str
    reason: str
    value: Decimal | None = None
    applies_from: datetime | None = None  # not checked before this moment
    inspection: Inspection | None = None  # the mark it was compared with
    evidence: list = field(default_factory=list)  # [["unit", 12], ...]

    def status_on(self, now: datetime) -> str:
        return status_on(self.status, self.applies_from, now)


def reason_on(reason: str, applies_from: datetime | None, now: datetime) -> str:
    """The reason to show for a stored result at this moment."""
    if applies_from is None or now >= applies_from:
        return reason
    untimed = timezone.localtime(applies_from).time() == time.min
    today = timezone.localdate(applies_from) - timedelta(days=1) == timezone.localdate(now)
    return Reason.INSPECTION_TODAY if untimed and today else Reason.INSPECTION_AHEAD


def _ok(**extra) -> Found:
    return Found(Compliance.COMPLIANT, Reason.OK, **extra)


def _risk(reason, **extra) -> Found:
    return Found(Compliance.AT_RISK, reason, **extra)


def _unknown(reason, **extra) -> Found:
    return Found(Compliance.NOT_CHECKED, reason, **extra)


def live_measurements(today: date):
    """Latest first: by entry date, then the entry typed in last, then the worst value of
    that entry (D59). The rule checks and the score both read through this."""
    return Measurement.objects.filter(
        entry__deleted_at__isnull=True, entry__date__lte=today
    ).order_by("-entry__date", "-entry_id", "-value")


def latest_measurement(type_id: int, today: date) -> Measurement | None:
    return live_measurements(today).filter(type_id=type_id).first()


def live_results(today: date):
    """Latest first, as `live_measurements`."""
    return CapabilityResult.objects.filter(
        entry__deleted_at__isnull=True, entry__date__lte=today
    ).order_by("-entry__date", "-entry_id")


# --- the take-off mass -------------------------------------------------------------------


def _heavier_payloads(category: str, also=()) -> list[int]:
    """Parts on the ground or in the spares that would make the aircraft heavier, or could:
    a payload that is not weighed, or weighs more than one that is on (D69). `also`: parts
    to count as payloads whatever their category is now."""
    rows = list(
        Unit.objects.live()
        .filter(Q(part_type__category=category) | Q(part_type__in=also))
        .filter(part_type__deleted_at__isnull=True)
        .filter(status__in=[Status.ON_AIRCRAFT, Status.GROUND, Status.SPARE])
        .values_list("status", "part_type_id", "part_type__mass_g")
    )
    on = [mass for status, _, mass in rows if status == Status.ON_AIRCRAFT and mass is not None]
    lightest = min(on, default=Decimal(0))
    off = [(part, mass) for status, part, mass in rows if status != Status.ON_AIRCRAFT]
    return sorted({part for part, mass in off if mass is None or mass > lightest})


def _mass_max(check: RuleCheck, today: date) -> Found:
    if check.unit != "g":  # the masses of the parts are in grams
        return _unknown(Reason.OTHER_UNIT)
    parts = aircraft_mass()
    weighing = latest_measurement(check.measurement_type_id, today)
    same_unit = check.measurement_type.unit == check.unit
    weighed = weighing.value if weighing and same_unit else None
    value = parts.total_g if weighed is None else max(parts.total_g, weighed)
    entry = [["entry", weighing.entry_id]] if weighing else []
    if value > check.limit:
        # Even while parts are not weighed: they can only add to it.
        over = entry if weighed is not None and weighed > check.limit else []
        if parts.total_g > check.limit:
            over = over + [["unit", pk] for pk in parts.weighed_units]
        return _risk(Reason.OVER, value=value, evidence=over)
    if not parts.units:
        return _unknown(Reason.NOTHING_FITTED, value=weighed, evidence=entry)
    if parts.unweighed:
        evidence = [["part", one.part_id] for one in parts.unweighed]
        return _unknown(Reason.UNWEIGHED, value=value, evidence=evidence)
    if _on_aircraft(check.category).count() < check.units:
        return _unknown(Reason.PAYLOADS_MISSING, value=value)
    if heavier := _heavier_payloads(check.category):
        evidence = [["part", part] for part in heavier]
        return _unknown(Reason.HEAVIER_PAYLOAD, value=value, evidence=evidence)
    if weighing is None:
        return _unknown(Reason.NOT_LOGGED, value=value)
    if not same_unit:
        return _unknown(Reason.OTHER_UNIT, value=value, evidence=entry)
    return _ok(value=value, evidence=entry)


# --- counts, measurements and capabilities ---------------------------------------------------


def _on_aircraft(category: str):
    return Unit.objects.live().filter(
        status=Status.ON_AIRCRAFT,
        part_type__category=category,
        part_type__deleted_at__isnull=True,
    )


def _unit_count(check: RuleCheck, today: date) -> Found:
    units = list(_on_aircraft(check.category).order_by("pk").values_list("pk", flat=True))
    found = {"value": Decimal(len(units)), "evidence": [["unit", pk] for pk in units]}
    if len(units) > check.units:
        return _risk(Reason.OVER, **found)
    if len(units) < check.units:
        return _unknown(Reason.TOO_FEW, **found)
    return _ok(**found)


def refiled_since(check: RuleCheck, event_pk: int) -> Found | None:
    """Filing a part under another category does not take it off the aircraft (D72). What a
    count or a mass check no longer sees for that reason alone, since the audit event
    `event_pk`; None if there is nothing."""
    edits = AuditEvent.objects.filter(
        pk__gt=event_pk,
        action=Action.PART_TYPE_EDIT,
        target_type=PartType._meta.label_lower,
        before__has_key="category",
    ).order_by("pk")
    first: dict[int, str] = {}  # the category each part had at that event
    for target_id, before in edits.values_list("target_id", "before"):
        first.setdefault(int(target_id), before["category"])
    was = [pk for pk, category in first.items() if category == check.category]
    parts = list(
        PartType.objects.live()
        .filter(pk__in=was)
        .exclude(category=check.category)
        .values_list("pk", flat=True)
    )
    if not parts:
        return None
    if check.type == CheckType.UNIT_COUNT:
        units = Unit.objects.live().filter(status=Status.ON_AIRCRAFT, part_type__in=parts)
        evidence = [["unit", pk] for pk in units.order_by("pk").values_list("pk", flat=True)]
    else:
        evidence = [["part", pk] for pk in _heavier_payloads(check.category, also=parts)]
    return _unknown(Reason.REFILED, evidence=evidence) if evidence else None


def _measurement_max(check: RuleCheck, today: date) -> Found:
    latest = latest_measurement(check.measurement_type_id, today)
    if latest is None:
        return _unknown(Reason.NOT_LOGGED)
    evidence = [["entry", latest.entry_id]]
    if check.measurement_type.unit != check.unit:
        return _unknown(Reason.OTHER_UNIT, evidence=evidence)
    if latest.value > check.limit:
        return _risk(Reason.OVER, value=latest.value, evidence=evidence)
    return _ok(value=latest.value, evidence=evidence)


def _capability(check: RuleCheck, today: date) -> Found:
    if check.capability.retired_at is not None:
        return _unknown(Reason.NOT_IN_MODEL)
    latest = live_results(today).filter(capability_id=check.capability_id).first()
    if latest is None:
        return _unknown(Reason.NO_RESULT)
    evidence = [["entry", latest.entry_id]]
    if latest.result == Result.SUCCESS:
        return _ok(evidence=evidence)
    reason = Reason.PARTIAL if latest.result == Result.PARTIAL else Reason.FAILED
    return _risk(reason, evidence=evidence)


# --- unchanged since the inspection --------------------------------------------------------------

_PART_FIELDS = ("category", "name", "manufacturer", "make", "revision")
_UNIT, _PART = Unit._meta.label_lower, PartType._meta.label_lower
_ACTIONS = [
    Action.UNIT_CREATE,
    Action.UNIT_MOVE,
    Action.UNIT_DELETE,
    Action.PART_TYPE_EDIT,
]


class _Fitted:
    """What is on the aircraft, taken back in time one audit event at a time."""

    def __init__(self):
        rows = Unit.objects.values_list("pk", "part_type_id", "status", "deleted_at")
        self.part_of = {pk: part for pk, part, _, _ in rows}
        self.on = {
            pk for pk, _, status, gone in rows if status == Status.ON_AIRCRAFT and gone is None
        }
        self.parts = {row["pk"]: row for row in PartType.objects.values("pk", *_PART_FIELDS)}

    def undo(self, event: AuditEvent) -> None:
        before, pk = event.before or {}, int(event.target_id)
        if event.action == Action.PART_TYPE_EDIT:
            old = {name: before[name] for name in _PART_FIELDS if name in before}
            self.parts[pk] = {**self.parts[pk], **old}
        elif before.get("status") == Status.ON_AIRCRAFT:  # it was moved off, or deleted
            self.on.add(pk)
        else:  # it was put on, or did not exist
            self.on.discard(pk)

    def moment(self) -> dict[int, dict]:
        """{unit: its part as it was at this moment} for the units on the aircraft."""
        return {pk: self.parts[self.part_of[pk]] for pk in self.on}


def _in(category: str, moment: dict[int, dict]) -> dict[int, dict]:
    return {pk: part for pk, part in moment.items() if part["category"] == category}


def _events_since(start: datetime):
    """What changed units and parts from this moment on, newest first."""
    return AuditEvent.objects.filter(
        target_type__in=[_UNIT, _PART], action__in=_ACTIONS, at__gte=start
    ).order_by("-pk")


def _edited(old: dict, new: dict) -> bool:
    """Writing down a maker that was unknown is not a change of the part."""
    if any(old[name] != new[name] for name in ("name", "make", "category")):
        return True
    return bool(old["manufacturer"]) and old["manufacturer"] != new["manufacturer"]


def unchanged_since(category: str, mark: Inspection) -> Found:
    """The parts of one category on the aircraft now, against those at the inspection: at the
    time it was passed or, without a time, at any moment of its day."""
    fitted = _Fitted()
    parts_now, now = dict(fitted.parts), _in(category, fitted.moment())
    later: dict[int, dict] = {}  # every unit that was fitted after the inspection
    moments = []  # what may have been inspected, latest first: one moment if the time is known
    for event in _events_since(mark.start):
        if event.at >= mark.passed:
            later |= _in(category, fitted.moment())
        else:
            moments.append(fitted.moment())
        fitted.undo(event)
    moments.append(fitted.moment())

    that_day = [_in(category, moment) for moment in moments]
    inspected: dict[int, dict] = {}
    for moment in reversed(that_day):
        inspected |= moment
    # Parts fitted then under any category: one that was filed under another category since
    # was there all the time.
    there = {part["pk"] for moment in moments for part in moment.values()}
    parts = {part["pk"] for part in inspected.values()}
    revisions = {(part["pk"], part["revision"]) for m in moments for part in m.values()}

    def about(units):
        return {"evidence": [["unit", pk] for pk in sorted(units)]}

    if new := [pk for pk, part in now.items() if part["pk"] not in there]:
        return _risk(Reason.PART_CHANGED, **about(new))
    if changed := [
        pk for pk, part in now.items() if (part["pk"], part["revision"]) not in revisions
    ]:
        return _risk(Reason.REVISION_CHANGED, **about(changed))
    if any(moment != that_day[0] for moment in that_day):
        return _unknown(Reason.CHANGED_THAT_DAY)
    edited = {pk for pk, part in inspected.items() if _edited(part, parts_now[part["pk"]])}
    edited |= {pk for pk, part in now.items() if part["pk"] not in parts}
    if edited:
        return _unknown(Reason.PART_EDITED, **about(edited))
    if spares := now.keys() - inspected.keys():
        return _unknown(Reason.SPARE_FITTED, **about(spares))
    if off := inspected.keys() - now.keys():
        return _unknown(Reason.PART_OFF, **about(off))
    if not now:
        return _unknown(Reason.NOTHING_FITTED)
    # Last: it says that everything else is as it was inspected (HISTORY).
    if back := [pk for pk, part in later.items() if part["pk"] not in there]:
        return _unknown(Reason.CHANGED_BACK, **about(back))
    return _ok(**about(now))


def inspection() -> Inspection | None:
    row = Deadline.objects.live().filter(is_inspection=True).first()
    return Inspection(row.start_date, row.time) if row else None


def _unchanged(check: RuleCheck, today: date) -> Found:
    mark = inspection()
    if mark is None:
        return _unknown(Reason.NO_INSPECTION)
    found = unchanged_since(check.category, mark)
    return replace(found, applies_from=mark.passed, inspection=mark)


_TYPES = {
    CheckType.MASS_MAX: _mass_max,
    CheckType.UNIT_COUNT: _unit_count,
    CheckType.MEASUREMENT_MAX: _measurement_max,
    CheckType.CAPABILITY: _capability,
    CheckType.UNCHANGED: _unchanged,
}


def run(check: RuleCheck, today: date) -> Found:
    """`check` with its measurement type and capability loaded."""
    return _TYPES[CheckType(check.type)](check, today)


def limit_of(check: RuleCheck) -> Decimal | None:
    if check.type == CheckType.UNIT_COUNT:
        return Decimal(check.units)
    return check.limit


def subject(check: RuleCheck) -> str:
    """What the check is about, in English: "Take-off mass", "Failsafe (≤ 5 s)"."""
    if check.type == CheckType.MASS_MAX:
        return "Take-off mass"
    if check.type == CheckType.MEASUREMENT_MAX:
        return check.measurement_type.label
    if check.type == CheckType.CAPABILITY:
        return check.capability.label
    label = Category(check.category).label
    if check.type == CheckType.UNIT_COUNT:
        return f"{label} units on the aircraft"
    return f"{label} since the inspection"
