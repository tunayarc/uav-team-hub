"""Writing and reading the project log (SPEC §6, §7, §10e).

Every write needs a member or admin, runs in one transaction with its audit event, and
re-checks who the author is after taking the row's lock. The children of an entry
(results, measurements, other values) are updated in place: results by capability,
measurements and other values by position, and only the surplus rows are removed (D58).
Reads (`latest_capability_results`, `capability_stats`, `this_week`, `filter_entries`)
only look at live entries.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from accounts.models import Role
from arch.models import Capability, Node
from audit.actions import Action
from audit.services import record
from core.csvfile import to_csv
from core.images import check_batch, process_upload, stored_files
from core.text import detect_language, fold
from rules import services as rules

from .models import (
    CONFIG_MAX,
    INFO_KEY_MAX,
    INFO_UNIT_MAX,
    INFO_VALUE_MAX,
    MAX_ROWS,
    NOT_TRIED,
    RESULT_STATUS,
    TEXT_MAX,
    TITLE_MAX,
    CapabilityResult,
    EntryType,
    InfoRow,
    Lang,
    LogEntry,
    LogImage,
    Measurement,
    MeasurementType,
    Result,
    TestRules,
)

CODE_FORMAT = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
VALUE_STEP = Decimal("0.001")
SEARCH_WORDS = 8
SEARCH_LENGTH = 100
NEEDS_A_RESULT = (
    "A test entry needs at least one result. Tap a capability to set Success, Partial or Failed."
)
# Such an entry would stay "the latest" for the rule checks until that day (D72).
FUTURE_DATE = "This date is in the future. Enter the date it happened."

MAX_IMAGES_PER_ENTRY = 6


# --- who may do what --------------------------------------------------------


def _require(actor, role) -> None:
    if not (actor is not None and actor.is_authenticated and actor.has_role(role)):
        raise PermissionDenied("Not allowed.")


def can_edit(actor, entry: LogEntry) -> bool:
    """The author (still a member), or an admin. A seeded entry has no author."""
    if actor is None or not actor.is_authenticated:
        return False
    if actor.has_role(Role.ADMIN):
        return True
    return (
        actor.has_role(Role.MEMBER) and entry.author_id is not None and entry.author_id == actor.pk
    )


def is_author(actor, entry: LogEntry) -> bool:
    return entry.author_id is not None and entry.author_id == actor.pk


# --- the shape of an entry as audit sees it --------------------------------------


def _num(value: Decimal) -> str:
    return format(value.quantize(VALUE_STEP).normalize(), "f")


def snapshot(entry: LogEntry, results: dict, measurements: list, info: list) -> dict:
    """What the audit trail records: explicit fields, never `search_text`."""
    return {
        "date": entry.date.isoformat() if isinstance(entry.date, date) else str(entry.date),
        "type": entry.type,
        "title": entry.title,
        "text": entry.text,
        "configuration": entry.configuration,
        "node": entry.node.key if entry.node_id else "",
        "lang": entry.lang,
        "subteam": entry.subteam,
        "is_flight": entry.is_flight,
        "in_export": entry.in_export,
        "results": dict(sorted(results.items())),
        "measurements": [{"type": code, "value": _num(value)} for code, value in measurements],
        "info": [list(row) for row in info],
    }


def _current(entry: LogEntry):
    """(results, measurements, info) of a saved entry, as plain values."""
    results = {r.capability.key: r.result for r in entry.results.select_related("capability")}
    measurements = [(m.type.code, m.value) for m in entry.measurements.select_related("type")]
    info = [(i.key, i.value, i.unit) for i in entry.info_rows.all()]
    return results, measurements, info


def entry_snapshot(entry: LogEntry) -> dict:
    return snapshot(entry, *_current(entry))


def _changed(before: dict, after: dict) -> tuple[dict, dict]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}


# --- validating what a form sends ---------------------------------------------


@dataclass
class Rows:
    """The children an entry should have after the save."""

    results: list  # [(Capability, result code)]
    measurements: list  # [(MeasurementType, Decimal)]
    info: list  # [(key, value, unit)]


def _clean_rows(entry_type: str, is_flight: bool, results, measurements, info, *, keep=()) -> Rows:
    """Check the children. `keep` holds the codes of measurement types already on the entry,
    which stay allowed when retired."""
    results, measurements, info = list(results or []), list(measurements or []), list(info or [])
    if entry_type != EntryType.TEST and (results or measurements or is_flight):
        raise ValidationError(
            "Results, measurements and Flight belong to test entries. Change the type to Test."
        )
    if entry_type == EntryType.TEST and not results:
        raise ValidationError(NEEDS_A_RESULT)
    if len(results) > MAX_ROWS or len(measurements) > MAX_ROWS or len(info) > MAX_ROWS:
        raise ValidationError(f"At most {MAX_ROWS} rows of each kind.")
    seen = set()
    for capability, result in results:
        if capability.pk in seen:
            raise ValidationError(f"{capability.label} has two results. Keep one.")
        seen.add(capability.pk)
        if capability.retired_at:
            raise ValidationError(f"{capability.label} is no longer in the model.")
        if result not in Result.values:
            raise ValidationError("Choose Success, Partial or Failed.")
    for kind, value in measurements:
        if kind.retired_at and kind.code not in keep:
            raise ValidationError(f"{kind.label} is retired. Choose another type.")
        try:
            number = Decimal(value)
        except (InvalidOperation, TypeError):
            raise ValidationError(f"{kind.label}: enter a number.") from None
        if not number.is_finite() or number < 0:
            raise ValidationError(f"{kind.label}: enter a number of zero or more.")
        if number.quantize(VALUE_STEP) != number or abs(number) >= Decimal(10) ** 9:
            raise ValidationError(f"{kind.label}: up to 3 decimals and 9 digits.")
    cleaned_info = []
    for key, value, unit in info:
        key, value, unit = (key or "").strip(), (value or "").strip(), (unit or "").strip()
        if not (key or value or unit):
            continue
        if not key:
            raise ValidationError("Give each other value a name.")
        if len(key) > INFO_KEY_MAX or len(value) > INFO_VALUE_MAX or len(unit) > INFO_UNIT_MAX:
            raise ValidationError("An other value is too long.")
        cleaned_info.append((key, value, unit))
    return Rows(results, [(k, Decimal(v)) for k, v in measurements], cleaned_info)


def _clean_entry(data: dict) -> dict:
    """Trim and check the fields of the entry itself; returns the cleaned dict."""
    out = dict(data)
    out["title"] = (data.get("title") or "").strip()
    out["text"] = (data.get("text") or "").strip()
    out["configuration"] = (data.get("configuration") or "").strip()
    out["subteam"] = data.get("subteam") or ""
    out["is_flight"] = bool(data.get("is_flight"))
    out["in_export"] = bool(data.get("in_export"))  # never exported unless somebody says so
    if not out["title"]:
        raise ValidationError({"title": "Give the entry a title."})
    if len(out["title"]) > TITLE_MAX:
        raise ValidationError({"title": f"Keep the title to {TITLE_MAX} characters."})
    if len(out["text"]) > TEXT_MAX:
        raise ValidationError({"text": f"Keep the text to {TEXT_MAX} characters."})
    if len(out["configuration"]) > CONFIG_MAX:
        raise ValidationError({"configuration": f"Keep it to {CONFIG_MAX} characters."})
    if out.get("type") not in EntryType.values:
        raise ValidationError({"type": "Choose the kind of entry."})
    if not isinstance(out.get("date"), date):
        raise ValidationError({"date": "Enter the date it happened."})
    if out["date"] > timezone.localdate():
        raise ValidationError({"date": FUTURE_DATE})
    if out.get("node") is not None and (
        not isinstance(out["node"], Node) or out["node"].retired_at
    ):
        raise ValidationError({"node": "Choose an element of the model."})
    lang = out.get("lang") or ""
    if lang and lang not in Lang.values:
        raise ValidationError({"lang": "Choose English or Turkish."})
    out["lang"] = lang
    return out


def _apply(entry: LogEntry, data: dict) -> None:
    entry.date, entry.type = data["date"], data["type"]
    entry.title, entry.text, entry.configuration = (
        data["title"],
        data["text"],
        data["configuration"],
    )
    entry.node = data.get("node")
    entry.subteam = data["subteam"]
    entry.is_flight = data["is_flight"] and data["type"] == EntryType.TEST
    entry.in_export = data["in_export"]
    if data["lang"]:
        entry.lang, entry.lang_manual = data["lang"], True
    elif not entry.lang_manual or not entry.pk:
        entry.lang, entry.lang_manual = detect_language(f"{entry.title} {entry.text}"), False
    entry.search_text = fold(f"{entry.title} {entry.text} {entry.configuration}")
    entry.full_clean(exclude=["author", "deleted_by", "updated_by", "seed_key"])


def _result_dict(rows: Rows) -> dict:
    return {c.key: r for c, r in rows.results}


def _meas_list(rows: Rows) -> list:
    return [(k.code, v) for k, v in rows.measurements]


# --- writing entries ----------------------------------------------------------


# --- photos -----------------------------------------------------------------


def _processed(files) -> list:
    """Re-encoded photos (slow, so before any lock is taken)."""
    try:
        check_batch(files)
        return [process_upload(file) for file in files]
    except ValidationError as error:
        raise ValidationError({"photos": error}) from None


def _image_snapshot(image: LogImage) -> dict:
    return {"image_id": image.pk, "sha256": image.sha256, "alt": image.alt}


def _attach(actor, entry: LogEntry, photos, stored, request) -> None:
    """Rows and audit events for photos already on disk; the caller holds the entry."""
    if not photos:
        return
    have = entry.images.live()
    if have.count() + len(photos) > MAX_IMAGES_PER_ENTRY:
        raise ValidationError(
            {"photos": f"An entry has at most {MAX_IMAGES_PER_ENTRY} photos. Delete one first."}
        )
    last = have.aggregate(last=Max("order"))["last"]
    first = 0 if last is None else last + 1
    for order, (photo, paths) in enumerate(zip(photos, stored, strict=True), start=first):
        image = LogImage.objects.create(
            entry=entry,
            file=paths.file,
            thumb=paths.thumb,
            width=photo.width,
            height=photo.height,
            bytes=photo.size,
            sha256=photo.sha256,
            order=order,
            uploaded_by=actor,
        )
        record(
            actor=actor,
            action=Action.IMAGE_ADD,
            target=entry,
            after=_image_snapshot(image),
            request=request,
        )


def delete_image(actor, pk, image_pk, reason: str, *, request=None) -> LogImage:
    """Soft delete: the photo is no longer served; its file stays (rule 4)."""
    _require(actor, Role.MEMBER)
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Say why this photo is being deleted."})
    with transaction.atomic():
        entry = _locked(pk)
        if not can_edit(actor, entry):
            raise PermissionDenied("Only the author or an admin can delete this photo.")
        image = entry.images.live().filter(pk=image_pk).first()
        if image is None:
            raise ValidationError("That photo no longer exists. Reload the page.")
        image.deleted_at, image.deleted_by, image.delete_reason = timezone.now(), actor, reason
        image.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])
        record(
            actor=actor,
            action=Action.IMAGE_DELETE,
            target=entry,
            before=_image_snapshot(image),
            reason=reason,
            request=request,
        )
    return image


def create_entry(
    actor, data: dict, results=(), measurements=(), info=(), *, photos=(), request=None
):
    """A new entry by `actor`. `data`: date, type, title, text, configuration, node, subteam,
    lang ("" detects), is_flight, in_export."""
    _require(actor, Role.MEMBER)
    data = _clean_entry(data)
    rows = _clean_rows(data["type"], data["is_flight"], results, measurements, info)
    photos = _processed(list(photos))
    with stored_files(photos, "log") as stored, transaction.atomic():
        entry = LogEntry(author=actor)
        _apply(entry, data)
        entry.save()
        _write_children(entry, rows)
        event = record(
            actor=actor,
            action=Action.LOG_CREATE,
            target=entry,
            after=snapshot(entry, _result_dict(rows), _meas_list(rows), rows.info),
            request=request,
        )
        _attach(actor, entry, photos, stored, request)
        rules.recheck("log", event)
    return entry


def _locked(pk) -> LogEntry:
    try:
        entries = LogEntry.objects.live().select_for_update(of=("self",))
        return entries.select_related("node").get(pk=pk)
    except LogEntry.DoesNotExist:
        raise ValidationError("That entry no longer exists. Reload the page.") from None


def update_entry(
    actor,
    pk,
    data: dict,
    results=(),
    measurements=(),
    info=(),
    reason="",
    *,
    photos=(),
    request=None,
):
    """Edit an entry: its author, or an admin (who must say why when it is not their own)."""
    _require(actor, Role.MEMBER)
    data = _clean_entry(data)
    photos = _processed(list(photos))
    with stored_files(photos, "log") as stored, transaction.atomic():
        entry = _locked(pk)
        if not can_edit(actor, entry):
            raise PermissionDenied("Only the author or an admin can edit this entry.")
        reason = (reason or "").strip()
        if not is_author(actor, entry) and not reason:
            raise ValidationError({"reason": "Say why you are editing someone else's entry."})
        keep = {m.type.code for m in entry.measurements.select_related("type")}
        rows = _clean_rows(data["type"], data["is_flight"], results, measurements, info, keep=keep)
        before = entry_snapshot(entry)
        _apply(entry, data)
        after = snapshot(entry, _result_dict(rows), _meas_list(rows), rows.info)
        _attach(actor, entry, photos, stored, request)
        if before == after:
            return entry
        entry.updated_by = actor
        entry.save()
        _write_children(entry, rows)
        old, new = _changed(before, after)
        event = record(
            actor=actor,
            action=Action.LOG_EDIT,
            target=entry,
            before=old,
            after=new,
            reason=reason,
            request=request,
        )
        rules.recheck("log", event)
    return entry


def _write_children(entry: LogEntry, rows: Rows) -> None:
    """Bring the entry's children to `rows`, keeping the rows that stay (D58)."""
    have = {r.capability_id: r for r in entry.results.all()}
    wanted = set()
    for capability, result in rows.results:
        wanted.add(capability.pk)
        row = have.get(capability.pk)
        if row is None:
            CapabilityResult.objects.create(entry=entry, capability=capability, result=result)
        elif row.result != result:
            row.result = result
            row.save(update_fields=["result"])
    entry.results.exclude(capability_id__in=wanted).delete()

    have_m = {m.order: m for m in entry.measurements.all()}
    for order, (kind, value) in enumerate(rows.measurements):
        row = have_m.get(order)
        if row is None:
            Measurement.objects.create(entry=entry, type=kind, value=value, order=order)
        elif (row.type_id, row.value) != (kind.pk, value):
            row.type, row.value = kind, value
            row.save(update_fields=["type", "value"])
    entry.measurements.filter(order__gte=len(rows.measurements)).delete()

    have_i = {i.order: i for i in entry.info_rows.all()}
    for order, (key, value, unit) in enumerate(rows.info):
        row = have_i.get(order)
        if row is None:
            InfoRow.objects.create(entry=entry, key=key, value=value, unit=unit, order=order)
        elif (row.key, row.value, row.unit) != (key, value, unit):
            row.key, row.value, row.unit = key, value, unit
            row.save(update_fields=["key", "value", "unit"])
    entry.info_rows.filter(order__gte=len(rows.info)).delete()


def delete_entry(actor, pk, reason: str, *, request=None) -> LogEntry:
    """Soft delete, with a reason: by the author or an admin."""
    _require(actor, Role.MEMBER)
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Say why this entry is being deleted."})
    with transaction.atomic():
        entry = _locked(pk)
        if not can_edit(actor, entry):
            raise PermissionDenied("Only the author or an admin can delete this entry.")
        before = entry_snapshot(entry)
        entry.deleted_at, entry.deleted_by, entry.delete_reason = timezone.now(), actor, reason
        entry.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])
        event = record(
            actor=actor,
            action=Action.LOG_DELETE,
            target=entry,
            before=before,
            after=None,
            reason=reason,
            request=request,
        )
        rules.recheck("log", event)
    return entry


# --- the New entry form's starting values ---------------------------------------


def entry_defaults(user, *, type=None, node=None, capability=None) -> dict:
    """Today, the context's type or the user's last one, their subteam, their last test's
    configuration. `type`, `node` (a key) and `capability` (a key) are checked here."""
    mine = LogEntry.objects.live().filter(author=user).order_by("-created_at", "-id")
    last = mine.first()
    last_test = mine.filter(type=EntryType.TEST).first()
    chosen = type if type in EntryType.values else (last.type if last else EntryType.TEST)
    found = Node.objects.live().filter(key=node or "").exclude(kind__in=["grp", "lc"]).first()
    cap = Capability.objects.live().filter(key=capability or "").first()
    if cap and not type:
        chosen = EntryType.TEST
    return {
        "date": timezone.localdate(),
        "type": chosen,
        "subteam": getattr(user, "subteam", "") or "",
        "configuration": last_test.configuration if last_test else "",
        "node": found,
        "capability": cap,
    }


# --- measurement types and the verified rule (admins) -----------------------------


def _code(code: str) -> str:
    code = (code or "").strip().lower()
    if not CODE_FORMAT.match(code):
        raise ValidationError(
            {"code": "Use lowercase letters, digits and underscores, starting with a letter."}
        )
    return code


def _type_fields(label: str, unit: str, order) -> tuple[str, str, int]:
    label, unit = (label or "").strip(), (unit or "").strip()
    if not label or len(label) > 80:
        raise ValidationError({"label": "Give the type a name (up to 80 characters)."})
    if not unit or len(unit) > 20:
        raise ValidationError({"unit": "Give the unit (up to 20 characters)."})
    try:
        order = int(order or 0)
    except (TypeError, ValueError):
        raise ValidationError({"order": "Enter a whole number."}) from None
    if not 0 <= order <= 1000:
        raise ValidationError({"order": "Use a number from 0 to 1000."})
    return label, unit, order


def _type_snapshot(kind: MeasurementType) -> dict:
    return {"code": kind.code, "label": kind.label, "unit": kind.unit, "order": kind.order}


def add_measurement_type(actor, code, label, unit, order=0, *, request=None) -> MeasurementType:
    _require(actor, Role.ADMIN)
    code = _code(code)
    label, unit, order = _type_fields(label, unit, order)
    with transaction.atomic():
        if MeasurementType.objects.filter(code=code).exists():
            raise ValidationError({"code": "There is already a type with this code."})
        if MeasurementType.objects.filter(label__iexact=label).exists():
            raise ValidationError({"label": "There is already a type with this name."})
        kind = MeasurementType.objects.create(code=code, label=label, unit=unit, order=order)
        record(
            actor=actor,
            action=Action.MEASUREMENT_TYPE_CREATE,
            target=kind,
            after=_type_snapshot(kind),
            request=request,
        )
    return kind


def _locked_type(pk) -> MeasurementType:
    """no_key: a rule import that points a new check at the type does not have to wait, so
    the two cannot block each other."""
    return MeasurementType.objects.select_for_update(no_key=True).get(pk=pk)


def edit_measurement_type(actor, pk, label, unit, order=0, *, request=None) -> MeasurementType:
    """Change the label, unit and order. The code is not a parameter: it never changes."""
    _require(actor, Role.ADMIN)
    label, unit, order = _type_fields(label, unit, order)
    with transaction.atomic():
        kind = _locked_type(pk)
        if MeasurementType.objects.filter(label__iexact=label).exclude(pk=pk).exists():
            raise ValidationError({"label": "There is already a type with this name."})
        if unit != kind.unit and (version := rules.version_reading(kind)):
            raise ValidationError(
                {"unit": f"A rule of {version} reads this type in {kind.unit}: keep the unit."}
            )
        before = _type_snapshot(kind)
        kind.label, kind.unit, kind.order = label, unit, order
        old, new = _changed(before, _type_snapshot(kind))
        if not new:
            return kind
        kind.save(update_fields=["label", "unit", "order"])
        record(
            actor=actor,
            action=Action.MEASUREMENT_TYPE_EDIT,
            target=kind,
            before=old,
            after=new,
            request=request,
        )
    return kind


def _set_retired(actor, pk, retire: bool, *, request=None) -> MeasurementType:
    _require(actor, Role.ADMIN)
    with transaction.atomic():
        kind = _locked_type(pk)
        if (kind.retired_at is not None) == retire:
            return kind
        if retire and (version := rules.version_reading(kind)):
            raise ValidationError(f"A rule of {version} reads this type, so it cannot be retired.")
        before = kind.retired_at
        kind.retired_at = timezone.now() if retire else None
        kind.save(update_fields=["retired_at"])
        record(
            actor=actor,
            action=Action.MEASUREMENT_TYPE_RETIRE if retire else Action.MEASUREMENT_TYPE_RESTORE,
            target=kind,
            before={"retired": before is not None},
            after={"retired": retire},
            request=request,
        )
    return kind


def retire_measurement_type(actor, pk, *, request=None):
    return _set_retired(actor, pk, True, request=request)


def restore_measurement_type(actor, pk, *, request=None):
    return _set_retired(actor, pk, False, request=request)


def get_rules() -> TestRules:
    rules, _ = TestRules.objects.get_or_create(pk=1)
    return rules


def set_verified_streak(actor, streak, reason: str, *, request=None) -> TestRules:
    _require(actor, Role.ADMIN)
    try:
        streak = int(streak)
    except (TypeError, ValueError):
        raise ValidationError({"streak": "Enter a whole number from 1 to 20."}) from None
    if not 1 <= streak <= 20:
        raise ValidationError({"streak": "Enter a whole number from 1 to 20."})
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Say why the rule is changing."})
    with transaction.atomic():
        rules = TestRules.objects.select_for_update().get_or_create(pk=1)[0]
        if rules.verified_streak == streak:
            return rules
        before = rules.verified_streak
        rules.verified_streak, rules.updated_by = streak, actor
        rules.save()
        record(
            actor=actor,
            action=Action.ANALYSIS_RULE_CHANGE,
            target=rules,
            before={"verified_streak": before},
            after={"verified_streak": streak},
            reason=reason,
            request=request,
        )
    return rules


# --- reading: results, statistics, the week -----------------------------------------


def latest_capability_results(keys) -> dict[str, str]:
    """{capability key: latest result}: the result on the latest live entry, by entry date and
    then creation order (D59). Capabilities never tried are absent."""
    latest: dict[str, str] = {}
    rows = (
        CapabilityResult.objects.filter(
            entry__deleted_at__isnull=True, capability__key__in=list(keys)
        )
        .order_by("-entry__date", "-entry_id")
        .values_list("capability__key", "result")
    )
    for key, result in rows:
        latest.setdefault(key, result)
    return latest


@dataclass(frozen=True)
class CapStat:
    capability: Capability
    attempts: int
    successes: int
    partials: int
    failures: int
    streak: int
    first_success: date | None
    last_attempt: date | None
    last_result: str
    last_entry_id: int | None
    last_title: str
    verified: bool
    scale: int = 0  # bar length in percent of the most-tried capability (set by the page)

    @property
    def parts(self):
        """[(status class, label, count)] for the S/P/F bar."""
        return [
            ("pass", "Success", self.successes),
            ("partial", "Partial", self.partials),
            ("fail", "Failed", self.failures),
        ]

    @property
    def rate(self) -> int | None:
        """Successes over attempts, in percent; partials count as attempts only."""
        return round(100 * self.successes / self.attempts) if self.attempts else None

    @property
    def tried(self) -> bool:
        return self.attempts > 0

    @property
    def status(self) -> str:
        """The status class and icon of the latest result: pass, partial, fail or todo."""
        return RESULT_STATUS.get(self.last_result, NOT_TRIED)

    @property
    def status_label(self) -> str:
        return Result(self.last_result).label if self.last_result else "Not tried"


def capability_stats(rules: TestRules | None = None) -> list[CapStat]:
    """One row per live capability, from every live entry's results (SPEC §7)."""
    needed = (rules or get_rules()).verified_streak
    by_cap = defaultdict(list)
    rows = (
        CapabilityResult.objects.filter(entry__deleted_at__isnull=True)
        .order_by("entry__date", "entry_id")
        .values_list("capability_id", "result", "entry__date", "entry_id", "entry__title")
    )
    for cap_id, result, day, entry_id, title in rows:
        by_cap[cap_id].append((result, day, entry_id, title))
    stats = []
    for capability in Capability.objects.live():
        attempts = by_cap.get(capability.pk, [])
        streak = 0
        for result, *_ in reversed(attempts):
            if result != Result.SUCCESS:
                break
            streak += 1
        first = next((day for result, day, *_ in attempts if result == Result.SUCCESS), None)
        last = attempts[-1] if attempts else None
        stats.append(
            CapStat(
                capability=capability,
                attempts=len(attempts),
                successes=sum(1 for a in attempts if a[0] == Result.SUCCESS),
                partials=sum(1 for a in attempts if a[0] == Result.PARTIAL),
                failures=sum(1 for a in attempts if a[0] == Result.FAILED),
                streak=streak,
                first_success=first,
                last_attempt=last[1] if last else None,
                last_result=last[0] if last else "",
                last_entry_id=last[2] if last else None,
                last_title=last[3] if last else "",
                verified=streak >= needed,
            )
        )
    return stats


def results_csv(results=None) -> str:
    """One row per capability result, oldest first (SPEC §7). `results`: a queryset of
    `CapabilityResult`; by default those of every live entry."""
    if results is None:
        results = CapabilityResult.objects.filter(entry__deleted_at__isnull=True)
    found = sorted(
        results.select_related("entry", "capability"),
        key=lambda r: (r.entry.date, r.entry_id, r.capability.order, r.capability_id),
    )
    header = ["Entry", "Date", "Title", "Flight", "Configuration"]
    header += ["Capability", "Capability name", "Result"]
    return to_csv(
        header,
        (
            [r.entry_id, r.entry.date.isoformat(), r.entry.title]
            + ["yes" if r.entry.is_flight else "no", r.entry.configuration]
            + [r.capability.key, r.capability.label, r.result]
            for r in found
        ),
    )


@dataclass(frozen=True)
class Summary:
    tests: int
    attempts: int
    successes: int
    rate: int | None
    last_succeeded: int
    capabilities: int
    verified: int


def summary(stats: list[CapStat]) -> Summary:
    attempts = sum(s.attempts for s in stats)
    successes = sum(s.successes for s in stats)
    return Summary(
        tests=LogEntry.objects.live().filter(type=EntryType.TEST).count(),
        attempts=attempts,
        successes=successes,
        rate=round(100 * successes / attempts) if attempts else None,
        last_succeeded=sum(1 for s in stats if s.last_result == Result.SUCCESS),
        capabilities=len(stats),
        verified=sum(1 for s in stats if s.verified),
    )


@dataclass(frozen=True)
class Week:
    start: date
    tests: int
    passed: int
    partial: int
    failed: int
    issues: int


def week_of(day: date) -> tuple[date, date]:
    """Monday and Sunday of the local week holding `day`."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def this_week(today: date | None = None) -> Week:
    start, end = week_of(today or timezone.localdate())
    entries = LogEntry.objects.live().filter(date__range=(start, end))
    counts = defaultdict(int)
    for result in CapabilityResult.objects.filter(entry__in=entries).values_list(
        "result", flat=True
    ):
        counts[result] += 1
    return Week(
        start=start,
        tests=entries.filter(type=EntryType.TEST).count(),
        passed=counts[Result.SUCCESS],
        partial=counts[Result.PARTIAL],
        failed=counts[Result.FAILED],
        issues=entries.filter(type=EntryType.ISSUE).count(),
    )


def search_words(query: str) -> list[str]:
    """The folded words of a search, at most SEARCH_WORDS, from at most SEARCH_LENGTH characters."""
    return fold((query or "")[:SEARCH_LENGTH]).split()[:SEARCH_WORDS]


def filter_entries(data: dict):
    """Live entries matching the cleaned filter `data` (see forms.LogFilterForm), newest first.

    Keys, all optional: type, author (a user pk, or "imported"), lang, capability (a key),
    node (a key), date_from, date_to, q."""
    entries = LogEntry.objects.live()
    if data.get("type"):
        entries = entries.filter(type=data["type"])
    author = data.get("author")
    if author == "imported":
        entries = entries.filter(author__isnull=True)
    elif author:
        entries = entries.filter(author_id=author)
    if data.get("lang"):
        entries = entries.filter(lang=data["lang"])
    if data.get("capability"):
        entries = entries.filter(results__capability__key=data["capability"])
    if data.get("node"):
        entries = entries.filter(node__key=data["node"])
    if data.get("date_from"):
        entries = entries.filter(date__gte=data["date_from"])
    if data.get("date_to"):
        entries = entries.filter(date__lte=data["date_to"])
    q = Q()
    for word in search_words(data.get("q", "")):
        q &= Q(search_text__contains=word)
    return entries.filter(q).distinct().select_related("author", "node__layer")
