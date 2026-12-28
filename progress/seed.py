"""`import_seed`, Milestone 3 part: the prototype's ticks and extra items.

The prototype stored a tick as a date with no person, so a seeded tick has no
`checked_by` and is shown as "imported" (D53). A tick is set only on an item that
is not ticked yet, and the seed never unticks: running it again changes nothing.
The log (`log`) is imported by `logbook.seed` and the inventory (`inv`) by
`inventory.seed`; all of it in one transaction.
"""

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from audit.actions import Action
from audit.services import record
from inventory import seed as inventory_seed
from logbook import seed as log_seed
from rules import services as rules

from .models import ITEM_TEXT_MAX, Item, Origin, Phase

SEED_TIME = time(12, 0)  # a seeded date becomes noon local time on that day


class SeedFileError(ValueError):
    pass


@dataclass
class SeedResult:
    ticked: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    logged: list[str] = field(default_factory=list)
    log_existing: list[str] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)
    units: int = 0
    parts_existing: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load(path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SeedFileError(f"Not a UTF-8 JSON file: {exc}") from None
    if not isinstance(data, dict):
        raise SeedFileError("The seed file must be a JSON object.")
    return data


def apply(data: dict, *, actor=None) -> SeedResult:
    result = SeedResult()
    checks = data.get("checks", {})
    extra = data.get("extra", [])
    if not isinstance(checks, dict) or not isinstance(extra, list):
        raise SeedFileError("`checks` must be an object and `extra` a list.")
    if extra and actor is None:
        raise SeedFileError("The seed has extra items: give --actor, the admin who adds them.")
    log_entries = data.get("log", [])
    log_seed.parse(log_entries)  # check the whole log and inventory before anything is written
    parts = data.get("inv", [])
    inventory_seed.parse(parts)
    with transaction.atomic(), rules.batched():
        for key, day in sorted(checks.items()):
            try:
                when = timezone.make_aware(datetime.combine(date.fromisoformat(day), SEED_TIME))
            except (TypeError, ValueError):
                raise SeedFileError(f"checks[{key!r}]: {day!r} is not a date.") from None
            item = Item.objects.live().filter(key=key).first()
            if item is None:
                result.unknown.append(key)
                continue
            changed = Item.objects.filter(
                pk=item.pk,
                checked_at__isnull=True,
                deleted_at__isnull=True,
                retired_at__isnull=True,
            ).update(checked_at=when, checked_by=None)
            if not changed:
                result.already.append(key)
                continue
            item.refresh_from_db()
            record(
                actor=actor,
                action=Action.PROGRESS_TICK,
                target=item,
                after={"checked_at": when.isoformat(), "source": "seed"},
            )
            result.ticked.append(key)
        for entry in extra:
            phase = (
                Phase.objects.live().filter(key=entry.get("p")).first()
                if isinstance(entry, dict)
                else None
            )
            text = (entry.get("t") or "").strip()[:ITEM_TEXT_MAX] if isinstance(entry, dict) else ""
            if phase is None or not text:
                result.unknown.append(str(entry)[:60])
                continue
            if Item.objects.live().filter(origin=Origin.TEAM, phase=phase, text=text).exists():
                continue
            item = Item.objects.create(
                phase=phase, text=text, origin=Origin.TEAM, created_by=actor, order=999
            )
            record(
                actor=actor,
                action=Action.PROGRESS_ITEM_ADD,
                target=item,
                after={"phase": phase.key, "text": text, "source": "seed"},
            )
            result.added.append(text)
        logged = log_seed.apply(log_entries)
        result.logged, result.log_existing = logged.created, logged.existing
        stocked = inventory_seed.apply(parts)
        result.parts, result.units = stocked.created, stocked.units
        result.parts_existing, result.warnings = stocked.existing, stocked.warnings
    return result
