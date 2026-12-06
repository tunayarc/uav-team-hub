"""How rail changes read on the Activity page (ProgressConfig.ready)."""

from datetime import datetime

from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target
from core.dates import human_datetime

from .models import Item, Phase


def _ints(ids):
    return [int(i) for i in ids if i.isdigit()]


def item_url(item: Item) -> str:
    return f"{reverse('architecture')}#item-{item.pk}"


def describe_items(ids, viewer):
    found = Item.objects.in_bulk(_ints(ids))
    live = {pk for pk, i in found.items() if i.deleted_at is None and i.retired_at is None}
    return {str(pk): Target(i.text, item_url(i) if pk in live else None) for pk, i in found.items()}


def _phase_names(events) -> dict[str, str]:
    keys = set()
    for e in events:
        for snap in (e.before or {}, e.after or {}):
            if snap.get("phase"):
                keys.add(snap["phase"])
    return dict(Phase.objects.filter(key__in=keys).values_list("key", "name"))


def _when(value) -> str:
    try:
        return human_datetime(datetime.fromisoformat(value))
    except (TypeError, ValueError):
        return "–"


def describe_item_changes(events):
    names = _phase_names(events)
    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        phase = names.get(after.get("phase") or before.get("phase"), "–")
        match event.action:
            case Action.PROGRESS_TICK:
                rows = [("Ticked", "–", _when(after.get("checked_at"))), ("Phase", "–", phase)]
                if after.get("source") == "seed":
                    rows.append(("From", "–", "the prototype (no name recorded)"))
            case Action.PROGRESS_UNTICK:
                rows = [("Ticked", _when(before.get("checked_at")), "–"), ("Phase", "–", phase)]
            case Action.PROGRESS_ITEM_ADD:
                rows = [("Step", "–", after.get("text", "")), ("Phase", "–", phase)]
            case Action.PROGRESS_ITEM_DELETE:
                rows = [("Step", before.get("text", ""), "–"), ("Phase", phase, "–")]
            case _:
                rows = []
        result[event.pk] = rows
    return result


def describe_item_phrases(events):
    names = _phase_names(events)
    result = {}
    for event in events:
        snap = {**(event.before or {}), **(event.after or {})}
        phase = names.get(snap.get("phase"), "")
        after = f"· {phase}" if phase else ""
        verb, tag = {
            Action.PROGRESS_TICK: ("ticked", "Progress"),
            Action.PROGRESS_UNTICK: ("unticked", "Progress"),
            Action.PROGRESS_ITEM_ADD: ("added the step", "Step"),
            Action.PROGRESS_ITEM_DELETE: ("deleted the step", "Step"),
        }.get(event.action, (None, None))
        if verb:
            result[event.pk] = Phrase(verb, after, tag=tag, short=verb)
    return result


def register() -> None:
    from audit import targets

    label = Item._meta.label_lower
    targets.register(label, describe_items)
    targets.register_changes(label, describe_item_changes)
    targets.register_phrases(label, describe_item_phrases)
