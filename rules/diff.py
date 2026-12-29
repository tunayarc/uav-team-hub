"""What changes between two rulebook versions, and what activating one would mean.

Read side only. Rules are matched by `code`, which names the same rule in every version.
`Activation.seen` is a fingerprint of everything the activation page shows: the service
compares it again behind the guard, so nobody activates something they have not read.
"""

import hashlib
import json
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from inventory.models import Category
from logbook.models import MeasurementType

from . import services, status
from .audit_display import CHOICES, RULE_LABELS
from .importer import check_snapshot, rule_snapshot, score_snapshot
from .models import (
    SCORE_FIELDS,
    CheckType,
    Compliance,
    Outcome,
    RulebookVersion,
    ScoreStructure,
)

HEADER = ("year", "revision", "published_on", "source_name", "source_sha256")
PAGE_FIELDS = {"page", "other_pages"}


def snapshots(version: RulebookVersion) -> dict[str, dict]:
    """{code: everything about the rule}, in the rulebook's order. Five queries at most."""
    rules = version.rules.live().prefetch_related(
        "requirements", "capabilities", "checks__measurement_type", "checks__capability"
    )
    return {rule.code: rule_snapshot(rule) for rule in rules.order_by("order", "pk")}


def fingerprint(*parts) -> str:
    text = json.dumps(parts, sort_keys=True, cls=DjangoJSONEncoder)
    return hashlib.sha256(text.encode()).hexdigest()


def header(version: RulebookVersion) -> dict:
    return {name: getattr(version, name) for name in HEADER}


def version_seen(version: RulebookVersion) -> str:
    return fingerprint(version.pk, version.status, header(version))


def rule_seen(version: RulebookVersion, snapshot: dict | None) -> str:
    return fingerprint(version.pk, version.status, snapshot)


# --- in words -------------------------------------------------------------------------------


def check_text(row: dict, types: dict[str, str]) -> str:
    """ "Take-off mass at most 4000 g (Payload, 2 units, Take-off mass, loaded)"."""
    text = CheckType(row["type"]).label
    if row.get("limit"):
        text += f" {row['limit']} {row['unit']}"
    more = []
    if row.get("category"):
        more.append(Category(row["category"]).label)
    if row.get("units"):
        more.append(f"{row['units']} unit{'s' * (row['units'] != 1)}")
    if row.get("measurement_type"):
        more.append(types.get(row["measurement_type"], row["measurement_type"]))
    if row.get("capability"):
        more.append(row["capability"])
    return f"{text} ({', '.join(more)})" if more else text


def type_labels() -> dict[str, str]:
    return dict(MeasurementType.objects.values_list("code", "label"))


def field_text(name: str, value, types: dict[str, str]) -> str:
    if value in (None, "", []):
        return "–"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if name == "checks":
        return "; ".join(check_text(row, types) for row in value)
    if name in CHOICES and value in CHOICES[name].values:
        return CHOICES[name](value).label
    return ", ".join(value) if isinstance(value, list) else str(value)


@dataclass(frozen=True)
class Change:
    name: str
    label: str
    old: str
    new: str


def changes(old: dict, new: dict, types: dict[str, str]) -> list[Change]:
    """Field by field; only the fields that both have and that differ."""
    return [
        Change(name, label, field_text(name, old[name], types), field_text(name, new[name], types))
        for name, label in RULE_LABELS.items()
        if name in old and name in new and old[name] != new[name]
    ]


def score_changes(old: dict | None, new: dict | None) -> list[Change]:
    """The formula's numbers that differ; every one if only one version has a formula."""

    def text(row, name):
        if row is None:
            return "–"
        return ScoreStructure(row[name]).label if name == "structure" else str(row[name])

    return [
        Change(name, label, text(old, name), text(new, name))
        for name, label in SCORE_FIELDS.items()
        if (old or {}).get(name) != (new or {}).get(name)
    ]


# --- two versions ------------------------------------------------------------------------


@dataclass(frozen=True)
class Entry:
    code: str
    summary: str
    outcome: str
    changes: list = field(default_factory=list)

    @property
    def title(self) -> str:
        return status.title_of(self.code)


@dataclass(frozen=True)
class Weaker:
    code: str
    texts: list

    @property
    def title(self) -> str:
        return status.title_of(self.code)


@dataclass
class Diff:
    old: RulebookVersion
    new: RulebookVersion
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    changed: list = field(default_factory=list)
    moved: list = field(default_factory=list)  # only the page is another one
    weaker: list = field(default_factory=list)
    formula: list = field(default_factory=list)  # changes of the score formula
    same: int = 0

    @property
    def nothing(self) -> bool:
        return not (self.added or self.removed or self.changed or self.moved or self.formula)


def _reads(check: dict) -> tuple:
    """Which check it is: the type and the data it looks at. A rule has one mass check."""
    if check["type"] == CheckType.MASS_MAX:
        return (check["type"],)
    names = ("type", "category", "measurement_type", "capability")
    return tuple(check.get(name) for name in names)


def _weaker_check(old: dict, new: dict | None, types) -> list[str]:
    if new is None:
        return [f"No longer checked: {check_text(old, types)}."]
    out = []
    if old.get("unit") != new.get("unit"):
        out.append(f"The limit has another unit: {old['unit']} before, {new['unit']} now.")
    elif old.get("limit") and float(new["limit"]) > float(old["limit"]):
        out.append(f"Limit raised from {old['limit']} to {new['limit']} {new['unit']}.")
    if old["type"] == CheckType.UNIT_COUNT and new["units"] > old["units"]:
        out.append(f"More units allowed: {old['units']} before, {new['units']} now.")
    if old["type"] == CheckType.MASS_MAX:
        if new["units"] < old["units"]:
            out.append(
                f"Fewer payloads must be on for the mass: {old['units']} before, "
                f"{new['units']} now."
            )
        if any(old[name] != new[name] for name in ("category", "measurement_type")):
            out.append(f"The mass check reads other data: {check_text(new, types)}.")
    return out


def weaker(old: dict, new: dict | None, types: dict[str, str]) -> list[str]:
    """In what way the new text asks less of us than the old one, or checks less."""
    if new is None:
        out = [f"Removed. If broken: {Outcome(old['outcome']).label}."]
        return out + [t for one in old["checks"] for t in _weaker_check(one, None, types)]
    out, order = [], Outcome.values  # worst first
    if order.index(new["outcome"]) > order.index(old["outcome"]):
        before, now = Outcome(old["outcome"]).label, Outcome(new["outcome"]).label
        out.append(f"If broken: {before} before, {now} now.")
    if new["discretionary"] and not old["discretionary"]:
        out.append("The officials now decide whether it eliminates.")
    left = {_reads(one): one for one in new["checks"]}
    for one in old["checks"]:
        out += _weaker_check(one, left.get(_reads(one)), types)
    return out


def compare(old: RulebookVersion, new: RulebookVersion, before=None, after=None) -> Diff:
    before = snapshots(old) if before is None else before
    after = snapshots(new) if after is None else after
    types, result = type_labels(), Diff(old, new)

    def entry(code, row, found=()):
        return Entry(code, row["summary_en"], Outcome(row["outcome"]).label, list(found))

    for code, row in after.items():
        was = before.get(code)
        if was is None:
            result.added.append(entry(code, row))
        elif found := changes(was, row, types):
            only_page = {one.name for one in found} <= PAGE_FIELDS
            (result.moved if only_page else result.changed).append(entry(code, row, found))
        else:
            result.same += 1
    for code, row in before.items():
        if code not in after:
            result.removed.append(entry(code, row))
    worst = Outcome.values
    for code, row in sorted(before.items(), key=lambda item: worst.index(item[1]["outcome"])):
        if texts := weaker(row, after.get(code), types):
            result.weaker.append(Weaker(code, texts))
    was, now = score_snapshot(old), score_snapshot(new)
    result.formula = score_changes(was, now)
    if was and not now:
        lost = f"{new} has none, so the site shows no score while it is active."
        result.weaker.append(Weaker("score-formula", [lost]))
    return result


# --- before an activation ----------------------------------------------------------------------


@dataclass(frozen=True)
class Closing:
    """An open alert that activating another version closes."""

    title: str
    text: str
    then: str
    returns: bool  # it is raised again at once while the data breaks the rule


@dataclass
class Activation:
    version: RulebookVersion
    old: RulebookVersion | None
    diff: Diff | None
    alerts: list
    confirmed: int  # confirmations that count today; none of them carries over
    manual: int  # rules of the new version that a member confirms
    blockers: list
    seen: str

    @property
    def must_read(self) -> bool:
        """Something is lost for good, so the admin ticks that they have read it."""
        weaker = self.diff is not None and bool(self.diff.weaker)
        return weaker or any(not one.returns for one in self.alerts)


def _closing(view, one, after: dict) -> Closing:
    row = after.get(view.rule.code)
    mine = check_snapshot(one.check)
    left = {_reads(check): check for check in row["checks"]} if row else {}
    kept = left.get(_reads(mine))
    milder = kept is not None and bool(_weaker_check(mine, kept, {}))
    proven = one.status == Compliance.AT_RISK and not one.errored
    if kept is None:
        then = "Closes. The new version does not check this."
    elif milder:
        then = "Closes, and may not come back: the new version asks less here."
    elif proven:
        then = "Closes, and is raised again at once while the data breaks the new rule."
    else:
        then = "Closes and does not come back, although nothing shows that it was fixed."
    returns = kept is not None and proven and not milder
    return Closing(view.title, one.finding.text, then, returns)


def activation(version: RulebookVersion) -> Activation:
    """What the activation page shows. `version` is a draft or an archived version."""
    old = services.active_version()
    after = snapshots(version)
    before = snapshots(old) if old else {}
    views = status.rule_views(old, timezone.now()) if old else []
    broken = [(view, one) for view in views for one in view.alerts]
    blockers = [] if after else [f"{version} has no rules."]
    try:
        services.refuse_unreadable_types(version)
    except ValidationError as error:
        blockers += error.messages
    return Activation(
        version=version,
        old=old,
        diff=compare(old, version, before, after) if old else None,
        alerts=[_closing(view, one, after) for view, one in broken],
        confirmed=sum(1 for view in views if view.confirmation),
        manual=sum(1 for row in after.values() if not row["checks"]),
        blockers=blockers,
        seen=fingerprint(
            [
                version.pk,
                version.status,
                header(version),
                list(after.items()),
                score_snapshot(version),
            ],
            [old.pk, old.activated_at, list(before.items()), score_snapshot(old)] if old else None,
            sorted([one.alert.pk, one.status, one.errored] for _, one in broken),
        ),
    )
