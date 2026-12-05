"""How calendar changes read on the Activity page (registered in DeadlinesConfig)."""

from datetime import date

from django.urls import reverse

from audit.targets import Target

from .models import DateStatus, Deadline, Kind
from .timeline import date_text

FIELD_LABELS = {
    "name": "Name",
    "kind": "Kind",
    "start_date": "Date",
    "end_date": "Last day",
    "status": "Date is",
    "note": "Note",
    "order": "Order",
}


def describe_deadlines(ids, viewer):
    found = Deadline.objects.in_bulk([int(i) for i in ids if i.isdigit()])
    url = reverse("calendar")
    return {
        str(pk): Target(d.name, None if d.deleted_at else f"{url}#date-{pk}")
        for pk, d in found.items()
    }


def _text(field, value) -> str:
    if value in (None, ""):
        return "–"
    if field == "kind":
        return Kind(value).label if value in Kind.values else str(value)
    if field == "status":
        return DateStatus(value).label if value in DateStatus.values else str(value)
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
        ]
        for event in events
    }
