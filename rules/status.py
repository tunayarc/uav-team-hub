"""What the pages say about each rule: its status, what each check found, and what is
needed to close an open alert.

This is the read side only. It never runs a check and never writes: it reads what
`rules.services.recheck` last stored (`CheckState`), the open alerts and the confirmations.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.db.models import Prefetch
from django.urls import reverse

from core.dates import short_date
from core.text import fold
from inventory.models import Category, PartType, Unit
from logbook.models import LogEntry

from . import checks
from .checks import HISTORY, Reason
from .models import (
    Alert,
    CheckType,
    Compliance,
    Confirmation,
    Outcome,
    Rule,
    RulebookVersion,
    RuleCheck,
    Section,
)

# Red marks these, violet the rest (docs/plans/milestone-3b.md, "Colours").
MAJOR = {
    Outcome.ELIMINATED,
    Outcome.CANNOT_FLY,
    Outcome.LOSES_ATTEMPT,
    Outcome.FLIGHT_FAILED,
    Outcome.TASK_CHAIN,
}
# The elimination risks: listed first, and the only ones that raise the banner (D70).
SERIOUS = [Outcome.ELIMINATED, Outcome.CANNOT_FLY]
# The team's Turkish word beside each English label (D42).
OUTCOME_TR = {
    Outcome.ELIMINATED: "ELEME",
    Outcome.CANNOT_FLY: "UÇAMAZ",
    Outcome.LOSES_ATTEMPT: "UÇUŞ HAKKI KAYBI",
    Outcome.FLIGHT_FAILED: "UÇUŞ BAŞARISIZ",
    Outcome.TASK_CHAIN: "GÖREV ZİNCİRİ",
    Outcome.MANDATORY: "ŞART",
    Outcome.SCORE_LOSS: "PUAN KAYBI",
    Outcome.PENALTY: "CEZA",
}
# Confirming one of these means the team has been told (D69): no fact can be checked yet.
BRIEFED = {
    "no-interference",
    "no-power-without-approval",
    "no-unauthorised-run",
    "no-sabotage",
    "helmets",
    "safety-measures",
}

# Broken: at risk now. Unconfirmed: an alert is open, but nothing shows either way (D72).
BROKEN, UNCONFIRMED = "broken", "unconfirmed"
NOT_CHECKED, COMPLIANT = "not_checked", "compliant"
STATUS_CHOICES = [
    (BROKEN, "Broken"),
    (UNCONFIRMED, "Not confirmed fixed"),
    (NOT_CHECKED, "Not checked"),
    (COMPLIANT, "Compliant"),
]

_UNIT_WORDS = {"g": "grams", "s": "seconds", "m": "metres"}


def number(value: Decimal | None) -> str:
    return "" if value is None else f"{value.normalize():f}"


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def title_of(code: str) -> str:
    """The code in words, as the page's heading: "Mass limit"."""
    return code.replace("-", " ").capitalize()


def pages_of(rule: Rule) -> list[str]:
    """The quote's page and the others, in order: ["34", "61"]."""
    others = [page for page in rule.other_pages.split(", ") if page]
    return sorted({str(rule.page), *others}, key=int)


def pages_text(rule: Rule, short: bool = True) -> str:
    pages = pages_of(rule)
    word = ("p." if len(pages) == 1 else "pp.") if short else "page" + "s" * (len(pages) > 1)
    joined = pages[0] if len(pages) == 1 else f"{', '.join(pages[:-1])} and {pages[-1]}"
    return f"{word} {joined}"


@dataclass
class Finding:
    """One line about what a check found: "Take-off mass 4120 g, limit 4000 g".

    `parts` is a list of (text, spoken): `spoken` replaces the text for a screen reader
    ("g" reads as "grams"), and is empty where the text reads well as it is."""

    parts: list = field(default_factory=list)

    def add(self, text: str, spoken: str = "") -> "Finding":
        self.parts.append((text, spoken))
        return self

    def amount(self, value: Decimal, unit: str) -> "Finding":
        self.add(number(value))
        return self.add(f" {unit}", f" {_UNIT_WORDS.get(unit, unit)}") if unit else self

    @property
    def text(self) -> str:
        return "".join(text for text, _ in self.parts)

    @property
    def spoken(self) -> str:
        return "".join(spoken or text for text, spoken in self.parts)


@dataclass
class CheckView:
    check: RuleCheck
    alert: Alert | None
    status: str
    reason: str
    value: Decimal | None
    errored: bool
    since: datetime | None
    evidence: list

    @property
    def subject(self) -> str:
        return checks.subject(self.check)

    @property
    def reason_text(self) -> str:
        if self.errored:
            return Reason.ERROR.label
        return Reason(self.reason).label if self.reason else "Not run yet"

    @property
    def limit(self) -> Decimal | None:
        return checks.limit_of(self.check)

    @property
    def finding(self) -> Finding:
        """What it says now; for an open alert that is no longer proven, both."""
        if self.alert is not None and self.status != Compliance.AT_RISK:
            return self._unproven()
        out = Finding()
        kind = self.check.type
        if self.value is None or kind == CheckType.CAPABILITY:
            return out.add(f"{self.subject}: {lower_first(self.reason_text)}")
        if kind == CheckType.UNIT_COUNT:
            out.add(f"{self.subject}: {number(self.value)}, limit {self.check.units}")
            return out
        out.add(f"{self.subject} ").amount(self.value, self.check.unit)
        return out.add(", limit ").amount(self.limit, self.check.unit)

    def _unproven(self) -> Finding:
        out = Finding().add(f"Not confirmed fixed: {lower_first(self.subject)}")
        was = self.alert.raised_value
        if was is not None:
            out.add(" was ").amount(was, self.check.unit)
        if was is not None and self.value is not None and self.value != was:
            out.add(", now ").amount(self.value, self.check.unit)
        return out.add(f". {self.reason_text}")

    @property
    def can_correct(self) -> bool:
        """Whether `services.close_as_corrected` would accept this alert now (D73)."""
        return (
            self.alert is not None
            and not self.errored
            and self.status == Compliance.NOT_CHECKED
            and self.reason in HISTORY
        )

    @property
    def to_close(self) -> str:
        """What is needed to close the open alert. Never advises recording anything that
        is not true (D74)."""
        if self.errored:
            return "The check could not run. It is tried again at the next save."
        if self.can_correct:
            return (
                "Only an admin can close it, as “Record corrected”, and only if the aircraft "
                "itself never broke this rule."
            )
        check, limit = self.check, f"{number(self.limit)} {self.check.unit}".rstrip()
        kind = check.type
        category = Category(check.category).label.lower() if check.category else ""
        if self.status == Compliance.AT_RISK:
            if kind == CheckType.MASS_MAX:
                return (
                    f"Bring the aircraft to {limit} or less, then log a new loaded weighing. "
                    "The parts on the aircraft must add up to no more either."
                )
            if kind == CheckType.UNIT_COUNT:
                return f"Have no more than {check.units} {category} units on the aircraft."
            if kind == CheckType.MEASUREMENT_MAX:
                return f"Log a new measurement of {limit} or less, taken on a new run."
            if kind == CheckType.CAPABILITY:
                return "Log a new test in which it succeeds."
            return (
                f"The {category} on the aircraft must be the one that was inspected. If it was "
                "changed before the inspection and only recorded afterwards, the app cannot "
                "close this yet: leave the inspection time as it is."
            )
        needed = {
            Reason.UNWEIGHED: "Weigh every part on the aircraft.",
            Reason.NOTHING_FITTED: "Record the parts that are on the aircraft in the inventory.",
            Reason.PAYLOADS_MISSING: f"Put the {check.units} payloads on the aircraft.",
            Reason.HEAVIER_PAYLOAD: "Have the heaviest payloads on the aircraft, all weighed.",
            Reason.NOT_LOGGED: "Log the measurement in the project log.",
            Reason.OTHER_UNIT: f"The measurement type must be in {check.unit} again.",
            Reason.TOO_FEW: f"Put {check.units} {category} units on the aircraft.",
            Reason.NO_RESULT: "Log a test with its result.",
            Reason.NOT_IN_MODEL: "The capability must be in the system model again.",
            Reason.NO_INSPECTION: "An admin marks the inspection date on the calendar.",
            Reason.INSPECTION_AHEAD: "It is compared again after the inspection.",
            Reason.INSPECTION_TODAY: (
                "Record every part change, then an admin enters the time the inspection was "
                "really passed."
            ),
            Reason.CHANGED_THAT_DAY: (
                "Record every part change, then an admin enters the time the inspection was "
                "really passed."
            ),
            Reason.PART_EDITED: "Set the name, make and category back to what was inspected.",
            Reason.SPARE_FITTED: "Fit the inspected unit again.",
            Reason.PART_OFF: "Put the inspected part back on the aircraft.",
        }
        return needed.get(self.reason, "The data must show that the rule is met.")


@dataclass
class RuleView:
    rule: Rule
    checks: list
    confirmation: Confirmation | None

    @property
    def alerts(self) -> list:
        return [one for one in self.checks if one.alert is not None]

    @property
    def status(self) -> str:
        if self.proven:
            return BROKEN
        if self.alerts:
            return UNCONFIRMED
        if not self.checks:
            return COMPLIANT if self.confirmation else NOT_CHECKED
        # A check that could not run never looks like "all well".
        ok = all(one.status == Compliance.COMPLIANT and not one.errored for one in self.checks)
        return COMPLIANT if ok else NOT_CHECKED

    @property
    def proven(self) -> bool:
        """At risk by what the data says now."""
        return any(one.status == Compliance.AT_RISK for one in self.checks)

    @property
    def serious(self) -> bool:
        return self.rule.outcome in SERIOUS

    @property
    def outcome_tr(self) -> str:
        return OUTCOME_TR[self.rule.outcome]

    @property
    def major(self) -> bool:
        return self.rule.outcome in MAJOR

    @property
    def label(self) -> str:
        return {
            BROKEN: "At risk",
            UNCONFIRMED: "Not confirmed fixed",
            NOT_CHECKED: "Not checked",
            COMPLIANT: "Compliant",
        }[self.status]

    @property
    def tone(self) -> str:
        """The status class: its colour (DESIGN.md §3)."""
        if self.status == BROKEN:
            return "st-fail" if self.major else "st-partial"
        if self.status == UNCONFIRMED:
            return "st-partial"
        if self.status == COMPLIANT:
            return "st-pass"
        return "st-partial" if self.serious else "st-todo"

    @property
    def icon(self) -> str:
        return {BROKEN: "fail", UNCONFIRMED: "partial", COMPLIANT: "pass"}.get(self.status, "todo")

    @property
    def how(self) -> str:
        return "Automatic" if self.checks else "By a member"

    @property
    def confirm_label(self) -> str:
        briefed = self.rule.section == Section.CONDUCT or self.rule.code in BRIEFED
        return "The team has been briefed" if briefed else "Confirm"

    @property
    def title(self) -> str:
        return title_of(self.rule.code)

    @property
    def url(self) -> str:
        return reverse("rules-rule", args=[self.rule.version_id, self.rule.code])

    @property
    def page_label(self) -> str:
        return pages_text(self.rule)

    @property
    def findings(self) -> list:
        """What the broken checks say, for the list."""
        return [one.finding for one in self.checks if one.alert or one.status == "at_risk"]

    def matches(self, words: list[str]) -> bool:
        rule = self.rule
        text = fold(
            " ".join([rule.code, self.title, rule.summary_en, rule.quote_tr, self.section_label])
        )
        return all(word in text for word in words)

    @property
    def section_label(self) -> str:
        return Section(self.rule.section).label


def check_view(check: RuleCheck, alert: Alert | None, now: datetime) -> CheckView:
    state = getattr(check, "state", None)
    if state is None:
        return CheckView(check, alert, Compliance.NOT_CHECKED, "", None, False, None, [])
    return CheckView(
        check=check,
        alert=alert,
        status=state.status_on(now),
        reason=checks.reason_on(state.reason, state.applies_from, now) if state.reason else "",
        value=state.value,
        errored=state.error_at is not None,
        since=state.checked_at,
        evidence=state.evidence,
    )


def rule_views(version: RulebookVersion, now: datetime, **only) -> list[RuleView]:
    """The version's rules (all, or those `only` picks), in order. Four queries."""
    live = RuleCheck.objects.live().select_related("measurement_type", "capability", "state")
    rules = list(
        Rule.objects.live()
        .filter(version=version, **only)
        .prefetch_related(Prefetch("checks", queryset=live, to_attr="live_checks"))
        .order_by("order", "pk")
    )
    alerts = {
        alert.check_row_id: alert
        for alert in Alert.objects.filter(check_row__rule__in=rules, cleared_at__isnull=True)
    }
    confirmations = {}
    if version.activated_at is not None:
        # One made before the version was last activated no longer counts.
        rows = Confirmation.objects.filter(
            rule__in=rules, withdrawn_at__isnull=True, confirmed_at__gte=version.activated_at
        ).select_related("confirmed_by")
        confirmations = {row.rule_id: row for row in rows}
    views = []
    for rule in rules:
        rule.version = version
        rows = []
        for check in rule.live_checks:
            check.rule = rule
            rows.append(check_view(check, alerts.get(check.pk), now))
        confirmation = None if rows else confirmations.get(rule.pk)
        views.append(RuleView(rule, rows, confirmation))
    return views


@dataclass(frozen=True)
class Source:
    label: str
    url: str
    note: str = ""


def sources(evidence: list, masses: bool = False) -> list[Source]:
    """The data behind a finding, as links. Deleted items are left out. Three queries at
    most. `masses`: what each unit weighs, heaviest first."""
    ids: dict[str, list[int]] = {}
    for kind, pk in evidence:
        ids.setdefault(kind, []).append(pk)
    out = []
    if ids.get("entry"):
        rows = LogEntry.objects.live().filter(pk__in=ids["entry"]).select_related("author")
        for entry in rows.order_by("-date", "-pk"):
            by = entry.author.full_name if entry.author else entry.author_label
            note = f"{short_date(entry.date)}, {by}"
            out.append(Source(entry.title, reverse("log-entry", args=[entry.pk]), note))
    if ids.get("unit"):
        rows = Unit.objects.live().filter(pk__in=ids["unit"]).select_related("part_type")
        order = ["-part_type__mass_g"] if masses else []
        for unit in rows.order_by(*order, "part_type__name", "pk"):
            url = f"{reverse('inventory-part', args=[unit.part_type_id])}#unit-{unit.pk}"
            mass = unit.part_type.mass_g if masses else None
            note = "" if mass is None else f"{number(mass)} g"
            out.append(Source(f"{unit.part_type} {unit.label}", url, note))
    if ids.get("part"):
        for part in PartType.objects.live().filter(pk__in=ids["part"]).order_by("name", "pk"):
            out.append(Source(str(part), reverse("inventory-part", args=[part.pk])))
    return out
