"""Running the rule checks, raising and clearing alerts, activating a rulebook version
(SPEC §10b, D43, D70, D72; docs/plans/milestone-3b.md, "When checks run").

Checks run when data is written, never when a page is read. Every service that changes data
a rule reads calls `recheck(source, cause)` as the last step of its own transaction.

Lock order: `RuleGuard` is one row that exists only to be locked. Inventory, log, calendar
and the imports take it last, after their own rows; whatever writes rules takes it first.
Only behind it is the data read, so of two edits that break a rule only together, the second
one sees both.
"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import InterfaceError, OperationalError, transaction
from django.utils import timezone

from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from core.text import clean_line

from . import checks
from .checks import Found, Inspection, Reason
from .models import (
    Alert,
    CheckState,
    CheckType,
    ClearReason,
    Compliance,
    Rule,
    RulebookVersion,
    RuleCheck,
    RuleGuard,
    VersionStatus,
)

logger = logging.getLogger(__name__)

MAX_REASON = 500

# Which checks a change of each kind of data can affect.
SOURCES = {
    "inventory": {CheckType.MASS_MAX, CheckType.UNIT_COUNT, CheckType.UNCHANGED},
    "log": {CheckType.MASS_MAX, CheckType.MEASUREMENT_MAX, CheckType.CAPABILITY},
    "calendar": {CheckType.UNCHANGED},
    "model": {CheckType.CAPABILITY},
    "rules": set(CheckType),
}


@dataclass
class Result:
    raised: list[Alert] = field(default_factory=list)
    cleared: list[Alert] = field(default_factory=list)
    failed: list[RuleCheck] = field(default_factory=list)  # they could not run
    checked: int = 0


# --- the lock ----------------------------------------------------------------------------


def lock_guard() -> None:
    """Wait for whoever is checking or changing rules. SQLite has no row locks, but there
    only one transaction can write at a time."""
    if RuleGuard.objects.select_for_update().filter(pk=1).first() is None:
        RuleGuard.objects.get_or_create(pk=1)
        RuleGuard.objects.select_for_update().get(pk=1)


def locked_admin(actor):
    """The guard first (the lock order of every rules write), then the role, read again."""
    lock_guard()
    user = get_user_model().objects.filter(pk=getattr(actor, "pk", None)).first()
    if user is None or not user.is_app_admin:
        raise PermissionDenied("Only admins can change the rulebook.")
    return user


def clean_reason(reason: str, missing: str) -> str:
    reason = clean_line(reason)
    if not reason:
        raise ValidationError({"reason": missing})
    if len(reason) > MAX_REASON:
        raise ValidationError({"reason": f"Keep the reason to {MAX_REASON} characters."})
    return reason


# --- when the checks run ---------------------------------------------------------------------

_batch: ContextVar[dict | None] = ContextVar("rules_batch", default=None)


def recheck(source: str, cause: AuditEvent | None = None) -> Result:
    """Run the active version's checks that read `source`; raise and clear alerts.

    `cause` is the audit event of the change. Call it last inside the transaction of the
    change, after its own locks and any slow work: the guard is held until the end."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("recheck() must run inside the transaction of the change.")
    types = SOURCES[source]
    pending = _batch.get()
    if pending is not None:
        pending[source] = cause
        return Result()
    return _run(types, cause)


@contextmanager
def batched():
    """Check once at the end instead of after every change, for an import that runs many
    services in one transaction. Not at all if the import fails. Use it inside the
    transaction: `with transaction.atomic(), batched(): ...`"""
    if _batch.get() is not None:  # the outer batch checks
        yield
        return
    pending: dict[str, AuditEvent | None] = {}
    token = _batch.set(pending)
    try:
        yield
    finally:
        _batch.reset(token)
    if pending:
        _run(set().union(*(SOURCES[source] for source in pending)), list(pending.values())[-1])


def recheck_all() -> Result:
    """Every check again, for `check_rules`: after a restore, and as a nightly safety net."""
    with transaction.atomic():
        return recheck("rules")


# --- one run ------------------------------------------------------------------------------------


def _run(types: set, cause: AuditEvent | None) -> Result:
    lock_guard()
    rows = list(
        RuleCheck.objects.live()
        .filter(type__in=types, rule__deleted_at__isnull=True, rule__version__status="active")
        .select_related("rule__version", "measurement_type", "capability", "state")
        .order_by("rule__order", "rule_id", "pk")
    )
    alerts = {
        alert.check_row_id: alert
        for alert in Alert.objects.filter(check_row__in=rows, cleared_at__isnull=True)
    }
    result, now = Result(checked=len(rows)), timezone.now()
    for check in rows:
        alert = alerts.get(check.pk)
        try:
            found = _look(check, alert, now)
        except (OperationalError, InterfaceError):
            raise  # a deadlock or a lost connection: the save fails too, as anywhere else
        except Exception:
            logger.exception("Rule check %s (%s) could not run", check.pk, check.rule.code)
            _store_error(check, cause)
            result.failed.append(check)
            continue
        _store(check, found)
        status = found.status_on(now)
        if status == Compliance.AT_RISK and alert is None:
            result.raised.append(_raise(check, found, cause))
        elif status == Compliance.COMPLIANT and alert is not None:
            why = ClearReason.RULE_CHANGED if _corrects(cause, check) else ClearReason.COMPLIANT
            result.cleared.append(_clear(alert, check, why, cause, found.value))
        # "Not checked" leaves an open alert open: "Not confirmed fixed" (D72).
    return result


def _corrects(cause: AuditEvent | None, check: RuleCheck) -> bool:
    """The rule itself was corrected: the aircraft did not change, the text did."""
    return (
        cause is not None
        and cause.action == Action.RULE_UPDATE
        and cause.target_id == str(check.rule_id)
        and "checks" in (cause.after or {})
    )


def _look(check: RuleCheck, alert: Alert | None, now: datetime) -> Found:
    """In a savepoint: on PostgreSQL a database error would break the whole save."""
    with transaction.atomic():
        found = checks.run(check, timezone.localdate(now))
        return found if alert is None else _really_met(check, alert, found, now)


def _state(check: RuleCheck) -> CheckState | None:
    return getattr(check, "state", None)


def _store(check: RuleCheck, found: Found) -> None:
    """Write what changed only. `checked_at` is when the check first found what it says."""
    values = {
        "status": str(found.status),
        "reason": str(found.reason),
        "value": found.value,
        "applies_from": found.applies_from,
        "evidence": found.evidence,
        "error_at": None,
    }
    state = _state(check)
    if state is None:
        CheckState.objects.create(check_row=check, checked_at=timezone.now(), **values)
    elif any(getattr(state, name) != value for name, value in values.items()):
        for name, value in values.items():
            setattr(state, name, value)
        state.checked_at = timezone.now()
        state.save()


def _store_error(check: RuleCheck, cause) -> None:
    """The last known result stays, and an open alert stays open. One event for each time
    the check starts to fail, not for every save while it does."""
    state = _state(check)
    if state is None:
        now = timezone.now()
        CheckState.objects.create(
            check_row=check, reason=Reason.ERROR, checked_at=now, error_at=now
        )
    elif state.error_at is None:
        state.error_at = timezone.now()
        state.save(update_fields=["error_at"])
    else:
        return
    record(
        actor=None,
        action=Action.CHECK_ERROR,
        target=check,
        after={**_about(check), **_caused_by(cause)},
    )


# --- alerts ---------------------------------------------------------------------------------------


def _text(value: Decimal | None) -> str | None:
    return None if value is None else f"{value.normalize():f}"


def _about(check: RuleCheck) -> dict:
    """Which rule and check, in words that stay right when the rule is corrected later."""
    return {
        "rule": check.rule.code,
        "version": str(check.rule.version),
        "check": checks.subject(check),
        "limit": _text(checks.limit_of(check)),
        "unit": check.unit,
    }


def _caused_by(cause: AuditEvent | None) -> dict:
    """The system raises an alert; the event says whose change it followed."""
    if cause is None:
        return {"cause": None, "cause_actor": None}
    return {"cause": cause.pk, "cause_actor": cause.actor_id}


def _raise(check: RuleCheck, found: Found, cause) -> Alert:
    alert = Alert.objects.create(
        check_row=check,
        raised_at=timezone.now(),
        raised_value=found.value,
        raised_limit=checks.limit_of(check),
    )
    after = {**_about(check), "value": _text(found.value), "reason": str(found.reason)}
    if found.inspection is not None:
        after["inspection"] = found.inspection.day.isoformat()
        at = found.inspection.at
        after["inspection_time"] = at.isoformat() if at else None
    record(
        actor=None,
        action=Action.ALERT_RAISE,
        target=alert,
        after={**after, **_caused_by(cause)},
    )
    return alert


def _clear(alert: Alert, check: RuleCheck, reason: str, cause, value=None) -> Alert:
    """The system closes the alert."""
    _close(alert, reason, value)
    record(
        actor=None,
        action=Action.ALERT_CLEAR,
        target=alert,
        after={**_closing(check, reason, value), **_caused_by(cause)},
    )
    return alert


def _closing(check: RuleCheck, reason: str, value) -> dict:
    return {**_about(check), "value": _text(value), "clear_reason": str(reason)}


def _close(alert: Alert, reason: str, value) -> None:
    alert.cleared_at = max(timezone.now(), alert.raised_at)
    alert.cleared_value, alert.clear_reason = value, reason
    alert.save(update_fields=["cleared_at", "cleared_value", "clear_reason"])


def close_as_corrected(actor, pk, reason: str, *, request=None) -> Alert:
    """An admin says that the aircraft itself never broke the rule: the record was wrong and
    has been put right (D73). Only while the data meets the rule and nothing but its history
    keeps the alert open; never while the check is at risk or lacks data. It is looked at
    anew here, behind the guard: what the page showed may be old."""
    reason = clean_reason(reason, "Say what was recorded wrongly.")
    with transaction.atomic():
        actor = locked_admin(actor)
        alert = (
            Alert.objects.filter(pk=pk, cleared_at__isnull=True)
            .select_related(
                "check_row__rule__version", "check_row__measurement_type", "check_row__capability"
            )
            .first()
        )
        if alert is None:
            raise ValidationError("That alert is already closed. Reload the page.")
        check, now = alert.check_row, timezone.now()
        try:
            found = _look(check, alert, now)
        except (OperationalError, InterfaceError):
            raise
        except Exception:
            logger.exception("Rule check %s (%s) could not run", check.pk, check.rule.code)
            raise ValidationError("The check could not run, so the alert stays open.") from None
        status = found.status_on(now)
        if status != Compliance.NOT_CHECKED or found.reason not in checks.HISTORY:
            why = Reason(checks.reason_on(found.reason, found.applies_from, now)).label
            raise ValidationError(f"The data does not show that the rule is met now: {why}.")
        _close(alert, ClearReason.CORRECTED, found.value)
        event = record(
            actor=actor,
            action=Action.ALERT_CLEAR,
            target=alert,
            after={
                **_closing(check, ClearReason.CORRECTED, found.value),
                "open_because": str(found.reason),
            },
            reason=reason,
            request=request,
        )
        recheck("rules", event)
    return alert


def _really_met(check: RuleCheck, alert: Alert, found: Found, now: datetime) -> Found:
    """An alert does not close because the record was changed instead of the aircraft (D72):
    a part filed under another category, or the inspection moved to a later moment."""
    if found.status_on(now) != Compliance.COMPLIANT:
        return found
    if check.type not in (CheckType.UNIT_COUNT, CheckType.MASS_MAX, CheckType.UNCHANGED):
        return found
    raised = AuditEvent.objects.filter(
        action=Action.ALERT_RAISE, target_type=Alert._meta.label_lower, target_id=str(alert.pk)
    ).first()
    if check.type != CheckType.UNCHANGED:
        refiled = checks.refiled_since(check, raised.pk) if raised else None
        return replace(refiled, value=found.value) if refiled else found
    if raised is None:
        return found
    # The parts must also match those of the inspection the alert was raised for.
    at = raised.after.get("inspection_time")
    mark = Inspection(
        date.fromisoformat(raised.after["inspection"]), time.fromisoformat(at) if at else None
    )
    if mark.start >= found.inspection.start:
        return found
    if checks.unchanged_since(check.category, mark).status == Compliance.COMPLIANT:
        return found
    return replace(found, status=Compliance.NOT_CHECKED, reason=Reason.DATE_MOVED)


# --- the active version ------------------------------------------------------------


def active_version() -> RulebookVersion | None:
    return RulebookVersion.objects.live().filter(status=VersionStatus.ACTIVE).first()


@dataclass(frozen=True)
class MassLimit:
    grams: Decimal | None  # None: no version is active, or it has no such check
    rulebook: str


def mass_limit() -> MassLimit:
    """The take-off mass limit of the active version, for the pages that show the mass."""
    version = active_version()
    if version is None:
        return MassLimit(None, "")
    limits = RuleCheck.objects.live().filter(
        type=CheckType.MASS_MAX, unit="g", rule__version=version, rule__deleted_at__isnull=True
    )
    return MassLimit(limits.values_list("limit", flat=True).order_by("limit").first(), str(version))


def version_reading(kind) -> RulebookVersion | None:
    """The active version, if one of its checks reads this measurement type. Such a type is
    not retired and keeps its unit: an old good value would stand for good (D72). Call it
    after locking the type; it takes the guard, so that no activation slips in between."""
    lock_guard()
    reads = RuleCheck.objects.live().filter(
        measurement_type=kind, rule__deleted_at__isnull=True, rule__version__status="active"
    )
    check = reads.select_related("rule__version").first()
    return check.rule.version if check else None


def activate_version(actor, pk, reason: str, *, request=None) -> Result:
    """Make a version the one the site is checked against. The version it replaces is
    archived and its alerts close; what is still broken is raised again at once."""
    reason = clean_reason(reason, "Say why this version is being activated.")
    with transaction.atomic():
        actor = locked_admin(actor)
        version = RulebookVersion.objects.live().filter(pk=pk).first()
        if version is None:
            raise ValidationError("That version no longer exists. Reload the page.")
        if version.status == VersionStatus.ACTIVE:
            raise ValidationError(f"{version} is already the active version.")
        if not Rule.objects.live().filter(version=version).exists():
            raise ValidationError(f"{version} has no rules.")
        refuse_unreadable_types(version)
        old = active_version()
        if old is not None:
            _archive(actor, old, request)
        before = version.status
        version.status = VersionStatus.ACTIVE
        version.activated_at, version.activated_by = timezone.now(), actor
        version.save(update_fields=["status", "activated_at", "activated_by"])
        event = record(
            actor=actor,
            action=Action.RULEBOOK_ACTIVATE,
            target=version,
            before={"status": before},
            after={"status": VersionStatus.ACTIVE.value},
            reason=reason,
            request=request,
        )
        return recheck("rules", event)


def refuse_unreadable_types(version: RulebookVersion) -> None:
    """A retired type takes no new values, so an old good one would stand for good; and once
    the version is active, neither the type nor its unit can be put right (D72)."""
    rows = RuleCheck.objects.live().filter(
        rule__version=version, rule__deleted_at__isnull=True, measurement_type__isnull=False
    )
    for check in rows.select_related("rule", "measurement_type").order_by("rule__order", "pk"):
        kind = check.measurement_type
        if kind.retired_at is not None:
            raise ValidationError(
                f"{check.rule.code} reads {kind.label}, which is retired. Restore it first."
            )
        if kind.unit != check.unit:
            raise ValidationError(
                f"{check.rule.code} has its limit in {check.unit}, but {kind.label} is "
                f"measured in {kind.unit}."
            )


def _archive(actor, version: RulebookVersion, request) -> None:
    version.status = VersionStatus.ARCHIVED
    version.save(update_fields=["status"])
    event = record(
        actor=actor,
        action=Action.RULEBOOK_ARCHIVE,
        target=version,
        before={"status": VersionStatus.ACTIVE.value},
        after={"status": VersionStatus.ARCHIVED.value},
        request=request,
    )
    alerts = Alert.objects.filter(check_row__rule__version=version, cleared_at__isnull=True)
    links = ("check_row__rule__version", "check_row__measurement_type", "check_row__capability")
    for alert in alerts.select_related(*links):
        _clear(alert, alert.check_row, ClearReason.VERSION, event)
