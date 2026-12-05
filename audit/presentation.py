"""Rows for event tables (Activity page, person page): target name and link,
and the changes in plain English. A fixed number of queries per page."""

from . import targets


def event_rows(events, viewer) -> list[dict]:
    events = list(events)
    described = targets.describe(events, viewer)
    changes = targets.describe_changes(events)
    return [
        {
            "event": event,
            "target": described[(event.target_type, event.target_id)],
            "created": event.before is None,
            "changes": changes.get(event.pk, []),
        }
        for event in events
    ]
