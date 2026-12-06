"""Section landing pages. Until a section is built it shows a placeholder that
says which milestone delivers it."""

from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from accounts.models import Role
from accounts.permissions import role_required

from . import search as search_service


@login_not_required
@require_GET
def robots_txt(request):
    """The hub is private: no crawler may fetch any page (D40). Pages also say noindex."""
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain; charset=utf-8")


class PlaceholderView(TemplateView):
    template_name = "core/placeholder.html"


def placeholder(title: str, lead: str, milestone: int, coming: str):
    return PlaceholderView.as_view(
        extra_context={"page_title": title, "lead": lead, "milestone": milestone, "coming": coming}
    )


architecture = placeholder(
    "Architecture",
    "The system model in four Arcadia layers (OA, SA, LA, PA) and the progress rail.",
    3,
    "V-model, layer diagrams with traceability, allocation check, progress rail.",
)
log = placeholder(
    "Project log",
    "What we did, why, and what happened: the raw material of the paper.",
    4,
    "log entries with filters, Turkish-aware search and capability results.",
)
analysis = placeholder(
    "Test analysis",
    "Capability statistics computed from the test entries in the project log.",
    4,
    "attempts, success rate, streaks and the verified rule per capability.",
)
inventory = placeholder(
    "Inventory",
    "Every part type and physical unit, with specs, datasheets, photos and mass.",
    5,
    "part types, units, mass budget against the 4000 g MTOW.",
)
glossary = placeholder(
    "Glossary",
    "Systems-engineering terms used in the model.",
    3,
    "glossary imported from the architecture model.",
)


@role_required(Role.VIEWER)
def search(request):
    query = request.GET.get("q", "").strip()[:200]
    groups = search_service.search(query)
    return render(
        request,
        "core/search.html",
        {
            "page_title": "Search",
            "query": query,
            "groups": groups,
            "total": sum(len(g.results) for g in groups),
        },
    )


new_log_entry = role_required(Role.MEMBER)(
    placeholder(
        "New log entry",
        "Date, type, what happened, and the result. Built to take under 30 seconds on a phone.",
        4,
        "the entry form with type, capability results and photos.",
    )
)
