"""One search over everything the site holds (DESIGN.md, UX rules).

Each kind of content contributes one group of results. Matching is on folded
text (core.text.fold): every word of the query must appear in the item's stored
`search_text`. Milestones add their own groups here (model elements and the
glossary in 3, log entries in 4, parts in 5).
"""

from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.urls import reverse

from .text import fold

LIMIT = 50


@dataclass
class Result:
    title: str
    url: str
    detail: str = ""
    subteam: str = ""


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


def search(query: str) -> list[Group]:
    """Groups with at least one result, for a query; empty for a blank query."""
    words = fold(query).split()
    if not words:
        return []
    return [group for group in (_people(words),) if group.results]
