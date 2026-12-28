"""`import_seed`, Milestone 4 part: the prototype's log entries (SPEC §12).

Entries are created, never changed: one that exists already (matched by the seed's id,
kept as `seed_key`) is left alone, because the team may have edited it since. The author
is the prototype's text (`by`), kept as `author_label` (D8). The language comes from the
file and counts as the author's choice. `created_at` is noon local time on the entry's
date (D53). The whole file is checked before anything is written.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone

from arch.models import Capability, Node
from audit.actions import Action
from audit.services import record
from core.text import detect_language, fold
from rules import services as rules

from .models import (
    CONFIG_MAX,
    TEXT_MAX,
    TITLE_MAX,
    CapabilityResult,
    EntryType,
    Lang,
    LogEntry,
    Result,
)
from .services import entry_snapshot

logger = logging.getLogger(__name__)
SEED_ID = re.compile(r"^l\d+$")
SEED_TIME = time(12, 0)
CODES = {1: Result.FAILED, 2: Result.PARTIAL, 3: Result.SUCCESS}  # the prototype's 1 to 3


class LogSeedError(ValueError):
    pass


@dataclass
class LogSeedResult:
    created: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Parsed:
    seed_key: str
    day: date
    type: str
    title: str
    text: str
    configuration: str
    node: Node | None
    results: list
    author_label: str
    lang: str
    lang_manual: bool


def _text(entry: dict, name: str, limit: int, where: str, *, required=False) -> str:
    value = entry.get(name, "")
    if not isinstance(value, str):
        raise LogSeedError(f"{where}: `{name}` must be text.")
    value = value.strip()
    if required and not value:
        raise LogSeedError(f"{where}: `{name}` is empty.")
    if len(value) > limit:
        raise LogSeedError(f"{where}: `{name}` is longer than {limit} characters.")
    return value


def parse(entries) -> list[Parsed]:
    """Check every entry; raise LogSeedError on the first problem, before any write."""
    if not isinstance(entries, list):
        raise LogSeedError("`log` must be a list.")
    nodes = {n.key: n for n in Node.objects.live()}
    capabilities = {c.key: c for c in Capability.objects.live()}
    parsed, seen = [], set()
    for position, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise LogSeedError(f"log[{position}] must be an object.")
        key = entry.get("id")
        where = f"log[{position}] ({key})"
        if not isinstance(key, str) or not SEED_ID.match(key):
            raise LogSeedError(f"log[{position}]: `id` must look like l1, l2, …")
        if key in seen:
            raise LogSeedError(f"{where}: the id appears twice.")
        seen.add(key)
        try:
            day = date.fromisoformat(entry.get("d"))
        except (TypeError, ValueError):
            raise LogSeedError(f"{where}: `d` is not a date.") from None
        if day > timezone.localdate():
            raise LogSeedError(f"{where}: `d` is in the future.")
        kind = entry.get("type")
        if kind not in EntryType.values:
            raise LogSeedError(f"{where}: `type` {kind!r} is not one of {EntryType.values}.")
        title = _text(entry, "title", TITLE_MAX, where, required=True)
        text = _text(entry, "text", TEXT_MAX, where)
        config = _text(entry, "cfg", CONFIG_MAX, where)
        by = _text(entry, "by", 200, where, required=True)
        ref = _text(entry, "ref", 40, where)
        if ref and ref not in nodes:
            raise LogSeedError(
                f"{where}: the model has no element {ref!r}. Import the model first "
                "(python manage.py import_model data/model.json)."
            )
        results = []
        res = entry.get("res", {})
        if not isinstance(res, dict):
            raise LogSeedError(f"{where}: `res` must be an object.")
        for cap_key, code in res.items():
            if cap_key not in capabilities:
                raise LogSeedError(f"{where}: no capability {cap_key!r}.")
            if isinstance(code, bool) or code not in CODES:
                raise LogSeedError(f"{where}: result for {cap_key} must be 1, 2 or 3.")
            results.append((capabilities[cap_key], CODES[code]))
        if results and kind != EntryType.TEST:
            raise LogSeedError(f"{where}: only a test entry has results.")
        lang = entry.get("lang")
        if lang is not None and lang not in Lang.values:
            raise LogSeedError(f"{where}: `lang` must be tr or en.")
        parsed.append(
            Parsed(
                seed_key=key,
                day=day,
                type=kind,
                title=title,
                text=text,
                configuration=config,
                node=nodes.get(ref),
                results=results,
                author_label=by,
                lang=lang or detect_language(f"{title} {text}"),
                lang_manual=lang is not None,
            )
        )
    return parsed


def apply(entries) -> LogSeedResult:
    """Create the entries that are not there yet; one audit event each, by the system."""
    parsed = parse(entries)
    result = LogSeedResult()
    with transaction.atomic(), rules.batched():
        for item in parsed:
            if LogEntry.objects.filter(seed_key=item.seed_key).exists():
                result.existing.append(item.seed_key)
                continue
            entry = LogEntry(
                seed_key=item.seed_key,
                date=item.day,
                type=item.type,
                title=item.title,
                text=item.text,
                configuration=item.configuration,
                node=item.node,
                lang=item.lang,
                lang_manual=item.lang_manual,
                author_label=item.author_label,
                search_text=fold(f"{item.title} {item.text} {item.configuration}"),
            )
            if item.type == EntryType.TEST and not item.results:
                # A historic entry is kept as it is; the app's own forms would refuse it (D61).
                message = f"{item.seed_key}: a test entry with no results is imported as it is."
                logger.warning(message)
                result.warnings.append(message)
            entry.full_clean(exclude=["author", "deleted_by", "updated_by"])
            entry.save()
            at = timezone.make_aware(datetime.combine(item.day, SEED_TIME))
            LogEntry.objects.filter(pk=entry.pk).update(created_at=at)
            for capability, outcome in item.results:
                CapabilityResult.objects.create(entry=entry, capability=capability, result=outcome)
            event = record(
                actor=None,
                action=Action.LOG_CREATE,
                target=entry,
                after={**entry_snapshot(entry), "source": "seed", "author": item.author_label},
            )
            rules.recheck("log", event)
            result.created.append(item.seed_key)
    return result
