"""`import_rules`: load a rulebook version from data/rules/*.json as a draft (SPEC §10b).

The whole file is checked first and every problem is returned at once; nothing is written
if there is any. Rules are matched by `code`: added, changed, restored, or soft-deleted
when they left the file. Only a draft can be written: an active or archived version is
refused, under the guard, so that an activation cannot slip in between.

A new version writes one audit event that names its rules and the file's hash (as the model
import does); every later change to a draft writes one event per rule.
"""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from arch.models import Capability, Requirement
from audit.actions import Action
from audit.services import record
from core.text import clean_line
from inventory.models import Category
from logbook.models import MeasurementType

from .models import (
    CHECK_FIELDS,
    CODE,
    CODE_LENGTH,
    PAGES,
    QUESTION_LENGTH,
    QUOTE_LENGTH,
    SCORE_FIELDS,
    SCORE_NUMBERS,
    SCORE_TOTALS,
    SUMMARY_LENGTH,
    TASK_WEIGHTS,
    CheckType,
    Outcome,
    Rule,
    RulebookVersion,
    RuleCheck,
    ScoreFormula,
    ScoreStructure,
    Section,
    VersionStatus,
)
from .services import locked_admin

MAX_BYTES = 1024 * 1024
SOURCES = Path("docs/rules")
FILE_KEYS = {"year", "revision", "published_on", "source", "rules", "score"}
RULE_KEYS = {
    "code",
    "section",
    "page",
    "other_pages",
    "quote_tr",
    "summary_en",
    "outcome",
    "outcome_inferred",
    "discretionary",
    "open_question",
    "requirements",
    "capabilities",
    "checks",
}
# The order is not among them: one new rule moves all that follow it, so a new order is one
# event of the version, not one for each rule.
FIELDS = (
    "section",
    "page",
    "other_pages",
    "quote_tr",
    "summary_en",
    "outcome",
    "outcome_inferred",
    "discretionary",
    "open_question",
)
NOT_IN_FILE = "Not in the imported file"


class RulesFileError(ValueError):
    """The file cannot be imported; `problems` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass(frozen=True)
class Result:
    version: RulebookVersion
    created: bool  # False: the version was there as a draft
    updated: bool  # its own fields, its score formula or the order of its rules changed
    added: list[str]
    changed: list[str]
    removed: list[str]

    @property
    def nothing(self) -> bool:
        return not (self.created or self.updated or self.added or self.changed or self.removed)


# --- reading the file ----------------------------------------------------------------


def _no_duplicates(pairs):
    seen = dict(pairs)
    if len(seen) != len(pairs):
        twice = [key for key, n in Counter(key for key, _ in pairs).items() if n > 1]
        raise RulesFileError([f"The key {twice[0]!r} appears twice in one object."])
    return seen


def load(path) -> tuple[dict, str]:
    """The file's content and its hash."""
    with Path(path).open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise RulesFileError(["The file is larger than 1 MB."])
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise RulesFileError([f"Not a UTF-8 JSON file: {error}"]) from None
    return data, hashlib.sha256(raw).hexdigest()


class _Checker:
    def __init__(self):
        self.problems: list[str] = []
        self.requirements = dict(Requirement.objects.live().values_list("key", "pk"))
        self.capabilities = dict(Capability.objects.live().values_list("key", "pk"))
        self.types = {t.code: t for t in MeasurementType.objects.filter(retired_at__isnull=True)}

    def fail(self, where, message):
        self.problems.append(f"{where}: {message}")

    def keys(self, where, row, allowed) -> bool:
        if not isinstance(row, dict):
            self.fail(where, "must be an object")
            return False
        for key in sorted(set(row) - set(allowed)):
            self.fail(where, f"unknown field {key!r}")
        return True

    def text(self, where, row, key, limit, *, blank=False) -> str:
        value = row.get(key, "")
        if not isinstance(value, str) or value != clean_line(value):
            self.fail(where, f"{key} must be one line of plain text")
            return ""
        if not value and not blank:
            self.fail(where, f"{key} is missing")
        if len(value) > limit:
            self.fail(where, f"{key} is longer than {limit} characters")
        return value

    def whole(self, where, row, key, low, high) -> int:
        value = row.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
            self.fail(where, f"{key} must be a whole number from {low} to {high}")
            return low
        return value

    def flag(self, where, row, key) -> bool:
        value = row.get(key, False)
        if not isinstance(value, bool):
            self.fail(where, f"{key} must be true or false")
            return False
        return value

    def choice(self, where, row, key, allowed) -> str:
        value = row.get(key)
        if not isinstance(value, str) or value not in allowed:
            self.fail(where, f"{key} {value!r} is not known")
            return ""
        return value

    def links(self, where, row, key, known) -> dict[str, int]:
        """{key: pk} of the model elements a rule names."""
        value = row.get(key, [])
        if not isinstance(value, list) or not all(isinstance(one, str) for one in value):
            self.fail(where, f"{key} must be a list of keys")
            return {}
        for one in value:
            if one not in known:
                self.fail(where, f"{key}: {one} is not in the model")
        return {one: known[one] for one in value if one in known}

    def limit(self, where, row) -> Decimal | None:
        value = row.get("limit")
        try:
            number = Decimal(value) if isinstance(value, str) else None
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite() or not 0 < number < 10**9:
            self.fail(where, 'limit must be a positive number written as text, such as "4000"')
            return None
        if number != round(number, 3):
            self.fail(where, "limit has more than 3 decimals")
            return None
        return number

    def number(self, where, row, key) -> Decimal | None:
        value = row.get(key)
        try:
            number = Decimal(value) if isinstance(value, str) else None
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite() or not 0 <= number < 1000:
            self.fail(where, f'{key} must be a number written as text, such as "6"')
            return None
        if number != round(number, 2):
            self.fail(where, f"{key} has more than 2 decimals")
            return None
        return number

    def score(self, data) -> dict | None:
        """The columns of the version's ScoreFormula. The file must say `null` to have none:
        a version without a formula shows no score."""
        if "score" not in data:
            self.fail("score", 'is missing; write "score": null if this rulebook has no formula')
            return None
        row = data["score"]
        if row is None or not self.keys("score", row, SCORE_FIELDS):
            return None
        before = len(self.problems)
        out = {
            "structure": self.choice("score", row, "structure", ScoreStructure.values),
            "page": self.whole("score", row, "page", 1, 999),
            **{name: self.number("score", row, name) for name in SCORE_NUMBERS},
        }
        if len(self.problems) > before:
            return None
        if not 0 < out["manual_factor"] <= 1:
            self.fail("score", "manual_factor must be more than 0 and at most 1")
        totals = SCORE_TOTALS[out["structure"]]
        if out["video_max"] != totals["video"]:
            self.fail("score", f"video_max must be {totals['video']}")
        for task, names in TASK_WEIGHTS.items():
            total = sum(out[name] for name in names)
            if total != totals[task]:
                self.fail("score", f"the {task} weights add up to {total}, not {totals[task]}")
        return out if len(self.problems) == before else None

    def check(self, where, row) -> dict | None:
        """The columns of a RuleCheck."""
        if not isinstance(row, dict):
            self.fail(where, "must be an object")
            return None
        kind = self.choice(where, row, "type", CHECK_FIELDS)
        if not kind:
            return None
        needed = CHECK_FIELDS[kind]
        self.keys(where, row, {"type", *needed})
        out = dict.fromkeys(("limit", "units", "measurement_type", "capability"))
        out |= {"type": kind, "unit": "", "category": ""}
        before = len(self.problems)
        if "limit" in needed:
            out["limit"] = self.limit(where, row)
            out["unit"] = self.text(where, row, "unit", 20)
            if kind == CheckType.MASS_MAX and out["unit"] not in ("g", None):
                self.fail(where, "the mass limit must be in g, like the masses of the parts")
        if "category" in needed:
            out["category"] = self.choice(where, row, "category", Category.values)
        if "units" in needed:
            out["units"] = self.whole(where, row, "units", 1, 1000)
        if "measurement_type" in needed:
            code = self.choice(where, row, "measurement_type", self.types)
            out["measurement_type"] = self.types.get(code)
            if code and out["unit"] and self.types[code].unit != out["unit"]:
                self.fail(where, f"{code} is measured in {self.types[code].unit}")
        if "capability" in needed:
            key = self.choice(where, row, "capability", self.capabilities)
            out["capability"] = key or None
        return out if len(self.problems) == before else None

    def rule(self, number, row) -> dict | None:
        where = f"rule {number}"
        if not self.keys(where, row, RULE_KEYS):
            return None
        code = self.text(where, row, "code", CODE_LENGTH)
        if code:
            where = code
            if not re.match(CODE, code):
                self.fail(where, "a code has small letters, digits and hyphens only")
        out = {
            "code": code,
            "section": self.choice(where, row, "section", Section.values),
            "order": number,
            "page": self.whole(where, row, "page", 0, 999),
            "other_pages": self.text(where, row, "other_pages", 60, blank=True),
            "quote_tr": self.text(where, row, "quote_tr", QUOTE_LENGTH),
            "summary_en": self.text(where, row, "summary_en", SUMMARY_LENGTH),
            "outcome": self.choice(where, row, "outcome", Outcome.values),
            "outcome_inferred": self.flag(where, row, "outcome_inferred"),
            "discretionary": self.flag(where, row, "discretionary"),
            "open_question": self.text(where, row, "open_question", QUESTION_LENGTH, blank=True),
            "requirements": self.links(where, row, "requirements", self.requirements),
            "capabilities": self.links(where, row, "capabilities", self.capabilities),
        }
        if out["other_pages"] and not re.match(PAGES, out["other_pages"]):
            self.fail(where, 'other_pages must look like "26, 61"')
        if out["discretionary"] and out["outcome"] != Outcome.ELIMINATED:
            self.fail(where, "only an elimination can be at the officials' discretion")
        checks = row.get("checks", [])
        if not isinstance(checks, list):
            self.fail(where, "checks must be a list")
            checks = []
        found = [self.check(f"{where}, check {n}", one) for n, one in enumerate(checks, start=1)]
        out["checks"] = [one for one in found if one]
        same = Counter(identity(one) for one in out["checks"])
        if any(n > 1 for n in same.values()):
            self.fail(where, "has the same check twice")
        return out


def identity(check: dict) -> tuple:
    """What a rule may have only once (the partial unique constraints of RuleCheck)."""
    kind = check["type"]
    if kind == "mass_max":
        return (kind,)
    mtype = check["measurement_type"]
    return (kind, check["category"], mtype.code if mtype else "", check["capability"])


def check_rule(row: dict, *, order: int) -> dict:
    """One rule, held to the same rules as a line of the file. For the forms."""
    c = _Checker()
    rule = c.rule(order, row)
    if c.problems:
        code = row.get("code") or f"rule {order}"
        texts = [text.removeprefix(code).lstrip(":, ") for text in c.problems]
        raise ValidationError([text[:1].upper() + text[1:] + "." for text in texts])
    return rule


def _source(c: _Checker, data: dict) -> tuple[str, str]:
    """The name and hash of the rulebook the file quotes."""
    value = data.get("source")
    root = (Path(settings.BASE_DIR) / SOURCES).resolve()
    path = (Path(settings.BASE_DIR) / value).resolve() if isinstance(value, str) else None
    if path is None or not path.is_relative_to(root) or not path.is_file():
        c.fail("source", f"must name a rulebook file under {SOURCES.as_posix()}/")
        return "", ""
    return path.name, hashlib.sha256(path.read_bytes()).hexdigest()


def check(data) -> tuple[dict, list[dict], dict | None]:
    """The version's fields, its rules and its score formula, or RulesFileError with every
    problem."""
    c = _Checker()
    if not c.keys("file", data, FILE_KEYS):
        raise RulesFileError(c.problems)
    name, sha = _source(c, data)
    published = None
    if data.get("published_on") is not None:
        try:
            published = date.fromisoformat(data["published_on"])
        except (TypeError, ValueError):
            c.fail("published_on", "must be a date such as 2026-09-06")
    version = {
        "year": c.whole("file", data, "year", 2020, 2100),
        "revision": c.text("file", data, "revision", 20),
        "published_on": published,
        "source_name": name,
        "source_sha256": sha,
    }
    rows = data.get("rules")
    if not isinstance(rows, list) or not rows:
        c.fail("rules", "must be a list with at least one rule")
        rows = []
    rules = [c.rule(number, row) for number, row in enumerate(rows, start=1)]
    rules = [rule for rule in rules if rule]
    for code, n in Counter(rule["code"] for rule in rules).items():
        if n > 1 and code:
            c.fail(code, "appears twice")
    score = c.score(data)
    if c.problems:
        raise RulesFileError(c.problems)
    return version, rules, score


# --- writing ---------------------------------------------------------------------------


def _check_data(row: dict) -> dict:
    """A check as the audit trail keeps it: its type and the parameters it has."""
    mtype = row["measurement_type"]
    values = {
        **row,
        "limit": None if row["limit"] is None else f"{row['limit'].normalize():f}",
        "measurement_type": mtype.code if mtype else None,
    }
    return {"type": row["type"], **{key: values[key] for key in CHECK_FIELDS[row["type"]]}}


def stored_check(check: RuleCheck) -> dict:
    return {
        "type": check.type,
        "limit": check.limit,
        "unit": check.unit,
        "category": check.category,
        "units": check.units,
        "measurement_type": check.measurement_type,
        "capability": check.capability.key if check.capability else None,
    }


def check_snapshot(check: RuleCheck) -> dict:
    """One stored check, as `rule_snapshot` has it."""
    return _check_data(stored_check(check))


def _sorted(checks: list[dict]) -> list[dict]:
    return sorted((_check_data(one) for one in checks), key=lambda one: json.dumps(one))


def file_snapshot(rule: dict) -> dict:
    return {
        **{field: rule[field] for field in FIELDS},
        "requirements": sorted(rule["requirements"]),
        "capabilities": sorted(rule["capabilities"]),
        "checks": _sorted(rule["checks"]),
    }


def rule_snapshot(rule: Rule) -> dict:
    """Everything about a rule, for the audit trail. Prefetch `checks` and the links."""
    live = [one for one in rule.checks.all() if one.deleted_at is None]
    return {
        **{field: getattr(rule, field) for field in FIELDS},
        "requirements": sorted(one.key for one in rule.requirements.all()),
        "capabilities": sorted(one.key for one in rule.capabilities.all()),
        "checks": _sorted([stored_check(one) for one in live]),
    }


def score_data(row: dict) -> dict:
    """A formula as the audit trail keeps it."""
    return {
        name: f"{row[name].normalize():f}" if name in SCORE_NUMBERS else row[name]
        for name in SCORE_FIELDS
    }


def score_snapshot(version: RulebookVersion) -> dict | None:
    """The version's formula, or None if it has none."""
    formula = ScoreFormula.objects.filter(version=version).first()
    return formula and score_data({name: getattr(formula, name) for name in SCORE_FIELDS})


def add_checks(rule: Rule, checks: list[dict], capabilities: dict[str, int]) -> None:
    for row in checks:
        columns = {**row, "capability_id": capabilities.get(row["capability"])}
        del columns["capability"]
        RuleCheck.objects.create(rule=rule, **columns)


def write_rule(rule: Rule, new: dict) -> None:
    rule.order = new["order"]
    for field in FIELDS:
        setattr(rule, field, new[field])
    rule.save()
    rule.requirements.set(new["requirements"].values())
    rule.capabilities.set(new["capabilities"].values())


def import_rules(actor, data, *, file_sha256: str) -> Result:
    """Write the file's version as a draft, or bring the draft up to date with it."""
    fields, rules, score = check(data)
    with transaction.atomic():
        actor = locked_admin(actor)
        version = (
            RulebookVersion.objects.live()
            .filter(year=fields["year"], revision__iexact=fields["revision"])
            .first()
        )
        if version is None:
            return _create(actor, fields, rules, score, file_sha256)
        if version.status != VersionStatus.DRAFT:
            raise RulesFileError(
                [f"{version} is {version.get_status_display().lower()}: only a draft can change."]
            )
        return _update(actor, version, fields, rules, score)


def _create(actor, fields, rules, score, file_sha256) -> Result:
    capabilities = dict(Capability.objects.live().values_list("key", "pk"))
    version = RulebookVersion.objects.create(**fields)
    for new in rules:
        rule = Rule(version=version, code=new["code"])
        write_rule(rule, new)
        add_checks(rule, new["checks"], capabilities)
    if score:
        ScoreFormula.objects.create(version=version, **score)
    codes = [new["code"] for new in rules]
    record(
        actor=actor,
        action=Action.RULEBOOK_CREATE,
        target=version,
        after={
            **version_data(fields),
            "file_sha256": file_sha256,
            "rules": codes,
            "score": score and score_data(score),
        },
    )
    return Result(version, True, False, codes, [], [])


def version_data(fields: dict) -> dict:
    published = fields["published_on"]
    return {**fields, "published_on": published.isoformat() if published else None}


def _update_score(actor, version, score: dict | None) -> bool:
    before = score_snapshot(version)
    after = score and score_data(score)
    if before == after:
        return False
    if after is None:
        raise RulesFileError(
            [f"score: {version} has a formula. To drop it, discard the draft and import again."]
        )
    ScoreFormula.objects.update_or_create(version=version, defaults=score)
    record(
        actor=actor,
        action=Action.RULEBOOK_UPDATE,
        target=version,
        before={"score": before},
        after={"score": after},
    )
    return True


def _update(actor, version, fields, rules, score) -> Result:
    capabilities = dict(Capability.objects.live().values_list("key", "pk"))
    before = {key: getattr(version, key) for key in fields}
    header = {key for key in fields if before[key] != fields[key]}
    if header:
        for key in header:
            setattr(version, key, fields[key])
        version.save(update_fields=sorted(header))
        old, new = version_data(before), version_data(fields)
        record(
            actor=actor,
            action=Action.RULEBOOK_UPDATE,
            target=version,
            before={key: old[key] for key in sorted(header)},
            after={key: new[key] for key in sorted(header)},
        )
    have = {
        rule.code: rule
        for rule in version.rules.prefetch_related(
            "requirements", "capabilities", "checks__measurement_type", "checks__capability"
        )
    }
    moved = _reorder(actor, version, have, rules)
    scored = _update_score(actor, version, score)
    added, changed, removed = [], [], []
    for new in rules:
        rule = have.pop(new["code"], None)
        after = file_snapshot(new)
        if rule is None or rule.deleted_at is not None:
            restore_or_add(version, rule, new, actor)
            added.append(new["code"])
            continue
        old = rule_snapshot(rule)
        keys = [key for key in after if old[key] != after[key]]
        if not keys:
            continue
        write_rule(rule, new)
        if "checks" in keys:
            _delete(rule.checks.filter(deleted_at__isnull=True), actor)
            add_checks(rule, new["checks"], capabilities)
        record(
            actor=actor,
            action=Action.RULE_UPDATE,
            target=rule,
            before={key: old[key] for key in keys},
            after={key: after[key] for key in keys},
        )
        changed.append(rule.code)
    for rule in have.values():
        if rule.deleted_at is not None:
            continue
        old = rule_snapshot(rule)
        _delete(rule.checks.filter(deleted_at__isnull=True), actor)
        _delete(Rule.objects.filter(pk=rule.pk), actor)
        record(
            actor=actor,
            action=Action.RULE_DELETE,
            target=rule,
            before=old,
            reason=NOT_IN_FILE,
        )
        removed.append(rule.code)
    return Result(version, False, bool(header) or moved or scored, added, changed, removed)


def _reorder(actor, version, have, rules) -> bool:
    """The order of the rules that stay, as one event."""
    place = {new["code"]: new["order"] for new in rules}
    staying = [rule for code, rule in have.items() if code in place and rule.deleted_at is None]
    old = [rule.code for rule in sorted(staying, key=lambda rule: rule.order)]
    new = sorted(old, key=place.get)
    for rule in staying:
        if rule.order != place[rule.code]:
            rule.order = place[rule.code]
            rule.save(update_fields=["order"])
    if old == new:
        return False
    record(
        actor=actor,
        action=Action.RULEBOOK_UPDATE,
        target=version,
        before={"order": old},
        after={"order": new},
    )
    return True


def restore_or_add(version, rule, new, actor, request=None) -> Rule:
    """A code stays one row for good, so a rule that comes back is the same row."""
    capabilities = dict(Capability.objects.live().values_list("key", "pk"))
    rule = rule or Rule(version=version, code=new["code"])
    rule.deleted_at, rule.deleted_by, rule.delete_reason = None, None, ""
    write_rule(rule, new)
    add_checks(rule, new["checks"], capabilities)
    record(
        actor=actor,
        action=Action.RULE_CREATE,
        target=rule,
        after=file_snapshot(new),
        request=request,
    )
    return rule


def _delete(rows, actor) -> None:
    rows.update(deleted_at=timezone.now(), deleted_by=actor, delete_reason=NOT_IN_FILE)
