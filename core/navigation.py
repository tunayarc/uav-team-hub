"""Main navigation: one entry per top-level section, in display order.

`name` is the URL name of the section's landing page. Pages inside a section
use URL names starting with `<name>-` (e.g. `log-detail`) so the section tab
stays highlighted.
"""

from dataclasses import dataclass

from django.urls import reverse


@dataclass(frozen=True)
class NavItem:
    name: str
    label: str


NAV_ITEMS = (
    NavItem("architecture", "Architecture"),
    NavItem("log", "Project log"),
    NavItem("analysis", "Test analysis"),
    NavItem("inventory", "Inventory"),
    NavItem("glossary", "Glossary"),
    NavItem("activity", "Activity"),
)


def nav_for(url_name: str | None) -> list[dict]:
    """Return the navigation entries with their URL and active flag."""
    url_name = url_name or ""
    return [
        {
            "label": item.label,
            "url": reverse(item.name),
            "active": url_name == item.name or url_name.startswith(item.name + "-"),
        }
        for item in NAV_ITEMS
    ]
