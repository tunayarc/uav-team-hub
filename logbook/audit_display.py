"""How log, measurement-type and rule changes read on the Activity page (LogbookConfig.ready)."""

from datetime import date

from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target
from core.dates import short_date

from .models import EntryType, Lang, LogEntry, MeasurementType, Result, TestRules

FIELD_LABELS = {
    "date": "Date",
    "type": "Type",
    "title": "Title",
    "text": "Text",
    "configuration": "Configuration",
    "node": "Element",
    "lang": "Language",
    "subteam": "Subteam",
    "is_flight": "Flight",
    "in_export": "Included in the export",
    "results": "Results",
    "measurements": "Measurements",
    "info": "Other values",
    "code": "Code",
    "label": "Name",
    "unit": "Unit",
    "order": "Order",
    "retired": "Retired",
    "verified_streak": "Successes in a row",
}
EXCERPT = 300  # Activity shows this much of a text; the entry has all of it


def _ints(ids):
    return [int(i) for i in ids if i.isdigit()]


def entry_url(pk: int) -> str:
    return reverse("log-entry", args=[pk])


def describe_entries(ids, viewer):
    found = LogEntry.objects.in_bulk(_ints(ids))
    return {
        str(pk): Target(e.title, None if e.deleted_at else entry_url(pk), e.title)
        for pk, e in found.items()
    }


def describe_types(ids, viewer):
    found = MeasurementType.objects.in_bulk(_ints(ids))
    url = f"{reverse('analysis')}#measurement-types"
    return {str(pk): Target(f"{k.label} ({k.unit})", url, k.label) for pk, k in found.items()}


def describe_rules(ids, viewer):
    return {i: Target("the verified rule", reverse("analysis"), "the rule") for i in ids}


def _value(field, value) -> str:
    if value in (None, "", [], {}):
        return "–"
    if field == "date":
        try:
            return short_date(date.fromisoformat(value))
        except (TypeError, ValueError):
            return str(value)
    if field == "type":
        return EntryType(value).label if value in EntryType.values else str(value)
    if field == "lang":
        return Lang(value).label if value in Lang.values else str(value)
    if field in ("is_flight", "in_export"):
        return "Yes" if value else "No"
    if field == "retired":
        return "Yes" if value else "No"
    if field == "results":
        return ", ".join(f"{k}: {Result(v).label}" for k, v in value.items())
    if field == "measurements":
        return ", ".join(f"{m['type']}: {m['value']}" for m in value)
    if field == "info":
        return ", ".join(f"{k}: {v} {u}".strip() for k, v, u in value)
    if field == "text":
        text = str(value)
        return text if len(text) <= EXCERPT else text[:EXCERPT].rstrip() + "…"
    return str(value)


def describe_changes(events):
    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        keys = [k for k in FIELD_LABELS if k in before or k in after]
        result[event.pk] = [
            (FIELD_LABELS[k], _value(k, before.get(k)), _value(k, after.get(k))) for k in keys
        ]
    return result


VERBS = {
    Action.LOG_CREATE: ("logged", "Log"),
    Action.LOG_EDIT: ("edited", "Log"),
    Action.LOG_DELETE: ("deleted the entry", "Log"),
    Action.IMAGE_ADD: ("added a photo to", "Log"),
    Action.IMAGE_DELETE: ("deleted a photo from", "Log"),
    Action.MEASUREMENT_TYPE_CREATE: ("added the measurement type", "Analysis"),
    Action.MEASUREMENT_TYPE_EDIT: ("edited the measurement type", "Analysis"),
    Action.MEASUREMENT_TYPE_RETIRE: ("retired the measurement type", "Analysis"),
    Action.MEASUREMENT_TYPE_RESTORE: ("restored the measurement type", "Analysis"),
    Action.ANALYSIS_RULE_CHANGE: ("changed", "Analysis"),
}


def describe_phrases(events):
    result = {}
    for event in events:
        if event.action not in VERBS:
            continue
        verb, tag = VERBS[event.action]
        snap = {**(event.before or {}), **(event.after or {})}
        after = ""
        if event.action == Action.LOG_CREATE and snap.get("type") in EntryType.values:
            after = f"· {EntryType(snap['type']).label}"
        if event.action == Action.ANALYSIS_RULE_CHANGE:
            after = f"to {(event.after or {}).get('verified_streak')} successes in a row"
        result[event.pk] = Phrase(verb, after, tag=tag, short=verb.split()[0])
    return result


def register() -> None:
    from audit import targets

    for model, describer in (
        (LogEntry, describe_entries),
        (MeasurementType, describe_types),
        (TestRules, describe_rules),
    ):
        label = model._meta.label_lower
        targets.register(label, describer)
        targets.register_changes(label, describe_changes)
        targets.register_phrases(label, describe_phrases)
