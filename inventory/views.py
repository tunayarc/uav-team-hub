"""Inventory pages and downloads (SPEC §8)."""

from urllib.parse import urlsplit

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST, require_safe

from accounts.models import Role
from accounts.permissions import role_required
from arch.audit_display import node_url
from audit.models import AuditEvent
from audit.timeline import timeline
from core.formerrors import flash_form_error
from core.media import document_response

from . import services
from .forms import PartFilterForm, PartForm
from .media import live_document
from .models import Category, PartDocument, PartImage, PartType, Source, Status, Unit

HISTORY_PAGE = 20


def _card(part: PartType) -> dict:
    """What a part's card shows. `part` comes from `services.filter_parts`."""
    images = part.images.all()
    return {
        "part": part,
        "mass": "Not weighed" if part.mass_g is None else services.grams(part.mass_g),
        "missing": services.to_verify(part) if part.in_use else [],
        "units": services.unit_summary(part.units.all()),
        "documents": len(part.documents.all()),
        "image": images[0] if images else None,
        "alt": (images[0].alt or f"Photo of {part}") if images else "",
        "url": part_url(part.pk),
    }


def part_url(pk: int) -> str:
    return reverse("inventory-part", args=[pk])


@role_required(Role.VIEWER)
@require_GET
def part_list(request):
    form = PartFilterForm(request.GET)
    filters = form.filters()
    parts = PartType.objects.live()
    total = parts.count()
    budget = services.mass_budget()
    on_aircraft = services.grams(budget.total_g)
    return render(
        request,
        "inventory/list.html",
        {
            "page_title": "Inventory",
            "lead": "Every part type and physical unit, with specs, datasheets, photos and mass.",
            "form": form,
            "active_filters": len(filters),
            "cards": [_card(part) for part in services.filter_parts(filters)],
            "total": total,
            "budget": budget,
            "sheet_counts": [
                ("Part types", total),
                ("Units", Unit.objects.live().filter(part_type__deleted_at__isnull=True).count()),
                ("To verify", services.parts_to_verify(parts).count()),
                ("On aircraft", on_aircraft if budget.complete else f"≥ {on_aircraft}"),
            ],
        },
    )


@role_required(Role.VIEWER)
@require_safe
def document(request, pk: int):
    found = live_document(pk)
    if found is None:
        raise Http404
    return document_response(found.file, found.original_name)


# --- one part ---------------------------------------------------------------------------


def _live_part(pk: int) -> PartType:
    """A deleted part has no pages: every address under it is not found."""
    parts = PartType.objects.live().select_related("pa_node__layer")
    return get_object_or_404(parts, pk=pk)


def _history(request, part: PartType):
    units = [str(pk) for pk in part.units.values_list("pk", flat=True)]  # deleted ones too
    events = AuditEvent.objects.select_related("actor").filter(
        Q(target_type=PartType._meta.label_lower, target_id=str(part.pk))
        | Q(target_type=Unit._meta.label_lower, target_id__in=units)
    )
    return Paginator(events, HISTORY_PAGE).get_page(request.GET.get("page"))


@role_required(Role.VIEWER)
@require_GET
def part_page(request, pk: int):
    part = _live_part(pk)
    units = list(part.units.live())
    documents = list(part.documents.live())
    photos = list(part.images.live())
    page = _history(request, part)
    node = part.pa_node
    host = urlsplit(part.datasheet_url).hostname or ""
    mass = "Not weighed" if part.mass_g is None else services.grams(part.mass_g)
    return render(
        request,
        "inventory/part.html",
        {
            "page_title": str(part),
            "sheet": "Part",
            "sheet_counts": [
                ("Units", len(units)),
                ("Mass per unit", "–" if part.mass_g is None else mass),
            ],
            "part": part,
            "mass": mass,
            "mass_value": "" if part.mass_g is None else services.grams_input(part.mass_g),
            "mass_event": services.mass_event(part),
            "mass_total": services.aircraft_mass_text(part, units),
            "missing": services.to_verify(part),
            "units": units,
            "documents": documents,
            "photos": photos,
            "specs": list(part.specs.all()),
            "node_url": node_url(node) if node and not node.retired_at else "",
            "datasheet_host": host.removeprefix("www."),
            "statuses": Status.choices,
            "sources": Source.choices,
            "battery": part.category == Category.BATTERY,
            "next_label": services.next_unit_label(part),
            "can_edit": request.user.has_role(Role.MEMBER),
            "max_photos": services.MAX_IMAGES_PER_PART,
            "max_documents": services.MAX_DOCUMENTS_PER_PART,
            "page": page,
            "days": timeline(page.object_list, request.user),
            "can_see_ip": request.user.is_app_admin,
            "pager_base": request.path,
        },
    )


# --- add and edit -----------------------------------------------------------------------


def _spread_errors(form, error: ValidationError) -> None:
    """Show a service's ValidationError next to the field it names, else on the form."""
    if hasattr(error, "error_dict"):
        for field, errors in error.error_dict.items():
            for one in errors:
                form.add_error(field if field in form.fields else None, one)
    else:
        for message in error.messages:
            form.add_error(None, message)


def _render_form(request, form, part=None, status=200):
    return render(
        request,
        "inventory/part_form.html",
        {
            "page_title": "Edit part" if part else "Add part",
            "lead": (
                "Change what is recorded. Every change shows on Activity."
                if part
                else "Only the category and the name are needed. The rest can follow."
            ),
            "form": form,
            "part": part,
        },
        status=status,
    )


@role_required(Role.MEMBER)
def new_part(request):
    if request.method != "POST":
        return _render_form(request, PartForm())
    form = PartForm(request.POST)
    if not form.is_valid():
        return _render_form(request, form, status=400)
    try:
        part = services.create_part_type(
            request.user, form.part_data(), form.cleaned_data["specs"], request=request
        )
    except ValidationError as error:
        _spread_errors(form, error)
        return _render_form(request, form, status=400)
    messages.success(request, f"Added {part}.")
    photos = request.FILES.getlist("photos")
    if photos:
        try:
            services.add_photos(request.user, part.pk, photos, request=request)
        except ValidationError as error:
            flash_form_error(request, "photos", error)
            return redirect(f"{part_url(part.pk)}#photos")
    return redirect(part_url(part.pk))


def _initial(part: PartType) -> dict:
    fields = ("category", "name", "make", "revision", "manufacturer", "datasheet_url", "notes")
    return {
        **{name: getattr(part, name) for name in fields},
        "pa_node": part.pa_node_id or "",
        "specs": "\n".join(f"{row.key}: {row.value}" for row in part.specs.all()),
        "in_use": part.in_use,
        "not_in_use_note": part.not_in_use_note,
    }


@role_required(Role.MEMBER)
def edit_part(request, pk: int):
    part = _live_part(pk)
    if request.method != "POST":
        form = PartForm(initial=_initial(part), keep_node=part.pa_node, adding=False)
        return _render_form(request, form, part)
    form = PartForm(request.POST, keep_node=part.pa_node, adding=False)
    if not form.is_valid():
        return _render_form(request, form, part, status=400)
    try:
        saved = services.update_part_type(
            request.user, part.pk, form.part_data(), form.cleaned_data["specs"], request=request
        )
    except ValidationError as error:
        _spread_errors(form, error)
        return _render_form(request, form, part, status=400)
    messages.success(request, f"Saved {saved}.")
    return redirect(part_url(part.pk))


# --- the small forms on the part page ---------------------------------------------------


def _act(request, pk: int, key: str, anchor: str, action):
    """Run one change and come back to where it was asked for: with what happened, or with
    the error inside the form `key` (D55). `action` gives the message."""
    try:
        messages.success(request, action())
    except ValidationError as error:
        flash_form_error(request, key, error)
        return redirect(f"{part_url(pk)}#{key}")
    return redirect(f"{part_url(pk)}#{anchor}")


def _child(model, part: PartType, pk: int):
    """A live unit, photo or document of this part; one of another part is not found."""
    return get_object_or_404(model.objects.live(), pk=pk, part_type_id=part.pk)


@role_required(Role.MEMBER)
@require_POST
def delete_part(request, pk: int):
    part = _live_part(pk)
    try:
        services.delete_part_type(
            request.user, part.pk, request.POST.get("reason", ""), request=request
        )
    except ValidationError as error:
        flash_form_error(request, "part-del", error)
        return redirect(f"{part_url(part.pk)}#part-del")
    messages.success(request, f"Deleted {part}. It stays in the Activity history.")
    return redirect("inventory")


@role_required(Role.MEMBER)
@require_POST
def set_mass(request, pk: int):
    part = _live_part(pk)

    def action():
        saved = services.set_mass(
            request.user, part.pk, request.POST.get("mass_g", ""), request=request
        )
        if saved.mass_g is None:
            return f"Removed the mass of {saved}."
        return f"Saved the mass of {saved}: {services.grams(saved.mass_g)}."

    return _act(request, part.pk, "mass", "mass", action)


@role_required(Role.MEMBER)
@require_POST
def add_unit(request, pk: int):
    part = _live_part(pk)
    sent = request.POST

    def action():
        unit = services.add_unit(
            request.user,
            part.pk,
            label=sent.get("label", ""),
            status=sent.get("status", ""),
            serial=sent.get("serial", ""),
            notes=sent.get("notes", ""),
            cycles=sent.get("cycles", ""),
            request=request,
        )
        return f"Added the unit {unit.label}."

    return _act(request, part.pk, "unit-add", "units", action)


@role_required(Role.MEMBER)
@require_POST
def move_unit(request, pk: int, unit_pk: int):
    part = _live_part(pk)
    unit = _child(Unit, part, unit_pk)

    def action():
        moved = services.move_unit(
            request.user,
            part.pk,
            unit.pk,
            request.POST.get("status", ""),
            request.POST.get("reason", ""),
            request=request,
        )
        return f"{moved.label} is now: {moved.get_status_display()}."

    return _act(request, part.pk, f"unit-{unit.pk}-move", f"unit-{unit.pk}", action)


@role_required(Role.MEMBER)
@require_POST
def edit_unit(request, pk: int, unit_pk: int):
    part = _live_part(pk)
    unit = _child(Unit, part, unit_pk)
    sent = request.POST

    def action():
        saved = services.update_unit(
            request.user,
            part.pk,
            unit.pk,
            sent.get("label", ""),
            sent.get("serial", ""),
            sent.get("notes", ""),
            sent.get("cycles", ""),
            request=request,
        )
        return f"Saved the unit {saved.label}."

    return _act(request, part.pk, f"unit-{unit.pk}-edit", f"unit-{unit.pk}", action)


@role_required(Role.MEMBER)
@require_POST
def delete_unit(request, pk: int, unit_pk: int):
    part = _live_part(pk)
    unit = _child(Unit, part, unit_pk)

    def action():
        services.delete_unit(
            request.user, part.pk, unit.pk, request.POST.get("reason", ""), request=request
        )
        return f"Deleted the unit {unit.label}. It stays in the Activity history."

    return _act(request, part.pk, f"unit-{unit.pk}-del", "units", action)


@role_required(Role.MEMBER)
@require_POST
def add_photos(request, pk: int):
    part = _live_part(pk)

    def action():
        added = services.add_photos(
            request.user, part.pk, request.FILES.getlist("photos"), request=request
        )
        return f"Added {len(added)} photo{'s' * (len(added) != 1)}."

    return _act(request, part.pk, "photos", "photos", action)


@role_required(Role.MEMBER)
@require_POST
def delete_photo(request, pk: int, photo_pk: int):
    part = _live_part(pk)
    photo = _child(PartImage, part, photo_pk)

    def action():
        services.delete_photo(
            request.user, part.pk, photo.pk, request.POST.get("reason", ""), request=request
        )
        return "Deleted the photo."

    return _act(request, part.pk, f"photo-{photo.pk}-del", "photos", action)


@role_required(Role.MEMBER)
@require_POST
def add_document(request, pk: int):
    part = _live_part(pk)

    def action():
        document = services.add_document(
            request.user,
            part.pk,
            request.FILES.get("file"),
            request.POST.get("title", ""),
            request.POST.get("source", ""),
            request=request,
        )
        return f"Added {document.title}."

    return _act(request, part.pk, "doc-add", "documents", action)


@role_required(Role.MEMBER)
@require_POST
def delete_document(request, pk: int, document_pk: int):
    part = _live_part(pk)
    document = _child(PartDocument, part, document_pk)

    def action():
        services.delete_document(
            request.user, part.pk, document.pk, request.POST.get("reason", ""), request=request
        )
        return f"Deleted {document.title}."

    return _act(request, part.pk, f"doc-{document.pk}-del", "documents", action)


# --- the component list -------------------------------------------------------------------


@role_required(Role.VIEWER)
@require_GET
def components(request):
    lists = services.component_list()
    budget = services.mass_budget()
    groups = [
        ("aircraft", "On aircraft", lists.on_aircraft),
        ("ground", "Ground equipment", lists.ground),
    ]
    return render(
        request,
        "inventory/components.html",
        {
            "page_title": "Component list",
            "lead": "The parts in use, on the aircraft and on the ground: the bill of materials.",
            "sheet": "Components",
            "sheet_counts": [
                ("On aircraft", len(lists.on_aircraft)),
                ("Ground", len(lists.ground)),
            ],
            "groups": groups,
            "budget": budget,
            "empty": not (lists.on_aircraft or lists.ground),
        },
    )


@role_required(Role.VIEWER)
@require_GET
def components_csv(request):
    body = services.components_csv(services.component_list())
    response = HttpResponse(body, content_type="text/csv; charset=utf-8")
    name = f"components-{timezone.localdate():%Y-%m-%d}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response
