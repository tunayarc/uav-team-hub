"""How user changes read on the Activity and person pages (registered in AccountsConfig)."""

from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from audit.targets import Target

from .models import Role, User

FIELD_LABELS = {
    "email": "Email",
    "first_name": "First name",
    "last_name": "Last name",
    "department": "Department",
    "subteam": "Subteam",
    "role": "Role",
    "is_active": "Active",
    "approved_at": "Approved",
    "approved_by_id": "Approved by",
    "is_superuser": "Superuser",
    "email_verified": "Email verified",
}


def describe_users(ids, viewer):
    """Target names for user events: the credit line, linked to the person page."""
    users = User.objects.in_bulk([int(i) for i in ids if i.isdigit()])
    return {
        str(pk): Target(user.credit or user.email, reverse("person", args=[pk]))
        for pk, user in users.items()
    }


def describe_user_changes(events):
    people_ids = {
        value
        for event in events
        for field, old, new in event.changes()
        if field == "approved_by_id"
        for value in (old, new)
        if value
    }
    people = User.objects.in_bulk(people_ids)
    subteams = dict(settings.TEAM_SUBTEAMS)

    def text(field, value):
        if value in (None, ""):
            return "–"
        if isinstance(value, bool):
            return "Yes" if value else "No"
        if field == "role":
            return Role(value).label if value in Role.values else str(value)
        if field == "subteam":
            return subteams.get(value, value)
        if field == "approved_by_id":
            person = people.get(value)
            return person.credit if person else f"User {value}"
        if field == "approved_at":
            moment = parse_datetime(str(value))
            return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else str(value)
        return str(value)

    return {
        event.pk: [
            (FIELD_LABELS.get(field, field), text(field, old), text(field, new))
            for field, old, new in event.changes()
        ]
        for event in events
    }
