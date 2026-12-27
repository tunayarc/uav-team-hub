"""`import_seed`, Milestone 5 part: the prototype's inventory (SPEC §12, D64).

Part types are created, never changed: one that exists already (matched by the seed's id,
kept as `seed_key`, deleted ones too) is left alone with its units, because the team may
have edited it since. The same goes for a part someone already added by hand under the
same name. Every part goes through the checks the forms use, and every problem is
reported before anything is written.
"""

import re
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError

from arch.models import Node

from . import services
from .models import Status

SEED_ID = re.compile(r"i[0-9]{1,6}")
UNIT_LABEL = re.compile(r"#[0-9]{1,6}")  # the unit's seed key is "i6#1"
# The prototype's statuses (D44). The others are the same codes.
STATUSES = {"stock": Status.SPARE, "installed": Status.ON_AIRCRAFT}


class InventorySeedError(ValueError):
    pass


@dataclass
class InventorySeedResult:
    created: list[str] = field(default_factory=list)
    units: int = 0
    existing: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Parsed:
    seed_key: str
    part: services.CheckedPart
    units: list[services.CheckedUnit]


def _messages(error: ValidationError) -> str:
    if not hasattr(error, "error_dict"):
        return " ".join(error.messages)
    return " ".join(f"{name}: {' '.join(found)}" for name, found in error.message_dict.items())


def _strings(entry: dict, names, where: str, problems: list[str]) -> dict:
    out = {}
    for name in names:
        value = entry.get(name, "")
        if not isinstance(value, str):
            problems.append(f"{where}: `{name}` must be text.")
            value = ""
        out[name] = value
    return out


def parse(parts) -> list[Parsed]:
    """Check every part and unit; raise InventorySeedError naming all problems."""
    if not isinstance(parts, list):
        raise InventorySeedError("`inv` must be a list.")
    nodes = {n.key: n for n in Node.objects.live().filter(layer__key="pa").select_related("layer")}
    parsed, seen, names, problems = [], set(), set(), []
    for position, entry in enumerate(parts, start=1):
        if not isinstance(entry, dict):
            problems.append(f"inv[{position}] must be an object.")
            continue
        key = entry.get("id")
        if not isinstance(key, str) or not SEED_ID.fullmatch(key):
            problems.append(f"inv[{position}]: `id` must look like i1, i2, …")
            continue
        where = f"inv[{position}] ({key})"
        if key in seen:
            problems.append(f"{where}: the id appears twice.")
            continue
        seen.add(key)
        found = len(problems)
        text = _strings(
            entry,
            ("cat", "name", "mfr", "kind", "rev", "pa", "ds", "specs", "notes"),
            where,
            problems,
        )
        if text["pa"] and text["pa"] not in nodes:
            problems.append(
                f"{where}: the model has no physical element {text['pa']!r}. Import the model "
                "first (python manage.py import_model data/model.json)."
            )
        units = entry.get("units", [])
        if not isinstance(units, list) or not all(isinstance(u, dict) for u in units):
            problems.append(f"{where}: `units` must be a list of objects.")
            units = []
        if len(problems) > found:
            continue
        try:
            part = services.check_new_part(
                {
                    "category": text["cat"],
                    "name": text["name"],
                    "manufacturer": text["mfr"],
                    "make": text["kind"],
                    "revision": text["rev"],
                    "mass_g": entry.get("mass", ""),
                    "pa_node": nodes.get(text["pa"]),
                    "datasheet_url": text["ds"],
                    "notes": text["notes"],
                },
                text["specs"],
            )
        except ValidationError as error:
            problems.append(f"{where}: {_messages(error)}")
            continue
        identity = (part.fields["name"].lower(), part.fields["revision"])
        if identity in names:
            problems.append(f"{where}: another part has the same name and revision.")
        names.add(identity)
        checked, labels = [], set()
        for unit in units:
            values = _strings(unit, ("label", "status", "notes"), where, problems)
            status = STATUSES.get(values["status"], values["status"])
            if not UNIT_LABEL.fullmatch(values["label"]):
                problems.append(f"{where}: unit labels must look like #1, #2, …")
                continue
            try:
                one = services.check_new_unit(part, values["label"], status, notes=values["notes"])
            except ValidationError as error:
                problems.append(f"{where}, unit {values['label']!r}: {_messages(error)}")
                continue
            if one.fields["label"].lower() in labels:
                problems.append(f"{where}: two units are labelled {one.fields['label']!r}.")
            labels.add(one.fields["label"].lower())
            checked.append(one)
        parsed.append(Parsed(key, part, checked))
    if problems:
        raise InventorySeedError(" ".join(problems))
    return parsed


def apply(parts) -> InventorySeedResult:
    """Create the parts that are not there yet, with their units; audited by the system."""
    result = InventorySeedResult()
    with services.seeding():
        for item in parse(parts):
            if services.is_seeded(item.seed_key):
                result.existing.append(item.seed_key)
            elif services.has_part_named(item.part):
                result.existing.append(item.seed_key)
                result.warnings.append(
                    f"{item.seed_key}: a part named {item.part.fields['name']!r} is already "
                    "there, so the seed's is not added."
                )
            else:
                services.create_seeded_part(item.seed_key, item.part, item.units)
                result.created.append(item.seed_key)
                result.units += len(item.units)
    return result
