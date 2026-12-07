"""Tick, untick, add and delete steps on the rail (SPEC §5). Members and admins only;
each returns to the Architecture page where the person was (arch.views.back)."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from accounts.models import Role
from accounts.permissions import role_required
from arch.views import back, from_script
from core.formerrors import flash_form_error

from . import services
from .forms import AddItemForm, ReasonForm
from .models import Item


def _live(pk) -> Item:
    return get_object_or_404(Item.objects.live(), pk=pk)


def _done(request, text: str, anchor: str):
    if not from_script(request):
        messages.success(request, text)
    return back(request, anchor=anchor)


@role_required(Role.MEMBER)
@require_POST
def tick(request, pk):
    item = _live(pk)
    services.tick(request.user, item.pk, request=request)
    return _done(request, f"Ticked {item.text}.", f"item-{item.pk}")


@role_required(Role.MEMBER)
@require_POST
def untick(request, pk):
    item = _live(pk)
    form = ReasonForm(request.POST)
    if not form.is_valid():
        flash_form_error(request, f"untick-{item.pk}", "Say why this step is not done after all.")
        return back(request, anchor=f"item-{item.pk}")
    try:
        services.untick(request.user, item.pk, form.cleaned_data["reason"], request=request)
    except ValidationError as exc:
        flash_form_error(request, f"untick-{item.pk}", exc)
        return back(request, anchor=f"item-{item.pk}")
    return _done(request, f"Unticked {item.text}.", f"item-{item.pk}")


@role_required(Role.MEMBER)
@require_POST
def delete(request, pk):
    item = _live(pk)
    form = ReasonForm(request.POST)
    if not form.is_valid():
        flash_form_error(request, f"delete-{item.pk}", "Say why this step is being deleted.")
        return back(request, anchor=f"item-{item.pk}")
    try:
        services.delete_item(request.user, item.pk, form.cleaned_data["reason"], request=request)
    except ValidationError as exc:
        flash_form_error(request, f"delete-{item.pk}", exc)
        return back(request, anchor=f"item-{item.pk}")
    return _done(
        request,
        f"Deleted {item.text}. It stays in the Activity history.",
        f"phase-{item.phase.key}",
    )


@role_required(Role.MEMBER)
@require_POST
def add(request):
    form = AddItemForm(request.POST)
    if not form.is_valid():
        flash_form_error(
            request, "add-step", "Choose a phase and write the step (up to 200 characters)."
        )
        return back(request, anchor="add-step")
    try:
        item = services.add_item(
            request.user, form.cleaned_data["phase"], form.cleaned_data["text"], request=request
        )
    except ValidationError as exc:
        flash_form_error(request, "add-step", exc)
        return back(request, anchor="add-step")
    return _done(request, f"Added {item.text}.", f"item-{item.pk}")
