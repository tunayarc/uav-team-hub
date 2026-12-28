"""How calendar changes read on the Activity page (registered in DeadlinesConfig)."""

from datetime import date

from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target

from .models import DateStatus, Deadline, Kind
from .timeline import date_text

FIELD_LABELS = {
    "name": "Name",
    "kind": "Kind",
    "start_date": "Date",
    "end_date": "Last day",
    "time": "Time",
    "status": "Date is",
    "note": "Note",
    "order": "Order",
    "is_inspection": "Technical inspection",
}


def describe_deadlines(ids, viewer):
    found = Deadline.objects.in_bulk([int(i) for i in ids if i.isdigit()])
    url = reverse("calendar")
    return {
        str(pk): Target(d.name, None if d.deleted_at else f"{url}#date-{pk}")
        for pk, d in found.items()
    }


def _text(field, value) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if value in (None, ""):
        return "–"
    if field == "kind":
        return Kind(value).label if value in Kind.values else str(value)
    if field == "status":
        return DateStatus(value).label if value in DateStatus.values else str(value)
    if field == "time":
        return str(value)[:5]
    if field in ("start_date", "end_date"):
        try:
            return date_text(date.fromisoformat(value), None)
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def describe_deadline_changes(events):
    return {
        event.pk: [
            (FIELD_LABELS.get(field, field), _text(field, old), _text(field, new))
            for field, old, new in event.changes()
            # A new date says so only when it is the inspection.
            if not (event.before is None and new is False)
        ]
        for event in events
    }


# How a changed field is named inside a sentence ("changed the date of PSR results").
FIELD_WORDS = {
    "name": "name",
    "kind": "kind",
    "start_date": "date",
    "end_date": "last day",
    "time": "time",
    "status": "status",
    "note": "note",
    "order": "order",
    "is_inspection": "inspection mark",
}


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def _when(snapshot: dict) -> str:
    try:
        start = date.fromisoformat(snapshot.get("start_date") or "")
    except ValueError:
        return ""
    end = snapshot.get("end_date")
    return date_text(start, date.fromisoformat(end) if end else None)


def describe_deadline_phrases(events):
    def phrase(event) -> Phrase | None:
        match event.action:
            case Action.DEADLINE_CREATE:
                when = _when(event.after or {})
                return Phrase("added", f"on {when}" if when else "", tag="Calendar")
            case Action.DEADLINE_DELETE:
                return Phrase("deleted", "from the calendar", tag="Calendar", short="deleted")
            case Action.DEADLINE_UPDATE:
                fields = [field for field, _, _ in event.changes()]
                if fields == ["status"]:
                    status = (event.after or {}).get("status")
                    label = DateStatus(status).label if status in DateStatus.values else status
                    return Phrase("marked", label, tag="Calendar", short=f"marked {label}")
                words = _and([FIELD_WORDS.get(f, f) for f in fields]) if fields else "details"
                return Phrase(f"changed the {words} of", tag="Calendar", short=f"changed {words}")
        return None

    return {event.pk: found for event in events if (found := phrase(event))}
