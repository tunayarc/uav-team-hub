"""How the Activity page names and links the target of each event.

Each app registers a describer for its own target types in its AppConfig.ready().
A describer gets the set of target ids on the current page and the viewing
user, and returns {target_id: Target}; one query per type, not per row.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    label: str
    url: str | None = None


Describer = Callable[[set[str], object], dict[str, Target]]

_describers: dict[str, Describer] = {}


def register(target_type: str, describer: Describer) -> None:
    _describers[target_type] = describer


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
