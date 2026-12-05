from datetime import datetime, time, timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone

from accounts.models import Role
from accounts.permissions import role_required

from . import targets
from .actions import Action
from .models import AuditEvent

PAGE_SIZE = 50


class ActivityFilterForm(forms.Form):
    person = forms.ModelChoiceField(
        queryset=get_user_model().objects.none(), required=False, empty_label="Everyone"
    )
    action = forms.ChoiceField(choices=[("", "All actions"), *Action.choices], required=False)
    date_from = forms.DateField(
        label="From", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="To", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["person"].queryset = get_user_model().objects.all()

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end and start > end:
            raise forms.ValidationError("“From” must not be after “To”.")
        return data


def _start_of_day(day):
    """Midnight Istanbul time on `day`, as an aware datetime (compared in UTC)."""
    return timezone.make_aware(datetime.combine(day, time.min))


def filter_events(data: dict):
    events = AuditEvent.objects.select_related("actor")
    if data.get("person"):
        events = events.filter(actor=data["person"])
    if data.get("action"):
        events = events.filter(action=data["action"])
    if data.get("date_from"):
        events = events.filter(at__gte=_start_of_day(data["date_from"]))
    if data.get("date_to"):
        events = events.filter(at__lt=_start_of_day(data["date_to"] + timedelta(days=1)))
    return events


@role_required(Role.VIEWER)
def activity(request):
    form = ActivityFilterForm(request.GET or None)
    data = form.cleaned_data if form.is_valid() else {}
    page = Paginator(filter_events(data), PAGE_SIZE).get_page(request.GET.get("page"))
    described = targets.describe(page.object_list, request.user)
    rows = [
        {"event": event, "target": described[(event.target_type, event.target_id)]}
        for event in page.object_list
    ]
    return render(
        request,
        "audit/activity.html",
        {"page_title": "Activity", "form": form, "page": page, "rows": rows},
    )
