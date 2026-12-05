"""Section landing pages. Until a section is built it shows a placeholder that
says which milestone delivers it."""

from django.views.generic import TemplateView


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
activity = placeholder(
    "Activity",
    "Who did what, when and why: the audit trail of every change.",
    2,
    "audit events, newest first, filterable by person, action and date.",
)
