"""Main navigation: one entry per top-level section, in display order.

`name` is the URL name of the section's landing page. Pages inside a section
use URL names starting with `<name>-` (e.g. `log-detail`) so the section stays
highlighted.

On a desktop every entry is in the left rail. On a phone the `tab` entries are
in the bottom tab bar and the rest open from its More button (DESIGN.md). A `minor`
entry is not in the list: it is a small link at the foot of the rail and last in More.
"""

from dataclasses import dataclass

from django.urls import reverse


@dataclass(frozen=True)
class NavItem:
    name: str
    label: str
    short: str  # phone tab bar label
    icon: str  # symbol id in templates/_icons.html
    tab: bool = False  # in the phone tab bar (else under More)
    minor: bool = False  # rarely needed: after everything else


NAV_ITEMS = (
    NavItem("architecture", "Architecture", "Architecture", "layers", tab=True),
    NavItem("log", "Project log", "Log", "log", tab=True),
    NavItem("analysis", "Test analysis", "Tests", "tests", tab=True),
    NavItem("inventory", "Inventory", "Inventory", "box", tab=True),
    NavItem("rules", "Rules", "Rules", "rules"),
    NavItem("score", "Score", "Score", "score"),
    NavItem("calendar", "Calendar", "Calendar", "calendar"),
    NavItem("team", "Team", "Team", "people"),
    NavItem("activity", "Activity", "Activity", "pulse"),
    NavItem("glossary", "Glossary", "Glossary", "book", minor=True),
)


def nav_for(url_name: str | None) -> list[dict]:
    """Return the navigation entries with their URL and active flag."""
    url_name = url_name or ""
    return [
        {
            "label": item.label,
            "short": item.short,
            "icon": item.icon,
            "tab": item.tab,
            "minor": item.minor,
            "url": reverse(item.name),
            "active": url_name == item.name or url_name.startswith(item.name + "-"),
        }
        for item in NAV_ITEMS
    ]
