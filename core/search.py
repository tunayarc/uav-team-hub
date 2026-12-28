"""One search over everything the site holds (DESIGN.md, UX rules).

Each kind of content contributes one group of results. Matching is on folded
text (core.text.fold): every word of the query must appear in the item's stored
`search_text`. Milestones add their own groups here (model elements and the
requirements in 3, log entries in 4, parts in 5).
"""

from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.urls import reverse
from django.utils.formats import date_format

from .text import fold

LIMIT = 50
MAX_QUERY = 100  # characters and words read from a query: the rest is ignored
MAX_WORDS = 8


@dataclass
class Result:
    title: str
    url: str
    detail: str = ""
    subteam: str = ""
    layer: str = ""  # a model result shows its layer tag instead of a monogram


@dataclass
class Group:
    label: str
    results: list[Result] = field(default_factory=list)


def _people(words: list[str]) -> Group:
    users = get_user_model().objects.all()
    for word in words:
        users = users.filter(search_text__contains=word)
    results = [
        Result(
            title=user.full_name,
            url=reverse("person", args=[user.pk]),
            detail=" · ".join(
                p for p in (user.department, user.get_subteam_display(), user.email) if p
            ),
            subteam=user.subteam,
        )
        for user in users[:LIMIT]
    ]
    return Group("People", results)


def _matching(queryset, words):
    for word in words:
        queryset = queryset.filter(search_text__contains=word)
    return queryset


def _model_elements(words: list[str]) -> Group:
    from arch.audit_display import node_url
    from arch.models import Node

    nodes = _matching(Node.objects.live().select_related("layer"), words)
    results = [
        Result(
            title=node.label,
            url=node_url(node),
            detail=f"{node.get_kind_display()} · {node.layer.name}",
            layer=node.layer.key,
        )
        for node in nodes[:LIMIT]
    ]
    return Group("Model elements", results)


def _requirements(words: list[str]) -> Group:
    from arch.models import Requirement

    reqs = _matching(Requirement.objects.live(), words)
    url = reverse("architecture")
    results = [
        Result(
            title=f"{req.key} {req.text}",
            url=f"{url}?layer=sa#req-{req.key}",
            detail=f"Requirement · {req.get_method_display()}",
            layer="sa",
        )
        for req in reqs[:LIMIT]
    ]
    return Group("Requirements", results)


def _log_entries(words: list[str]) -> Group:
    from logbook.models import LogEntry

    entries = _matching(LogEntry.objects.live().select_related("author"), words)
    results = [
        Result(
            title=entry.title,
            url=reverse("log-entry", args=[entry.pk]),
            detail=f"{entry.get_type_display()} · {date_format(entry.date, 'j M Y')}"
            f" · {entry.author.full_name if entry.author else entry.author_label}",
            subteam=entry.subteam,
        )
        for entry in entries.order_by("-date", "-pk")[:LIMIT]
    ]
    return Group("Log entries", results)


def _parts(words: list[str]) -> Group:
    from inventory.models import PartType, Unit
    from inventory.services import match_words

    units = Prefetch("units", queryset=Unit.objects.live())
    parts = match_words(PartType.objects.live().prefetch_related(units), words)
    results = []
    for part in parts[:LIMIT]:
        count = len(part.units.all())
        detail = (part.get_category_display(), part.manufacturer)
        results.append(
            Result(
                title=str(part),
                url=reverse("inventory-part", args=[part.pk]),
                detail=" · ".join(p for p in (*detail, f"{count} unit{'s' * (count != 1)}") if p),
                layer="pa" if part.pa_node_id else "",
            )
        )
    return Group("Parts", results)


def search(query: str) -> list[Group]:
    """Groups with at least one result, for a query; empty for a blank query."""
    words = fold(query[:MAX_QUERY]).split()[:MAX_WORDS]
    if not words:
        return []
    groups = (
        _people(words),
        _model_elements(words),
        _requirements(words),
        _log_entries(words),
        _parts(words),
    )
    return [group for group in groups if group.results]
