"""How the Activity page names the target of each event and shows its changes.

Each app registers, in its AppConfig.ready(), for its own target types:
- a target describer: gets the set of target ids on the current page and the
  viewing user, returns {target_id: Target}; one query per type, not per row.
- a change describer: gets the events of that type on the page, returns
  {event_pk: [(field label, old text, new text), ...]} in plain English.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    label: str
    url: str | None = None


Describer = Callable[[set[str], object], dict[str, Target]]
ChangeDescriber = Callable[[list], dict[int, list[tuple[str, str, str]]]]

_describers: dict[str, Describer] = {}
_change_describers: dict[str, ChangeDescriber] = {}


def register(target_type: str, describer: Describer) -> None:
    _describers[target_type] = describer


def register_changes(target_type: str, describer: ChangeDescriber) -> None:
    _change_describers[target_type] = describer


def _plain(value) -> str:
    return "–" if value in (None, "") else str(value)


def describe_changes(events: Iterable) -> dict[int, list[tuple[str, str, str]]]:
    """Map event pk to its changed fields as (label, old, new) text."""
    by_type: dict[str, list] = defaultdict(list)
    for event in events:
        by_type[event.target_type].append(event)
    result: dict[int, list[tuple[str, str, str]]] = {}
    for target_type, typed_events in by_type.items():
        describer = _change_describers.get(target_type)
        if describer:
            result.update(describer(typed_events))
        else:
            for event in typed_events:
                result[event.pk] = [(f, _plain(o), _plain(n)) for f, o, n in event.changes()]
    return result


def describe(events: Iterable, viewer) -> dict[tuple[str, str], Target]:
    """Map (target_type, target_id) to a Target for every event given."""
    ids_by_type: dict[str, set[str]] = defaultdict(set)
    for event in events:
        ids_by_type[event.target_type].add(event.target_id)

    result: dict[tuple[str, str], Target] = {}
    for target_type, ids in ids_by_type.items():
        describer = _describers.get(target_type)
        found = describer(ids, viewer) if describer else {}
        for target_id in ids:
            result[(target_type, target_id)] = found.get(
                target_id, Target(f"{target_type} {target_id}")
            )
    return result
