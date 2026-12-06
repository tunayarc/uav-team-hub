"""Forms of the Architecture page. Plain forms with explicit fields: the server sets
everything else (no mass assignment)."""

from django import forms
from django.conf import settings

from accounts.models import User

from .models import LAYER_KEYS
from .services import filter_choices


def active_people() -> list:
    return list(
        User.objects.filter(is_active=True, approved_at__isnull=False).order_by(
            "first_name", "last_name"
        )
    )


def person_label(user) -> str:
    team = user.subteam_short_name
    return f"{user.full_name} · {team}" if team else user.full_name


class OwnerForm(forms.Form):
    """`people` (active, approved users) is read once per page and shared by every
    owner form on it; the service checks the person again under a lock."""

    subteam = forms.ChoiceField(
        label="Owner subteam",
        required=False,
        choices=lambda: [("", "No owner"), *settings.TEAM_SUBTEAMS],
    )
    person = forms.ChoiceField(label="Owner person", required=False)

    def __init__(self, *args, people=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.people = {str(u.pk): u for u in (people if people is not None else active_people())}
        self.fields["person"].choices = [("", "Nobody in particular")] + [
            (pk, person_label(u)) for pk, u in self.people.items()
        ]

    def clean_person(self):
        value = self.cleaned_data.get("person")
        return self.people.get(value) if value else None


class ReturnForm(forms.Form):
    """Where a write sends the person back to: the page state they were in. Each value
    is checked; the address is built by the server, never taken from the request."""

    layer = forms.ChoiceField(choices=[(k, k) for k in LAYER_KEYS], required=False)
    node = forms.SlugField(max_length=40, required=False)
    owner = forms.ChoiceField(choices=filter_choices, required=False)
