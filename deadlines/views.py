from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Role
from accounts.permissions import role_required
from core.formerrors import flash_form_error

from . import services
from .forms import DeadlineForm, DeleteForm
from .models import Deadline
from .timeline import build

ADD_IDS = "add_%s"  # the add form and each edit form share a page: one set of ids each


def _edit_ids(pk: int) -> str:
    return f"date{pk}_%s"


def _page(request, *, add_form=None, edit_pk=None, edit_form=None, status=200):
    deadlines = list(Deadline.objects.live())
    timeline = build(deadlines, timezone.localdate())
    can_edit = request.user.is_app_admin
    rows = [
        {
            "stage": stage,
            "form": edit_form
            if stage.deadline.pk == edit_pk
            else DeadlineForm(instance=stage.deadline, auto_id=_edit_ids(stage.deadline.pk)),
            "open": stage.deadline.pk == edit_pk,
        }
        for stage in timeline.stages
    ]
    estimated = sum(1 for d in deadlines if d.is_estimated)
    return render(
        request,
        "deadlines/calendar.html",
        {
            "page_title": "Calendar",
            "rows": rows,
            "can_edit": can_edit,
            "add_form": add_form or DeadlineForm(auto_id=ADD_IDS),
            "add_open": add_form is not None,
            "sheet_counts": [("Dates", len(deadlines)), ("Estimated", estimated)],
        },
        status=status,
    )


@role_required(Role.VIEWER)
def calendar(request):
    return _page(request)


def _back(pk=None):
    url = reverse("calendar")
    return redirect(f"{url}#date-{pk}" if pk else url)


@role_required(Role.ADMIN)
@require_POST
def add(request):
    form = DeadlineForm(request.POST, auto_id=ADD_IDS)
    if not form.is_valid():
        return _page(request, add_form=form, status=400)
    try:
        deadline = services.create_deadline(request.user, form.cleaned_data, request=request)
    except ValidationError as exc:
        form.add_error(None, exc)
        return _page(request, add_form=form, status=400)
    messages.success(request, f"Added {deadline.name}.")
    return _back(deadline.pk)


@role_required(Role.ADMIN)
@require_POST
def edit(request, pk):
    # The row itself, so that it does not count as "another" inspection. The service
    # reads it again under a lock.
    row = Deadline.objects.live().filter(pk=pk).first()
    form = DeadlineForm(request.POST, instance=row, auto_id=_edit_ids(pk))
    if not form.is_valid():
        return _page(request, edit_pk=pk, edit_form=form, status=400)
    try:
        deadline = services.update_deadline(request.user, pk, form.cleaned_data, request=request)
    except ValidationError as exc:
        form.add_error(None, exc)
        return _page(request, edit_pk=pk, edit_form=form, status=400)
    messages.success(request, f"Saved {deadline.name}.")
    return _back(deadline.pk)


@role_required(Role.ADMIN)
@require_POST
def delete(request, pk):
    form = DeleteForm(request.POST)
    if not form.is_valid():
        flash_form_error(request, f"date-{pk}.delete", "Say why this date is being deleted.")
        return _back(pk)
    try:
        deadline = services.delete_deadline(
            request.user, pk, form.cleaned_data["reason"], request=request
        )
    except ValidationError as exc:
        flash_form_error(request, f"date-{pk}.delete", exc)
        return _back(pk)
    messages.success(request, f"Deleted {deadline.name}. It stays in the Activity history.")
    return _back()
