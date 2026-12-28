"""How inventory changes read on the Activity page (InventoryConfig.ready)."""

from django.template.defaultfilters import filesizeformat
from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target

from .models import Category, Make, PartType, Source, Status, Unit, revision_label

PART_LABELS = {
    "category": "Category",
    "name": "Name",
    "manufacturer": "Manufacturer",
    "make": "Make or buy",
    "revision": "Revision",
    "mass_g": "Mass per unit",
    "pa_node": "Physical node",
    "datasheet_url": "Datasheet link",
    "specs": "Specs",
    "notes": "Notes",
    "in_use": "In use",
    "not_in_use_note": "Why not in use",
}
FILE_LABELS = {"title": "Title", "source": "Source", "bytes": "Size", "alt": "Description"}
UNIT_LABELS = {
    "label": "Label",
    "status": "Status",
    "serial": "Serial number",
    "cycles": "Charge cycles",
    "notes": "Notes",
}
MOVE_LABELS = {"status": "Status"}  # the rest of a move's payload is for the rule checks
FILE_ACTIONS = {
    Action.IMAGE_ADD: ("added a photo to", "added a photo"),
    Action.IMAGE_DELETE: ("deleted a photo from", "deleted a photo"),
    Action.DOCUMENT_ADD: ("added a document to", "added a document"),
    Action.DOCUMENT_DELETE: ("deleted a document from", "deleted a document"),
}
VERBS = {
    Action.PART_TYPE_CREATE: ("added the part", "added it"),
    Action.PART_TYPE_EDIT: ("edited", "edited it"),
    Action.PART_TYPE_DELETE: ("deleted the part", "deleted it"),
    Action.UNIT_CREATE: ("added the unit", "added it"),
    Action.UNIT_EDIT: ("edited the unit", "edited it"),
    Action.UNIT_DELETE: ("deleted the unit", "deleted it"),
    **FILE_ACTIONS,
}
CODES = {"category": Category, "make": Make, "source": Source, "status": Status}


def _ints(ids):
    return [int(i) for i in ids if i.isdigit()]


def _url(part: PartType) -> str | None:
    return None if part.deleted_at else reverse("inventory-part", args=[part.pk])


def describe_parts(ids, viewer):
    found = PartType.objects.in_bulk(_ints(ids))
    return {str(pk): Target(str(p), _url(p)) for pk, p in found.items()}


def describe_units(ids, viewer):
    found = Unit.objects.select_related("part_type").in_bulk(_ints(ids))
    return {
        str(pk): Target(f"{unit.part_type} {unit.label}", _url(unit.part_type))
        for pk, unit in found.items()
    }


def _value(field, value) -> str:
    if value in (None, "", []):
        return "–"
    if field in CODES:
        return CODES[field](value).label if value in CODES[field].values else str(value)
    if field == "in_use":
        return "Yes" if value else "No"
    if field == "revision":
        return revision_label(str(value))
    if field == "mass_g":
        return f"{value} g"
    if field == "bytes":
        return filesizeformat(value)
    if field == "specs":
        return ", ".join(f"{key}: {text}" for key, text in value)
    return str(value)


def _labels(action: str) -> dict[str, str]:
    if action in FILE_ACTIONS:
        return FILE_LABELS
    if action == Action.UNIT_MOVE:
        return MOVE_LABELS
    return UNIT_LABELS if action.startswith("unit.") else PART_LABELS


def describe_changes(events):
    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        result[event.pk] = [
            (label, _value(key, before.get(key)), _value(key, after.get(key)))
            for key, label in _labels(event.action).items()
            if key in before or key in after
        ]
    return result


def describe_phrases(events):
    result = {}
    for event in events:
        if event.action == Action.UNIT_MOVE:
            old = _value("status", (event.before or {}).get("status"))
            new = _value("status", (event.after or {}).get("status"))
            result[event.pk] = Phrase(
                "moved", f"from {old} to {new}", tag="Inventory", short=f"moved it to {new}"
            )
        elif event.action in VERBS:
            verb, short = VERBS[event.action]
            result[event.pk] = Phrase(verb, tag="Inventory", short=short)
    return result


def register() -> None:
    from audit import targets

    for model, describer in ((PartType, describe_parts), (Unit, describe_units)):
        label = model._meta.label_lower
        targets.register(label, describer)
        targets.register_changes(label, describe_changes)
        targets.register_phrases(label, describe_phrases)
