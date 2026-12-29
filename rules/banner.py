"""What every signed-in page says about the rules: the banner and the status light (D70).

Two queries, whatever the data: the active version's checks that have an open alert or could
not run, and the version with its count of elimination risks not checked. Read side only.
"""

import logging
from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Count, Exists, FilteredRelation, OuterRef, Q, Subquery
from django.urls import reverse
from django.utils import timezone

from .models import (
    Alert,
    Compliance,
    Confirmation,
    Rule,
    RulebookVersion,
    RuleCheck,
    VersionStatus,
)
from .status import OUTCOME_TR, SERIOUS, Finding, RuleView, check_view, lower_first, pages_of

logger = logging.getLogger(__name__)

DESKTOP_LINES, PHONE_LINES = 3, 1


@dataclass
class Line:
    """One elimination or cannot-fly rule in the banner."""

    url: str
    outcome: str
    outcome_tr: str
    finding: Finding
    where: str  # "2026 V7, pp. 34 and 61"
    spoken_where: str  # "2026 V7, pages 34 and 61"
    inferred_from: str
    red: bool  # broken now; else violet, on a plain background

    @property
    def tone(self) -> str:
        return "st-fail" if self.red else "st-partial"

    @property
    def icon(self) -> str:
        return "fail" if self.red else "partial"


@dataclass
class Status:
    available: bool = True
    version: str = ""  # empty: no rulebook is active
    lines: list = field(default_factory=list)
    broken_serious: int = 0
    unconfirmed_serious: int = 0
    broken: int = 0  # rules of every outcome at risk now
    unconfirmed: int = 0  # rules with an open alert that is not proven either way
    to_check: int = 0  # elimination and cannot-fly rules not checked
    errors: int = 0  # checks that could not run

    @property
    def summary(self) -> str:
        """The status light's name: "Rules, 2026 V7: 1 broken, 31 to check"."""
        if not self.available:
            return "Rules: status unavailable"
        if not self.version:
            return "Rules: no rulebook is active"
        parts = [f"{self.broken} broken"]
        if self.unconfirmed:
            parts.append(f"{self.unconfirmed} not confirmed")
        parts.append(f"{self.to_check} to check")
        if self.errors:
            parts.append(f"{self.errors} check{'s' * (self.errors > 1)} could not run")
        return f"Rules, {self.version}: {', '.join(parts)}"

    @property
    def heading(self) -> str:
        parts = []
        if self.broken_serious:
            parts.append(f"Broken rules, {self.broken_serious}")
        if self.unconfirmed_serious:
            parts.append(f"Rules not confirmed fixed, {self.unconfirmed_serious}")
        return ". ".join(parts) or "Rule checks that could not run"

    def _more(self, shown: int) -> "More | None":
        hidden = self.lines[shown:]
        if not hidden:
            return None
        red = all(line.red for line in hidden)
        noun = "broken rule" if red else "rule"
        url = reverse("rules") + ("?status=broken" if red else "")
        return More(f"{len(hidden)} more {noun}{'s' * (len(hidden) > 1)}", url)

    @property
    def more_desktop(self) -> "More | None":
        return self._more(DESKTOP_LINES)

    @property
    def more_phone(self) -> "More | None":
        return self._more(PHONE_LINES)


@dataclass(frozen=True)
class More:
    text: str
    url: str


def _flagged(now) -> list[RuleView]:
    """The active rules with an open alert or a check that could not run, with those checks."""
    rows = (
        RuleCheck.objects.live()
        .filter(rule__deleted_at__isnull=True, rule__version__status=VersionStatus.ACTIVE)
        .annotate(open=FilteredRelation("alerts", condition=Q(alerts__cleared_at__isnull=True)))
        .filter(Q(open__isnull=False) | Q(state__error_at__isnull=False))
        .select_related("open", "state", "rule__version", "measurement_type", "capability")
        .order_by("rule__order", "rule_id", "pk")
    )
    views: dict[int, RuleView] = {}
    for check in rows:
        view = views.setdefault(check.rule_id, RuleView(check.rule, [], None))
        view.checks.append(check_view(check, getattr(check, "open", None), now))
    return list(views.values())


def _line(view: RuleView) -> Line:
    rule = view.rule
    # The check that is at risk now speaks before one that is only not confirmed.
    one = min(view.checks, key=lambda c: (c.alert is None, c.status != Compliance.AT_RISK))
    proven = one.alert is not None and one.status == Compliance.AT_RISK
    finding = one.finding
    if one.alert is None:
        finding = Finding().add(f"{one.subject}: {lower_first(one.reason_text)}")
    pages = pages_of(rule)
    many = len(pages) > 1
    joined = f"{', '.join(pages[:-1])} and {pages[-1]}" if many else pages[0]
    return Line(
        url=view.url,
        outcome=rule.get_outcome_display(),
        outcome_tr=OUTCOME_TR[rule.outcome],
        finding=finding,
        where=f"{rule.version}, {'pp.' if many else 'p.'} {joined}",
        spoken_where=f"{rule.version}, page{'s' * many} {joined}",
        inferred_from=pages[-1] if rule.outcome_inferred else "",
        red=proven,
    )


def _version_with_count(now) -> RulebookVersion | None:
    """The active version and its elimination risks that are not checked, in one query."""
    checks = RuleCheck.objects.live().filter(rule=OuterRef("pk"))
    at_risk = checks.filter(state__status=Compliance.AT_RISK).exclude(state__applies_from__gt=now)
    unproven = checks.filter(
        Q(state__isnull=True)
        | ~Q(state__status=Compliance.COMPLIANT)
        | Q(state__applies_from__gt=now)
        | Q(state__error_at__isnull=False)
    )
    confirmed = Confirmation.objects.filter(
        rule=OuterRef("pk"),
        withdrawn_at__isnull=True,
        confirmed_at__gte=OuterRef("version__activated_at"),
    )
    open_alert = Alert.objects.filter(check_row__rule=OuterRef("pk"), cleared_at__isnull=True)
    to_check = (
        Rule.objects.live()
        .filter(version=OuterRef("pk"), outcome__in=SERIOUS)
        .filter(~Exists(open_alert), ~Exists(at_risk))
        .filter(Exists(unproven) | (~Exists(checks) & ~Exists(confirmed)))
        .order_by()
        .values("version")
        .annotate(n=Count("pk"))
        .values("n")
    )
    return (
        RulebookVersion.objects.live()
        .filter(status=VersionStatus.ACTIVE)
        .annotate(to_check=Subquery(to_check))
        .first()
    )


def _read(now) -> Status:
    version = _version_with_count(now)
    if version is None:
        return Status()
    views = _flagged(now)
    serious = sorted(
        (v for v in views if v.serious),
        # What is broken now comes first: a phone shows one line only.
        key=lambda v: (not v.alerts, not v.proven, SERIOUS.index(v.rule.outcome), v.rule.order),
    )
    return Status(
        version=str(version),
        lines=[_line(v) for v in serious],
        broken_serious=sum(1 for v in serious if v.alerts and v.proven),
        unconfirmed_serious=sum(1 for v in serious if v.alerts and not v.proven),
        broken=sum(1 for v in views if v.alerts and v.proven),
        unconfirmed=sum(1 for v in views if v.alerts and not v.proven),
        to_check=version.to_check or 0,
        errors=sum(1 for v in views for c in v.checks if c.errored),
    )


def load() -> Status:
    """Never breaks the page: a failure reads as "unavailable", not as "all well"."""
    try:
        with transaction.atomic():  # on PostgreSQL an error would spoil the whole request
            return _read(timezone.now())
    except Exception:
        logger.exception("The rule status could not be read")
        return Status(available=False)
