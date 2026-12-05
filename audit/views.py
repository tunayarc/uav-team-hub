from datetime import datetime, time, timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.permissions import role_required

from .actions import Action
from .models import AuditEvent
from .timeline import timeline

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
    """Midnight local time (Cyprus) on `day`, as an aware datetime (compared in UTC)."""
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


def page_of(event: AuditEvent) -> int:
    """The page of the unfiltered Activity list that holds `event` (newest first)."""
    newer = AuditEvent.objects.filter(Q(at__gt=event.at) | Q(at=event.at, pk__gt=event.pk))
    return newer.count() // PAGE_SIZE + 1


@role_required(Role.VIEWER)
def activity(request, event_id=None):
    """The day-grouped timeline of every change (DESIGN.md, "Timeline").

    /activity/<id>/ is the event's own address: the page that holds it, with the
    event open and focused. Filters do not apply there."""
    open_pk = None
    if event_id is None:
        form = ActivityFilterForm(request.GET or None)
        data = form.cleaned_data if form.is_valid() else {}
        page_number = request.GET.get("page")
    else:
        event = get_object_or_404(AuditEvent, pk=event_id)
        form, data, open_pk = ActivityFilterForm(), {}, event.pk
        page_number = request.GET.get("page") or page_of(event)
    page = Paginator(filter_events(data), PAGE_SIZE).get_page(page_number)
    return render(
        request,
        "audit/activity.html",
        {
            "page_title": "Activity",
            "form": form,
            "active_filters": sum(1 for value in data.values() if value),
            "page": page,
            "days": timeline(page.object_list, request.user, open_pk=open_pk),
            "can_see_ip": request.user.is_app_admin,
            "pager_base": reverse("activity"),
            "sheet_counts": [("Events", page.paginator.count)],
        },
    )
