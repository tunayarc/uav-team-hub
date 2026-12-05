"""How user changes read on the Activity and person pages (registered in AccountsConfig)."""

from django.conf import settings
from django.urls import reverse
from django.utils.dateparse import parse_datetime

from audit.actions import Action
from audit.targets import Phrase, Target
from core.dates import human_datetime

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
        str(pk): Target(
            user.credit or user.email, reverse("person", args=[pk]), user.full_name or user.email
        )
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
            return human_datetime(moment) if moment else str(value)
        return str(value)

    def shown(event, field, new) -> bool:
        # "Approved by <the person who did it>" repeats the actor: leave it out.
        return not (field == "approved_by_id" and new is not None and new == event.actor_id)

    return {
        event.pk: [
            (FIELD_LABELS.get(field, field), text(field, old), text(field, new))
            for field, old, new in event.changes()
            if shown(event, field, new)
        ]
        for event in events
    }


def _role(value) -> str:
    return Role(value).label if value in Role.values else str(value or "")


def describe_user_phrases(events):
    """The words of the timeline sentence for each user event."""
    short_names = getattr(settings, "TEAM_SUBTEAM_SHORT_NAMES", {})
    subteams = dict(settings.TEAM_SUBTEAMS)

    def phrase(event) -> Phrase:
        after = event.after or {}
        before = event.before or {}
        match event.action:
            case Action.USER_SIGNUP:
                return Phrase("signed up", tag="Sign-up", self_verb="signed up")
            case Action.USER_CREATE_SUPERUSER:
                return Phrase("created the superuser account of", tag="Superuser")
            case Action.USER_PROMOTE_SUPERUSER:
                return Phrase("made", "a superuser admin", tag="Superuser")
            case Action.USER_APPROVE:
                role = _role(after.get("role"))
                return Phrase(
                    "approved",
                    f"as {role}" if role else "",
                    tag="Approval",
                    short=f"approved as {role}",
                    takes_qualifiers=True,
                )
            case Action.USER_ROLE_CHANGE:
                role = _role(after.get("role"))
                return Phrase("made", role, tag="Role", short=f"made {role}", qualifier=role)
            case Action.USER_SUBTEAM_CHANGE:
                new, old = after.get("subteam"), before.get("subteam")
                name = short_names.get(new, subteams.get(new, new))
                if not new:
                    old_name = short_names.get(old, subteams.get(old, old))
                    return Phrase(
                        "took",
                        f"out of {old_name}",
                        tag="Subteam",
                        short="cleared subteam",
                        self_verb="left",
                        self_after=old_name,
                    )
                return Phrase(
                    "moved",
                    f"to {name}",
                    tag="Subteam",
                    short=f"moved to {name}",
                    qualifier=name,
                    self_verb="moved",
                )
            case Action.USER_DEACTIVATE:
                return Phrase("deactivated", tag="Deactivation", short="deactivated")
            case Action.USER_REACTIVATE:
                return Phrase("reactivated", tag="Reactivation", short="reactivated")
        return None

    return {event.pk: found for event in events if (found := phrase(event))}
