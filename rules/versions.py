"""Changing the rulebook: copy a version into a draft, edit or discard the draft, activate
it, and correct a rule of the active version (docs/plans/milestone-3b.md, "The 2027
rulebook"; D72, D77).

Every write takes `RuleGuard` first and reads the role again behind it. What the page
showed is compared with what is there now (`seen`), so nobody overwrites or activates
something they have not read.
"""

import re
from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from arch.models import Capability
from audit.actions import Action
from audit.services import record
from core.models import SHA256
from core.text import clean_line

from . import confirmations, diff, importer, services
from .models import (
    SCORE_FIELDS,
    Confirmation,
    Rule,
    RulebookVersion,
    RuleCheck,
    ScoreFormula,
    VersionStatus,
)

DRAFT, ACTIVE = VersionStatus.DRAFT, VersionStatus.ACTIVE
# A correction of one of these asks something else of the team, so whoever confirmed the
# rule must look again. A better summary does not.
MEANING = {
    "quote_tr",
    "page",
    "other_pages",
    "outcome",
    "outcome_inferred",
    "discretionary",
    "checks",
}
CHANGED = (
    "Someone changed this since you opened the page. Copy what you typed, open the page again "
    "and make your change there."
)
GONE = "That version no longer exists. Reload the page."
NOT_REMOVED = (
    "In the active version a check stays, and so does what it reads. To remove or replace "
    "one, make a new version."
)


def _version(pk) -> RulebookVersion:
    version = RulebookVersion.objects.live().filter(pk=pk).first()
    if version is None:
        raise ValidationError(GONE)
    return version


def _draft(pk) -> RulebookVersion:
    version = _version(pk)
    if version.status != DRAFT:
        raise ValidationError(
            f"{version} is {version.get_status_display().lower()}: only a draft can change."
        )
    return version


# --- a version ------------------------------------------------------------------------------


def _clean_header(fields: dict) -> dict:
    """The version's own fields, whoever calls."""
    out = {
        "year": fields["year"],
        "revision": clean_line(fields["revision"]),
        "published_on": fields.get("published_on"),
        "source_name": clean_line(fields["source_name"]),
        "source_sha256": clean_line(fields["source_sha256"]).lower(),
    }
    errors = {}
    if not isinstance(out["year"], int) or not 2020 <= out["year"] <= 2100:
        errors["year"] = "Enter a year from 2020 to 2100."
    for name, limit in (("revision", 20), ("source_name", 200)):
        if not out[name]:
            errors[name] = "This is missing."
        elif len(out[name]) > limit:
            errors[name] = f"Keep it to {limit} characters."
    if not re.match(SHA256, out["source_sha256"]):
        errors["source_sha256"] = "A SHA-256 hash has 64 characters, 0 to 9 and a to f."
    if errors:
        raise ValidationError(errors)
    return out


def _refuse_twin(fields: dict, but=None) -> None:
    twins = RulebookVersion.objects.live().filter(
        year=fields["year"], revision__iexact=fields["revision"]
    )
    if twins.exclude(pk=but).exists():
        raise ValidationError(
            {"revision": f"{fields['year']} {fields['revision']} already exists."}
        )


def copy_version(actor, source_pk, fields: dict, *, request=None) -> RulebookVersion:
    """A draft with every rule, check and link and the score formula of an active or archived
    version. States,
    alerts and confirmations belong to the old version and stay there."""
    fields = _clean_header(fields)
    with transaction.atomic():
        actor = services.locked_admin(actor)
        source = _version(source_pk)
        if source.status == DRAFT:
            raise ValidationError(f"{source} is a draft. Copy an active or archived version.")
        _refuse_twin(fields)
        version = RulebookVersion.objects.create(**fields)
        codes = _copy_rules(source, version)
        _copy_formula(source, version)
        record(
            actor=actor,
            action=Action.RULEBOOK_CREATE,
            target=version,
            after={
                **importer.version_data(fields),
                "rules": codes,
                "score": importer.score_snapshot(version),
                "copied_from": str(source),
            },
            request=request,
        )
    return version


def _copy_formula(source, version) -> None:
    formula = ScoreFormula.objects.filter(version=source).first()
    if formula is not None:
        columns = {name: getattr(formula, name) for name in SCORE_FIELDS}
        ScoreFormula.objects.create(version=version, **columns)


def _copy_rules(source, version) -> list[str]:
    old = list(source.rules.live().order_by("order", "pk"))
    names = ("code", "order", *importer.FIELDS)
    new = Rule.objects.bulk_create(
        Rule(version=version, **{name: getattr(rule, name) for name in names}) for rule in old
    )
    twin = {was.pk: now.pk for was, now in zip(old, new, strict=True)}
    for link, column in (
        (Rule.requirements.through, "requirement_id"),
        (Rule.capabilities.through, "capability_id"),
    ):
        rows = link.objects.filter(rule_id__in=twin).values_list("rule_id", column)
        link.objects.bulk_create(link(rule_id=twin[rule], **{column: pk}) for rule, pk in rows)
    columns = ("type", "limit", "unit", "category", "units", "measurement_type_id")
    columns = (*columns, "capability_id")
    checks = RuleCheck.objects.live().filter(rule_id__in=twin).order_by("pk")
    RuleCheck.objects.bulk_create(
        RuleCheck(rule_id=twin[one.rule_id], **{name: getattr(one, name) for name in columns})
        for one in checks
    )
    return [rule.code for rule in old]


def update_version(actor, pk, fields: dict, *, seen: str, request=None) -> RulebookVersion:
    """A draft's own year, revision and PDF."""
    fields = _clean_header(fields)
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _draft(pk)
        if diff.version_seen(version) != seen:
            raise ValidationError(CHANGED)
        _refuse_twin(fields, but=version.pk)
        before = diff.header(version)
        keys = [name for name in fields if before[name] != fields[name]]
        if not keys:
            return version
        for name in keys:
            setattr(version, name, fields[name])
        version.save(update_fields=keys)
        old, new = importer.version_data(before), importer.version_data(fields)
        record(
            actor=actor,
            action=Action.RULEBOOK_UPDATE,
            target=version,
            before={name: old[name] for name in keys},
            after={name: new[name] for name in keys},
            request=request,
        )
    return version


def discard_version(actor, pk, reason: str, *, request=None) -> RulebookVersion:
    """A draft that is not needed. Its rows stay in the database, marked deleted."""
    reason = services.clean_reason(reason, "Say why this draft is discarded.")
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _draft(pk)
        version.deleted_at, version.deleted_by = timezone.now(), actor
        version.delete_reason = reason
        version.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])
        codes = list(version.rules.live().values_list("code", flat=True))
        record(
            actor=actor,
            action=Action.RULEBOOK_DELETE,
            target=version,
            before={**importer.version_data(diff.header(version)), "rules": codes},
            reason=reason,
            request=request,
        )
    return version


def activate(actor, pk, reason: str, *, seen: str, read: bool, request=None) -> services.Result:
    """Activate what the page showed. The page is computed again behind the guard: a draft,
    an active rule or an alert that changed meanwhile must be read first."""
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _version(pk)
        if version.status != ACTIVE:  # the service says so itself
            now = diff.activation(version)
            if now.seen != seen:
                raise ValidationError(
                    "Something on this page changed since you opened it. Read it again, then "
                    "activate."
                )
            reason = services.clean_reason(reason, "Say why this version is being activated.")
            if now.must_read and not read:
                raise ValidationError(
                    {"read": "Tick that you have read what gets weaker and what closes."}
                )
        return services.activate_version(actor, pk, reason, request=request)


# --- a rule ---------------------------------------------------------------------------------


def _rule(version, code) -> Rule:
    rule = (
        version.rules.live()
        .filter(code=code)
        .prefetch_related(
            "requirements", "capabilities", "checks__measurement_type", "checks__capability"
        )
        .first()
    )
    if rule is None:
        raise ValidationError("That rule no longer exists. Reload the page.")
    return rule


def add_rule(actor, version_pk, row: dict, *, request=None) -> Rule:
    """A rule more in a draft. `row` is a rule as the import file writes it. A code that
    was removed comes back as the same row: a code means one rule for good."""
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _draft(version_pk)
        last = version.rules.aggregate(last=Max("order"))["last"] or 0
        new = importer.check_rule(row, order=last + 1)
        old = version.rules.filter(code=new["code"]).first()
        if old is not None and old.deleted_at is None:
            raise ValidationError({"code": f"{version} already has a rule {new['code']}."})
        return importer.restore_or_add(version, old, new, actor, request)


def save_rule(
    actor, version_pk, code: str, row: dict, *, seen: str, reason: str = "", request=None
) -> list[str]:
    """Edit a rule of a draft, or correct one of the active version with a reason. Returns
    the names of the fields that changed."""
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _version(version_pk)
        if version.status not in (DRAFT, ACTIVE):
            raise ValidationError(f"{version} is archived: its rules cannot change.")
        rule = _rule(version, code)
        old = importer.rule_snapshot(rule)
        if diff.rule_seen(version, old) != seen:
            raise ValidationError(CHANGED)
        active = version.status == ACTIVE
        reason = services.clean_reason(reason, "Say what was wrong.") if active else ""
        new = importer.check_rule({**row, "code": code}, order=rule.order)
        after = importer.file_snapshot(new)
        keys = [name for name in after if old[name] != after[name]]
        if not keys:
            return []
        if active:
            _refuse_removed_checks(old["checks"], after["checks"])
        importer.write_rule(rule, new)
        if "checks" in keys:
            _sync_checks(rule, new["checks"], actor, reason or "Edited in the draft")
        event = record(
            actor=actor,
            action=Action.RULE_UPDATE,
            target=rule,
            before={name: old[name] for name in keys},
            after={name: after[name] for name in keys},
            reason=reason,
            request=request,
        )
        if active:
            if MEANING & set(keys):
                _withdraw(actor, rule, request)
            services.refuse_unreadable_types(version)
            services.recheck("rules", event)
    return keys


def _fixed(check: dict) -> tuple:
    """What a correction cannot change: everything but the limit and the number of units."""
    return tuple(sorted((k, v) for k, v in check.items() if k not in ("limit", "units")))


def _refuse_removed_checks(old: list[dict], new: list[dict]) -> None:
    if {_fixed(one) for one in old} - {_fixed(one) for one in new}:
        raise ValidationError(NOT_REMOVED)


def _sync_checks(rule, wanted: list[dict], actor, reason: str) -> None:
    """Change a check in place, so that an open alert stays with it: a new row in its place
    would close an alert that nobody has shown to be fixed (D72)."""
    left = defaultdict(list)
    for check in rule.checks.all():
        if check.deleted_at is None:
            left[importer.identity(importer.stored_check(check))].append(check)
    missing = []
    for row in wanted:
        found = left.pop(importer.identity(row), None)
        if found is None:
            missing.append(row)
            continue
        check = found[0]
        for name in ("limit", "unit", "category", "units", "measurement_type"):
            setattr(check, name, row[name])
        check.save()
    gone = [check.pk for checks in left.values() for check in checks]
    RuleCheck.objects.filter(pk__in=gone).update(
        deleted_at=timezone.now(), deleted_by=actor, delete_reason=reason
    )
    capabilities = dict(Capability.objects.live().values_list("key", "pk"))
    importer.add_checks(rule, missing, capabilities)


def _withdraw(actor, rule, request) -> None:
    open_one = Confirmation.objects.filter(rule=rule, withdrawn_at__isnull=True).first()
    if open_one is not None:
        confirmations.withdraw_now(actor, rule, open_one, "The rule was corrected.", request)


def remove_rule(actor, version_pk, code: str, reason: str, *, seen: str, request=None) -> None:
    """Take a rule out of a draft. In the active version that needs a new version (D72)."""
    reason = services.clean_reason(reason, "Say why this rule goes.")
    with transaction.atomic():
        actor = services.locked_admin(actor)
        version = _draft(version_pk)
        rule = _rule(version, code)
        old = importer.rule_snapshot(rule)
        if diff.rule_seen(version, old) != seen:
            raise ValidationError(CHANGED)
        marks = {"deleted_at": timezone.now(), "deleted_by": actor, "delete_reason": reason}
        rule.checks.filter(deleted_at__isnull=True).update(**marks)
        Rule.objects.filter(pk=rule.pk).update(**marks)
        record(
            actor=actor,
            action=Action.RULE_DELETE,
            target=rule,
            before=old,
            reason=reason,
            request=request,
        )
