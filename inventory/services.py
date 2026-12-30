"""Writing and reading the inventory (SPEC §8, §9).

Every write needs a member or admin and runs in one transaction with its audit event. It
locks the part type first and then the unit, photo or document, so the rules that span
both (in use and unit status, the caps on files) hold when two people save at once. A
unit, photo or document is always looked up through its part.

Reads look only at live rows.
"""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, Max, OuterRef, Prefetch, Q, Value
from django.db.models.functions import Lower
from django.utils import timezone

from accounts.models import Role
from arch.models import Node
from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from core.csvfile import to_csv
from core.documents import check_pdf, stored_document
from core.images import check_batch, process_upload, stored_files
from core.text import clean_line, clean_lines, fold
from rules import services as rules

from .mass import Unweighed, aircraft_mass
from .models import (
    LABEL_LENGTH,
    NAME_LENGTH,
    NOT_IN_USE_LENGTH,
    NOTES_LENGTH,
    REVISION_LENGTH,
    SERIAL_LENGTH,
    SPEC_KEY_LENGTH,
    SPEC_VALUE_LENGTH,
    STATUSES_IN_USE,
    TITLE_LENGTH,
    UNIT_NOTES_LENGTH,
    URL_LENGTH,
    Category,
    Make,
    PartDocument,
    PartImage,
    PartType,
    Source,
    SpecRow,
    Status,
    Unit,
)

# The key of the model's measure whose current value the inventory knows (arch.Tpm, in kg).
TAKEOFF_MASS_TPM = "Take-off mass (loaded)"
MAX_SPEC_ROWS = 30
MAX_IMAGES_PER_PART = 6
MAX_DOCUMENTS_PER_PART = 5
MAX_CYCLES = 100_000
MAX_REASON = 500
SEARCH_LENGTH = 100
SEARCH_WORDS = 8

MASS_FORMAT = re.compile(r"[0-9]{1,5}([.,][0-9])?")
LABEL_NUMBER = re.compile(r"#([0-9]{1,6})")


# --- shared by every write ------------------------------------------------------------


def _require_member(actor) -> None:
    if not (actor is not None and actor.is_authenticated and actor.has_role(Role.MEMBER)):
        raise PermissionDenied("Not allowed.")


NAME_TAKEN = "There is already a part with this name and revision."
LABEL_TAKEN = "This part already has a unit with this label."
SERIAL_TAKEN = "This part already has a unit with this serial number."
_UNIQUE = {
    "inventory_part_name_live": {"name": NAME_TAKEN},
    "inventory_unit_label_live": {"label": LABEL_TAKEN},
    "inventory_unit_serial_live": {"serial": SERIAL_TAKEN},
}


@contextmanager
def _write() -> Iterator[None]:
    """One transaction. Two people saving the same name at once: the second gets the same
    message as if the first had been there already."""
    try:
        with transaction.atomic():
            yield
    except IntegrityError as error:
        for constraint, message in _UNIQUE.items():
            if constraint in str(error):
                raise ValidationError(message) from None
        raise


def _text(value, limit: int, name: str, what: str, *, required="", clean=clean_line) -> str:
    """Text without control or invisible characters (audit rows can never be corrected),
    checked; `required` is the message when it is empty."""
    value = clean(value)
    if not value and required:
        raise ValidationError({name: required})
    if len(value) > limit:
        raise ValidationError({name: f"Keep {what} to {limit} characters."})
    return value


def _reason(reason: str, message: str) -> str:
    return _text(reason, MAX_REASON, "reason", "the reason", required=message)


def _locked_part(actor, pk) -> PartType:
    """The part, locked. The role is read again: it may have changed during a long upload
    or while waiting for the lock."""
    _require_member(get_user_model().objects.get(pk=actor.pk))
    try:
        # of=("self",): PostgreSQL cannot lock the optional side of a join (pa_node).
        parts = PartType.objects.live().select_for_update(of=("self",))
        return parts.select_related("pa_node").get(pk=pk)
    except PartType.DoesNotExist:
        raise ValidationError("That part no longer exists. Reload the page.") from None


def _locked_child(model, part: PartType, pk, what: str):
    try:
        return model.objects.live().select_for_update().get(pk=pk, part_type_id=part.pk)
    except model.DoesNotExist:
        raise ValidationError(f"That {what} no longer exists. Reload the page.") from None


def _soft_delete(row, actor, reason: str) -> None:
    row.deleted_at, row.deleted_by, row.delete_reason = timezone.now(), actor, reason
    row.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])


def _changed(before: dict, after: dict) -> tuple[dict, dict]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}


# --- checking what a form or the seed sends ---------------------------------------------


def parse_specs(text: str) -> list[tuple[str, str]]:
    """One "Key: value" per line, split at the first colon; empty lines are skipped."""
    rows = []
    for number, line in enumerate((text or "").splitlines(), start=1):
        if not line.strip():
            continue
        key, colon, value = line.partition(":")
        key, value = clean_line(key), clean_line(value)
        problem = ""
        if not colon:
            problem = 'write it as "Key: value".'
        elif not key:
            problem = "give the value a name."
        elif len(key) > SPEC_KEY_LENGTH or len(value) > SPEC_VALUE_LENGTH:
            problem = (
                f"up to {SPEC_KEY_LENGTH} characters before the colon "
                f"and {SPEC_VALUE_LENGTH} after it."
            )
        if problem:
            raise ValidationError({"specs": f"Line {number}: {problem}"})
        rows.append((key, value))
    if len(rows) > MAX_SPEC_ROWS:
        raise ValidationError({"specs": f"At most {MAX_SPEC_ROWS} lines."})
    return rows


def clean_mass(value) -> Decimal | None:
    """Grams with at most one decimal ("36", "36.5" or "36,5"); None when empty.

    "1,500" is refused rather than read as 1.5 g."""
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    if not MASS_FORMAT.fullmatch(text):
        raise ValidationError(
            {"mass_g": "Enter the mass in grams, like 1500 or 36.5, below 100000."}
        )
    mass = Decimal(text.replace(",", "."))
    if mass <= 0:
        raise ValidationError({"mass_g": "Enter a mass above zero, or leave it empty."})
    return mass


def clean_datasheet_url(value: str) -> str:
    """An https address with a host, and nothing that hides where it leads."""
    url = (value or "").strip()
    if not url:
        return ""
    if len(url) > URL_LENGTH:
        raise ValidationError({"datasheet_url": f"Keep the link to {URL_LENGTH} characters."})
    wrong = ValidationError({"datasheet_url": "Enter a full link that starts with https://."})
    if url[:8].lower() != "https://" or not url.isprintable() or " " in url or "\\" in url:
        raise wrong
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname, parts.port  # a bad port raises ValueError
    except ValueError:
        raise wrong from None
    if not host:
        raise wrong
    if "@" in parts.netloc:
        raise ValidationError({"datasheet_url": "Use a link without a user name or password."})
    return "https" + url[5:]  # the scheme in lower case, as the database check wants it


def _check_node(node, *, keep: int | None) -> Node | None:
    """A live PA node, or the one already linked (it may have been retired since)."""
    if node is None or (isinstance(node, Node) and node.pk == keep):
        return node
    if not isinstance(node, Node) or node.retired_at or node.layer.key != "pa":
        raise ValidationError({"pa_node": "Choose an element of the physical layer."})
    return node


def _clean_part(data: dict, *, keep_node: int | None = None) -> dict:
    """The fields of a part type, checked. Only these keys are read from `data`."""
    out = {
        "category": data.get("category") or "",
        "name": _text(data.get("name"), NAME_LENGTH, "name", "the name", required="Give a name."),
        "manufacturer": _text(
            data.get("manufacturer"), NAME_LENGTH, "manufacturer", "the manufacturer"
        ),
        "make": data.get("make") or Make.COTS.value,
        "revision": _text(data.get("revision"), REVISION_LENGTH, "revision", "the revision"),
        "mass_g": clean_mass(data.get("mass_g")),
        "pa_node": _check_node(data.get("pa_node"), keep=keep_node),
        "datasheet_url": clean_datasheet_url(data.get("datasheet_url")),
        "notes": _text(data.get("notes"), NOTES_LENGTH, "notes", "the notes", clean=clean_lines),
        "in_use": bool(data.get("in_use", True)),
        "not_in_use_note": "",
    }
    if out["category"] not in Category.values:
        raise ValidationError({"category": "Choose a category."})
    if out["make"] not in Make.values:
        raise ValidationError({"make": "Choose Bought or Own design."})
    if out["revision"] and out["make"] != Make.CUSTOM:
        raise ValidationError({"revision": "Only an own design has a revision."})
    if not out["in_use"]:
        out["not_in_use_note"] = _text(
            data.get("not_in_use_note"),
            NOT_IN_USE_LENGTH,
            "not_in_use_note",
            "the note",
            required="Say why this part is not in use.",
        )
    return out


def _check_name_free(name: str, revision: str, *, exclude: int | None = None) -> None:
    """The same comparison as the unique constraint makes, so the two always agree."""
    same = PartType.objects.live().annotate(lower_name=Lower("name"))
    if same.filter(lower_name=Lower(Value(name)), revision=revision).exclude(pk=exclude).exists():
        raise ValidationError({"name": NAME_TAKEN})


# --- what the seed creates (inventory.seed) ----------------------------------------------


@dataclass(frozen=True)
class CheckedPart:
    fields: dict
    specs: list[tuple[str, str]]


@dataclass(frozen=True)
class CheckedUnit:
    fields: dict  # label, serial, notes, cycles, status


def check_new_part(data: dict, specs: str = "") -> CheckedPart:
    """The same checks as `create_part_type`, without writing."""
    return CheckedPart(_clean_part(data), parse_specs(specs))


def check_new_unit(part: CheckedPart, label, status, notes="") -> CheckedUnit:
    """A unit of a part that does not exist yet."""
    unsaved = PartType(**part.fields)
    _check_status(unsaved, status)
    fields = _unit_texts(label, "", notes)
    return CheckedUnit({**fields, "cycles": None, "status": Status(status).value})


@contextmanager
def seeding() -> Iterator[None]:
    """The transaction around a whole seed run; the rules are checked once, at its end."""
    with _write(), rules.batched():
        yield


def is_seeded(seed_key: str) -> bool:
    """Deleted parts count: a part the team removed does not come back."""
    return PartType.objects.filter(seed_key=seed_key).exists()


def has_part_named(part: CheckedPart) -> bool:
    try:
        _check_name_free(part.fields["name"], part.fields["revision"])
    except ValidationError:
        return True
    return False


def create_seeded_part(seed_key: str, checked: CheckedPart, units: list[CheckedUnit]) -> PartType:
    """A part and its units from the seed file. The actor is the system: no role to check.
    Call inside `seeding()`."""
    part = PartType.objects.create(seed_key=seed_key, **checked.fields)
    _write_specs(part, checked.specs)
    event = record(
        actor=None,
        action=Action.PART_TYPE_CREATE,
        target=part,
        after={**part_snapshot(part, checked.specs), "source": "seed"},
    )
    rules.recheck("inventory", event)
    for one in units:
        unit = Unit.objects.create(
            part_type=part, seed_key=f"{seed_key}{one.fields['label']}", **one.fields
        )
        event = record(
            actor=None,
            action=Action.UNIT_CREATE,
            target=unit,
            after={**_unit_snapshot(unit, part), "source": "seed"},
        )
        rules.recheck("inventory", event)
    rebuild_search_text(part)
    return part


# --- the shape of a part and a unit as audit sees them -----------------------------------


def _num(value: Decimal | None) -> str:
    return "" if value is None else format(value.quantize(Decimal("0.1")).normalize(), "f")


def part_snapshot(part: PartType, specs: Iterable[tuple[str, str]]) -> dict:
    """Explicit fields, never `search_text`."""
    return {
        "category": part.category,
        "name": part.name,
        "manufacturer": part.manufacturer,
        "make": part.make,
        "revision": part.revision,
        "mass_g": _num(part.mass_g),
        "pa_node": part.pa_node.key if part.pa_node_id else "",
        "datasheet_url": part.datasheet_url,
        "notes": part.notes,
        "in_use": part.in_use,
        "not_in_use_note": part.not_in_use_note,
        "specs": [list(row) for row in specs],
    }


def _spec_rows(part: PartType) -> list[tuple[str, str]]:
    return [(row.key, row.value) for row in part.specs.all()]


def _identity(unit: Unit, part: PartType) -> dict:
    """What the part-change check of Milestone 3b reads (SPEC §10e): the category and the
    names as they were at that moment."""
    return {
        "label": unit.label,
        "category": part.category,
        "part_type_id": part.pk,
        "part_name": f"{part.name} {part.revision}".strip(),
    }


def _unit_fields(unit: Unit) -> dict:
    return {
        "label": unit.label,
        "serial": unit.serial,
        "notes": unit.notes,
        "cycles": unit.cycles,
    }


def _unit_snapshot(unit: Unit, part: PartType) -> dict:
    return {**_identity(unit, part), **_unit_fields(unit), "status": unit.status}


# --- part types ------------------------------------------------------------------------


def rebuild_search_text(part: PartType) -> None:
    """Fold everything a search finds a part by. Called by every write that changes it."""
    words = [part.name, part.manufacturer, part.revision, part.get_category_display()]
    words += [f"{key} {value}" for key, value in part.specs.values_list("key", "value")]
    words.append(part.notes)
    units = part.units.live().values_list("label", "serial")
    words += [f"{label} {serial}" for label, serial in units]
    part.search_text = fold(" ".join(words))
    PartType.objects.filter(pk=part.pk).update(search_text=part.search_text)


def _write_specs(part: PartType, rows: list[tuple[str, str]]) -> None:
    """Bring the spec rows to `rows` in place, by position (D58)."""
    have = {row.order: row for row in part.specs.all()}
    for order, (key, value) in enumerate(rows):
        row = have.get(order)
        if row is None:
            SpecRow.objects.create(part_type=part, order=order, key=key, value=value)
        elif (row.key, row.value) != (key, value):
            row.key, row.value = key, value
            row.save(update_fields=["key", "value"])
    part.specs.filter(order__gte=len(rows)).delete()


def _apply(row, fields: dict) -> None:
    for name, value in fields.items():
        setattr(row, name, value)


def create_part_type(actor, data: dict, specs: str = "", *, request=None) -> PartType:
    """A new part type. `data`: category, name, manufacturer, make, revision, mass_g,
    pa_node (a Node), datasheet_url, notes, in_use, not_in_use_note. `specs`: the lines."""
    _require_member(actor)
    fields = _clean_part(data)
    rows = parse_specs(specs)
    with _write():
        _check_name_free(fields["name"], fields["revision"])
        part = PartType.objects.create(updated_by=actor, **fields)
        _write_specs(part, rows)
        rebuild_search_text(part)
        event = record(
            actor=actor,
            action=Action.PART_TYPE_CREATE,
            target=part,
            after=part_snapshot(part, rows),
            request=request,
        )
        rules.recheck("inventory", event)
    return part


def update_part_type(actor, pk, data: dict, specs: str = "", *, request=None) -> PartType:
    """Replace the fields and specs of a part type. An unchanged save writes nothing.

    The mass stays as it is unless `data` names it: "Edit part" does not, `set_mass` does."""
    _require_member(actor)
    rows = parse_specs(specs)
    with _write():
        part = _locked_part(actor, pk)
        fields = _clean_part(data, keep_node=part.pa_node_id)
        if "mass_g" not in data:
            del fields["mass_g"]
        _check_name_free(fields["name"], fields["revision"], exclude=part.pk)
        _check_units_allow(part, fields)
        before = part_snapshot(part, _spec_rows(part))
        _apply(part, fields)
        old, new = _changed(before, part_snapshot(part, rows))
        if not new:
            return part
        part.updated_by = actor
        part.save()
        _write_specs(part, rows)
        rebuild_search_text(part)
        event = record(
            actor=actor,
            action=Action.PART_TYPE_EDIT,
            target=part,
            before=old,
            after=new,
            request=request,
        )
        rules.recheck("inventory", event)
    return part


def set_mass(actor, pk, value, *, request=None) -> PartType:
    """What one unit weighed. Empty takes a wrong value back: the part is not weighed then.
    An unchanged save writes nothing."""
    _require_member(actor)
    mass = clean_mass(value)
    with _write():
        part = _locked_part(actor, pk)
        if mass is None and part.mass_g is None:
            raise ValidationError({"mass_g": "Enter the mass in grams, like 1500 or 36.5."})
        if mass == part.mass_g:
            return part
        before = _num(part.mass_g)
        part.mass_g, part.updated_by = mass, actor
        part.save(update_fields=["mass_g", "updated_by", "updated_at"])
        event = record(
            actor=actor,
            action=Action.PART_TYPE_EDIT,
            target=part,
            before={"mass_g": before},
            after={"mass_g": _num(mass)},
            request=request,
        )
        rules.recheck("inventory", event)
    return part


def mass_event(part: PartType) -> AuditEvent | None:
    """The change that gave the part its present mass: who entered it, and when."""
    if part.mass_g is None:
        return None
    events = AuditEvent.objects.select_related("actor").filter(
        target_type=PartType._meta.label_lower,
        target_id=str(part.pk),
        after__has_key="mass_g",
    )
    return events.order_by("-pk").first()


def aircraft_mass_text(part: PartType, units: Iterable[Unit]) -> str:
    """Such as "2 on the aircraft: 2 × 210 g = 420 g"; empty when there is nothing to add up."""
    count = sum(unit.status == Status.ON_AIRCRAFT for unit in units)
    if part.mass_g is None or not count:
        return ""
    one = grams(part.mass_g)
    total = one if count == 1 else f"{count} × {one} = {grams(part.mass_g * count)}"
    return f"{count} on the aircraft: {total}"


def _check_units_allow(part: PartType, fields: dict) -> None:
    """Refuse a change of the part that its live units contradict. `part` is locked."""
    units = part.units.live()
    if not fields["in_use"]:
        used = units.filter(status__in=STATUSES_IN_USE).values_list("label", flat=True)
        if used:
            raise ValidationError(
                {
                    "in_use": "These units are on the aircraft or in ground use. "
                    f"Move them first: {', '.join(used)}."
                }
            )
    leaves_battery = part.category == Category.BATTERY and fields["category"] != Category.BATTERY
    if leaves_battery and units.filter(cycles__isnull=False).exists():
        raise ValidationError(
            {"category": "Clear the cycle counts of its units first: only batteries have them."}
        )


def delete_part_type(actor, pk, reason: str, *, request=None) -> PartType:
    """Soft delete, with a reason. Refused while the part has live units."""
    _require_member(actor)
    reason = _reason(reason, "Say why this part is being deleted.")
    with _write():
        part = _locked_part(actor, pk)
        if part.units.live().exists():
            raise ValidationError("Delete its units first, or mark the part as not in use.")
        before = part_snapshot(part, _spec_rows(part))
        _soft_delete(part, actor, reason)
        event = record(
            actor=actor,
            action=Action.PART_TYPE_DELETE,
            target=part,
            before=before,
            reason=reason,
            request=request,
        )
        rules.recheck("inventory", event)
    return part


# --- units -----------------------------------------------------------------------------


def next_unit_label(part: PartType) -> str:
    """The next "#n". A deleted unit's number is not given to another piece."""
    numbers = [
        int(match[1])
        for label in part.units.values_list("label", flat=True)
        if (match := LABEL_NUMBER.fullmatch(label))
    ]
    return f"#{max(numbers, default=0) + 1}"


def _unit_texts(label, serial, notes) -> dict:
    return {
        "label": _text(label, LABEL_LENGTH, "label", "the label", required="Give a label."),
        "serial": _text(serial, SERIAL_LENGTH, "serial", "the serial number"),
        "notes": _text(notes, UNIT_NOTES_LENGTH, "notes", "the notes"),
    }


def _clean_unit(part: PartType, label, serial, notes, cycles, *, exclude=None) -> dict:
    out = {**_unit_texts(label, serial, notes), "cycles": None}
    if cycles not in (None, ""):
        if part.category != Category.BATTERY:
            raise ValidationError({"cycles": "Only a battery has a cycle count."})
        text = str(cycles).strip()
        if not re.fullmatch(r"[0-9]{1,6}", text) or int(text) > MAX_CYCLES:
            raise ValidationError({"cycles": f"Enter a whole number from 0 to {MAX_CYCLES}."})
        out["cycles"] = int(text)
    others = part.units.live().exclude(pk=exclude)
    others = others.annotate(lower_label=Lower("label"), lower_serial=Lower("serial"))
    if others.filter(lower_label=Lower(Value(out["label"]))).exists():
        raise ValidationError({"label": LABEL_TAKEN})
    if out["serial"] and others.filter(lower_serial=Lower(Value(out["serial"]))).exists():
        raise ValidationError({"serial": SERIAL_TAKEN})
    return out


def _check_status(part: PartType, status: str) -> None:
    if status not in Status.values:
        raise ValidationError({"status": "Choose where the unit is."})
    if status in STATUSES_IN_USE and not part.in_use:
        raise ValidationError(
            {
                "status": f"{part.name} is marked as not in use. Mark it in use before moving "
                f"a unit to {Status(status).label}."
            }
        )


def add_unit(
    actor, part_pk, label="", status=Status.SPARE, serial="", notes="", cycles=None, *, request=None
) -> Unit:
    """A new unit; an empty label becomes the next "#n"."""
    _require_member(actor)
    with _write():
        part = _locked_part(actor, part_pk)
        _check_status(part, status)
        label = (label or "").strip() or next_unit_label(part)
        fields = _clean_unit(part, label, serial, notes, cycles)
        unit = Unit.objects.create(
            part_type=part, status=Status(status).value, updated_by=actor, **fields
        )
        rebuild_search_text(part)
        event = record(
            actor=actor,
            action=Action.UNIT_CREATE,
            target=unit,
            after=_unit_snapshot(unit, part),
            request=request,
        )
        rules.recheck("inventory", event)
    return unit


def update_unit(
    actor, part_pk, unit_pk, label, serial="", notes="", cycles=None, *, request=None
) -> Unit:
    """Edit what a unit says. Its status is changed by `move_unit`."""
    _require_member(actor)
    with _write():
        part = _locked_part(actor, part_pk)
        unit = _locked_child(Unit, part, unit_pk, "unit")
        fields = _clean_unit(part, label, serial, notes, cycles, exclude=unit.pk)
        before = _unit_fields(unit)
        _apply(unit, fields)
        old, new = _changed(before, _unit_fields(unit))
        if not new:
            return unit
        unit.updated_by = actor
        unit.save()
        rebuild_search_text(part)
        event = record(
            actor=actor,
            action=Action.UNIT_EDIT,
            target=unit,
            before=old,
            after=new,
            request=request,
        )
        rules.recheck("inventory", event)
    return unit


def move_unit(actor, part_pk, unit_pk, status, reason="", *, request=None) -> Unit:
    """Change where a unit is. Moving it to where it already is writes nothing."""
    _require_member(actor)
    reason = _text(reason, MAX_REASON, "reason", "the reason")
    with _write():
        part = _locked_part(actor, part_pk)
        unit = _locked_child(Unit, part, unit_pk, "unit")
        if status == unit.status:
            return unit
        _check_status(part, status)
        before = unit.status
        unit.status, unit.updated_by = Status(status).value, actor
        unit.save()
        event = record(
            actor=actor,
            action=Action.UNIT_MOVE,
            target=unit,
            before={"status": before},
            after={"status": unit.status, **_identity(unit, part)},
            reason=reason,
            request=request,
        )
        rules.recheck("inventory", event)
    return unit


def delete_unit(actor, part_pk, unit_pk, reason: str, *, request=None) -> Unit:
    _require_member(actor)
    reason = _reason(reason, "Say why this unit is being deleted.")
    with _write():
        part = _locked_part(actor, part_pk)
        unit = _locked_child(Unit, part, unit_pk, "unit")
        before = _unit_snapshot(unit, part)
        _soft_delete(unit, actor, reason)
        rebuild_search_text(part)
        event = record(
            actor=actor,
            action=Action.UNIT_DELETE,
            target=unit,
            before=before,
            reason=reason,
            request=request,
        )
        rules.recheck("inventory", event)
    return unit


# --- photos and documents ----------------------------------------------------------------


def _image_snapshot(image: PartImage) -> dict:
    return {"image_id": image.pk, "sha256": image.sha256, "alt": image.alt}


def add_photos(actor, part_pk, files, *, request=None) -> list[PartImage]:
    """Photos of a part (core.images). All of them are stored, or none."""
    _require_member(actor)
    files = list(files)
    if not files:
        raise ValidationError({"photos": "Choose a photo."})
    try:
        check_batch(files)
        photos = [process_upload(file) for file in files]  # slow: before any lock is taken
    except ValidationError as error:
        raise ValidationError({"photos": error}) from None
    rows = []
    with stored_files(photos, "parts") as stored, _write():
        part = _locked_part(actor, part_pk)
        have = part.images.live()
        if have.count() + len(photos) > MAX_IMAGES_PER_PART:
            raise ValidationError(
                {"photos": f"A part has at most {MAX_IMAGES_PER_PART} photos. Delete one first."}
            )
        last = have.aggregate(last=Max("order"))["last"]
        first = 0 if last is None else last + 1
        for order, (photo, paths) in enumerate(zip(photos, stored, strict=True), start=first):
            image = PartImage.objects.create(
                part_type=part,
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
                target=part,
                after=_image_snapshot(image),
                request=request,
            )
            rows.append(image)
    return rows


def delete_photo(actor, part_pk, image_pk, reason: str, *, request=None) -> PartImage:
    """Soft delete: the photo is no longer served; its file stays (rule 4)."""
    _require_member(actor)
    reason = _reason(reason, "Say why this photo is being deleted.")
    with _write():
        part = _locked_part(actor, part_pk)
        image = _locked_child(PartImage, part, image_pk, "photo")
        _soft_delete(image, actor, reason)
        record(
            actor=actor,
            action=Action.IMAGE_DELETE,
            target=part,
            before=_image_snapshot(image),
            reason=reason,
            request=request,
        )
    return image


def _document_snapshot(document: PartDocument) -> dict:
    """Without the uploader's file name: audit rows can never be corrected."""
    return {
        "document_id": document.pk,
        "title": document.title,
        "source": document.source,
        "bytes": document.bytes,
        "sha256": document.sha256,
    }


def add_document(actor, part_pk, file, title: str, source: str, *, request=None) -> PartDocument:
    """A datasheet PDF for a part, stored as uploaded (D63)."""
    _require_member(actor)
    title = _text(title, TITLE_LENGTH, "title", "the title", required="Give the document a title.")
    if source not in Source.values:
        raise ValidationError({"source": "Choose Official or Compiled by the team."})
    if file is None:
        raise ValidationError({"file": "Choose a PDF."})
    try:
        pdf = check_pdf(file)
    except ValidationError as error:
        raise ValidationError({"file": error}) from None
    with stored_document(pdf) as path, _write():
        part = _locked_part(actor, part_pk)
        if part.documents.live().count() >= MAX_DOCUMENTS_PER_PART:
            raise ValidationError(
                {
                    "file": f"A part has at most {MAX_DOCUMENTS_PER_PART} documents. "
                    "Delete one first."
                }
            )
        document = PartDocument.objects.create(
            part_type=part,
            title=title,
            source=Source(source).value,
            file=path,
            original_name=pdf.name,
            bytes=pdf.size,
            sha256=pdf.sha256,
            uploaded_by=actor,
        )
        record(
            actor=actor,
            action=Action.DOCUMENT_ADD,
            target=part,
            after=_document_snapshot(document),
            request=request,
        )
    return document


def delete_document(actor, part_pk, document_pk, reason: str, *, request=None) -> PartDocument:
    """Soft delete: the document can no longer be downloaded; its file stays (rule 4)."""
    _require_member(actor)
    reason = _reason(reason, "Say why this document is being deleted.")
    with _write():
        part = _locked_part(actor, part_pk)
        document = _locked_child(PartDocument, part, document_pk, "document")
        _soft_delete(document, actor, reason)
        record(
            actor=actor,
            action=Action.DOCUMENT_DELETE,
            target=part,
            before=_document_snapshot(document),
            reason=reason,
            request=request,
        )
    return document


# --- reading ---------------------------------------------------------------------------


def _live_units() -> Prefetch:
    return Prefetch("units", queryset=Unit.objects.live())


def _live_documents() -> Prefetch:
    return Prefetch("documents", queryset=PartDocument.objects.live())


def to_verify(part: PartType) -> list[str]:
    """What the team still has to find out: "mass", "datasheet", "manufacturer".

    A link or a live document counts as the datasheet (D63). Prefetch `documents` when
    this is called for many parts; `parts_to_verify` is the same rule as a query."""
    missing = []
    if part.mass_g is None:
        missing.append("mass")
    if not part.datasheet_url and all(d.deleted_at for d in part.documents.all()):
        missing.append("datasheet")
    if not part.manufacturer:
        missing.append("manufacturer")
    return missing


def parts_to_verify(parts):
    """The parts in use for which `to_verify` names something. A part that is not in use
    is not counted or listed; its own page still says what is missing."""
    documents = PartDocument.objects.live().filter(part_type=OuterRef("pk"))
    return parts.filter(in_use=True).filter(
        Q(mass_g__isnull=True) | Q(manufacturer="") | (Q(datasheet_url="") & ~Exists(documents))
    )


def grams(value: Decimal) -> str:
    """ "1,840 g", or "1,840.5 g" when there is a decimal. The space never breaks."""
    return f"{value.quantize(Decimal('0.1')):,f}".removesuffix(".0") + "\u00a0g"


def grams_input(value: Decimal) -> str:
    """As it is typed into a field: "1840.5"."""
    return _num(value)


def kilograms(value: Decimal) -> str:
    """In kg, with as many decimals as the grams have (at most four)."""
    text = f"{value / 1000:.4f}".rstrip("0").rstrip(".")
    return f"{text} kg"


def status_counts_text(counts: dict[str, int]) -> str:
    """Such as "2 on aircraft · 1 spare", in the order of the status codes."""
    found = [f"{counts[c]} {label.lower()}" for c, label in Status.choices if counts.get(c)]
    return " · ".join(found) or "No units"


def unit_summary(units) -> str:
    return status_counts_text(Counter(unit.status for unit in units))


@dataclass(frozen=True)
class MassBudget:
    """The weighed mass on the aircraft against the limit.

    While a part on the aircraft is not weighed (`complete` is False), the real mass is at
    least `total_g` and the real margin at most `margin_g`: say so wherever they are shown."""

    total_g: Decimal
    units: int
    unweighed: list[Unweighed]
    limit_g: Decimal | None = None  # None: `no_limit` says why
    rulebook: str = ""  # the version the limit comes from, such as "2026 V7"

    @property
    def no_limit(self) -> str:
        return f"{self.rulebook} has no mass limit" if self.rulebook else "No rulebook is active"

    @property
    def margin_g(self) -> Decimal | None:
        return None if self.limit_g is None else self.limit_g - self.total_g

    @property
    def complete(self) -> bool:
        return not self.unweighed

    @property
    def over(self) -> bool:
        return self.limit_g is not None and self.total_g > self.limit_g

    @property
    def mass_text(self) -> str:
        limit = "" if self.limit_g is None else f" of {grams(self.limit_g)}"
        if self.complete:
            return f"{grams(self.total_g)}{limit}"
        return f"Mass: at least {grams(self.total_g)}{limit}"

    @property
    def margin_text(self) -> str:
        """The limit is an elimination rule, so while a part is not weighed this never
        sounds better than it can be."""
        if self.limit_g is None:
            return self.no_limit
        if self.over:
            over_by = grams(-self.margin_g)
            if self.complete:
                return f"Over the limit by {over_by}"
            return f"Margin: over the limit by at least {over_by}"
        if self.complete:
            return f"Margin {grams(self.margin_g)}"
        return f"Margin: at most {grams(self.margin_g)}"

    @property
    def kg_text(self) -> str:
        """For the model's take-off mass measure, with the same care as `margin_text`."""
        mass = kilograms(self.total_g)
        if self.limit_g is None:
            note = self.no_limit[:1].lower() + self.no_limit[1:]
            return f"{mass if self.complete else f'At least {mass}'}, {note}"
        margin = kilograms(abs(self.margin_g))
        if self.complete:
            over = f"over the limit by {margin}" if self.over else f"margin {margin}"
            return f"{mass}, {over}"
        over = f"over the limit by at least {margin}" if self.over else f"margin at most {margin}"
        return f"At least {mass}, {over}"

    def _percent(self, value: Decimal) -> str:
        """Of the bar's length: the limit, or the mass when that is more."""
        return f"{value * 100 / max(self.limit_g, self.total_g):.1f}%"

    @property
    def fill_percent(self) -> str:
        return self._percent(self.total_g)

    @property
    def limit_percent(self) -> str:
        return self._percent(self.limit_g)


def mass_budget() -> MassBudget:
    """Against the limit of the active rulebook."""
    mass, limit = aircraft_mass(), rules.mass_limit()
    return MassBudget(mass.total_g, mass.units, mass.unweighed, limit.grams, limit.rulebook)


@dataclass(frozen=True)
class ComponentRow:
    part: PartType
    counts: dict[str, int]  # {status code: units}, every status present

    @property
    def units_text(self) -> str:
        return status_counts_text(self.counts)

    @property
    def mass_text(self) -> str:
        return "Not weighed" if self.part.mass_g is None else grams(self.part.mass_g)

    @property
    def on_aircraft_text(self) -> str:
        if not self.counts[Status.ON_AIRCRAFT]:
            return "–"
        mass = self.mass_on_aircraft_g
        return "Not weighed" if mass is None else grams(mass)

    @property
    def mass_on_aircraft_g(self) -> Decimal | None:
        """None while the part is not weighed."""
        if self.part.mass_g is None:
            return None
        return self.part.mass_g * self.counts[Status.ON_AIRCRAFT]


@dataclass(frozen=True)
class ComponentList:
    on_aircraft: list[ComponentRow] = field(default_factory=list)
    ground: list[ComponentRow] = field(default_factory=list)


def component_list() -> ComponentList:
    """The parts in use: those with a unit on the aircraft, then those used on the ground."""
    result = ComponentList()
    parts = PartType.objects.live().filter(in_use=True).prefetch_related(_live_units())
    # Sorted here: databases order Turkish letters differently, and the export must not change.
    for part in sorted(parts, key=lambda p: (p.category, fold(p.name), p.name, p.pk)):
        found = Counter(unit.status for unit in part.units.all())
        row = ComponentRow(part, {status: found[status] for status in Status.values})
        if row.counts[Status.ON_AIRCRAFT]:
            result.on_aircraft.append(row)
        elif row.counts[Status.GROUND]:
            result.ground.append(row)
    return result


def components_csv(components: ComponentList) -> str:
    """The component list as CSV (core.csvfile)."""
    header = ["Group", "Category", "Part", "Manufacturer", "Make", "Revision"]
    header += [f"Units: {label}" for label in Status.labels]
    header += ["Mass per unit (g)", "Mass on aircraft (g)"]
    groups = (("On aircraft", components.on_aircraft), ("Ground equipment", components.ground))
    rows = [
        [group, part.get_category_display(), part.name, part.manufacturer]
        + [part.get_make_display(), part.revision]
        + [row.counts[status] for status in Status.values]
        + [_num(part.mass_g), _num(row.mass_on_aircraft_g)]
        for group, found in groups
        for row in found
        for part in [row.part]
    ]
    return to_csv(header, rows)


def inventory_csv() -> str:
    """Every live part type with its unit counts, for the export (SPEC §10). No notes, specs,
    links or units one by one: they are free text nobody checked for the public (D89)."""
    header = ["Part", "Category", "Name", "Manufacturer", "Make", "Revision", "Element", "In use"]
    header += [f"Units: {label}" for label in Status.labels]
    header += ["Mass per unit (g)"]
    parts = PartType.objects.live().select_related("pa_node").prefetch_related(_live_units())
    rows = []
    for part in parts.order_by("pk"):
        found = Counter(unit.status for unit in part.units.all())
        rows.append(
            [part.pk, part.get_category_display(), part.name, part.manufacturer]
            + [part.get_make_display(), part.revision]
            + [part.pa_node.key if part.pa_node else "", "yes" if part.in_use else "no"]
            + [found[status] for status in Status.values]
            + [_num(part.mass_g)]
        )
    return to_csv(header, rows)


def _live_images() -> Prefetch:
    return Prefetch("images", queryset=PartImage.objects.live())


def match_words(parts, words: list[str]):
    """The parts that every folded word finds. "Rev B" is how a revision is shown but
    only "B" is stored, so "rev" also finds any part that has a revision."""
    for word in words:
        found = Q(search_text__contains=word)
        if word == "rev":
            found |= ~Q(revision="")
        parts = parts.filter(found)
    return parts


def filter_parts(data: dict):
    """Live parts matching the cleaned filter `data`, with their live units, documents and
    photos and their specs loaded.

    Keys, all optional: category, status (a unit has it), in_use (True or False),
    to_verify (True), q."""
    parts = PartType.objects.live()
    if data.get("category"):
        parts = parts.filter(category=data["category"])
    if data.get("status"):
        units = Unit.objects.live().filter(part_type=OuterRef("pk"), status=data["status"])
        parts = parts.filter(Exists(units))
    if data.get("in_use") is not None:
        parts = parts.filter(in_use=data["in_use"])
    if data.get("to_verify"):
        parts = parts_to_verify(parts)
    parts = match_words(parts, fold((data.get("q") or "")[:SEARCH_LENGTH]).split()[:SEARCH_WORDS])
    return parts.select_related("pa_node").prefetch_related(
        _live_units(), _live_documents(), _live_images(), "specs"
    )


def parts_for_node(node: Node):
    return PartType.objects.live().filter(pa_node=node)


def part_counts_by_node() -> dict[int, int]:
    """{node pk: number of live part types linked to it}."""
    rows = PartType.objects.live().filter(pa_node__isnull=False).order_by()
    return dict(rows.values_list("pa_node").annotate(n=Count("pk")))
