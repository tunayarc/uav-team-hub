"""Inventory pages and downloads (SPEC §8)."""

from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_safe

from accounts.models import Role
from accounts.permissions import role_required
from core.media import document_response

from . import services
from .forms import PartFilterForm
from .media import live_document
from .models import PartType, Unit


def _card(part: PartType) -> dict:
    """What a part's card shows. `part` comes from `services.filter_parts`."""
    images = part.images.all()
    return {
        "part": part,
        "mass": "Not weighed" if part.mass_g is None else services.grams(part.mass_g),
        "missing": services.to_verify(part),
        "units": services.unit_summary(part.units.all()),
        "documents": len(part.documents.all()),
        "image": images[0] if images else None,
        "alt": (images[0].alt or f"Photo of {part}") if images else "",
    }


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
