"""A member's word that a rule without an automatic check is met (SPEC §10b, D69).

A confirmation counts only for a live, manual rule of the active version, and only if it
was made after that version was last activated. Writes take `RuleGuard` first, like every
write of the rules, and read the role again behind it.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from audit.actions import Action
from audit.services import record
from core.text import clean_line, clean_lines

from .models import NOTE_LENGTH, Confirmation, Rule, VersionStatus
from .services import MAX_REASON, lock_guard

# Read by the same people as the Activity page: said on every form that writes here.
PRIVACY = "Everyone on the team can read this. Do not write private details."


def _locked_member(actor):
    lock_guard()
    user = get_user_model().objects.filter(pk=getattr(actor, "pk", None)).first()
    if user is None or not user.has_role(Role.MEMBER):
        raise PermissionDenied("Only members and admins can confirm rules.")
    return user


def _manual_rule(rule_pk) -> Rule:
    rule = (
        Rule.objects.live()
        .filter(pk=rule_pk, version__status=VersionStatus.ACTIVE, version__deleted_at__isnull=True)
        .select_related("version")
        .first()
    )
    if rule is None:
        raise ValidationError("This rule is not in the active rulebook. Reload the page.")
    if rule.checks.filter(deleted_at__isnull=True).exists():
        # A note must not turn "not checked" into compliant.
        raise ValidationError("This rule is checked automatically and cannot be confirmed.")
    return rule


def _event_data(confirmation: Confirmation, rule: Rule) -> dict:
    """The note stays in the confirmation's own row: audit events can never be corrected."""
    return {"confirmation": confirmation.pk, "rule": rule.code, "version": str(rule.version)}


def withdraw_now(actor, rule, confirmation, reason: str, request) -> None:
    confirmation.withdrawn_at = max(timezone.now(), confirmation.confirmed_at)
    confirmation.withdrawn_by, confirmation.withdraw_reason = actor, reason
    confirmation.save(update_fields=["withdrawn_at", "withdrawn_by", "withdraw_reason"])
    record(
        actor=actor,
        action=Action.RULE_WITHDRAW,
        target=rule,
        before=_event_data(confirmation, rule),
        reason=reason,
        request=request,
    )


def confirm(actor, rule_pk, note: str, *, request=None) -> Confirmation:
    note = clean_lines(note).strip()
    if not note:
        raise ValidationError({"note": "Say what you checked, or who was told."})
    if len(note) > NOTE_LENGTH:
        raise ValidationError({"note": f"Keep the note to {NOTE_LENGTH} characters."})
    with transaction.atomic():
        actor = _locked_member(actor)
        rule = _manual_rule(rule_pk)
        old = Confirmation.objects.filter(rule=rule, withdrawn_at__isnull=True).first()
        if old is not None:
            if old.confirmed_at >= rule.version.activated_at:
                raise ValidationError(f"{old.confirmed_by.full_name} has already confirmed it.")
            withdraw_now(actor, rule, old, "The rulebook version was activated again.", request)
        confirmation = Confirmation.objects.create(
            rule=rule, note=note, confirmed_by=actor, confirmed_at=timezone.now()
        )
        record(
            actor=actor,
            action=Action.RULE_CONFIRM,
            target=rule,
            after=_event_data(confirmation, rule),
            request=request,
        )
    return confirmation


def withdraw(actor, rule_pk, confirmation_pk, reason: str, *, request=None) -> None:
    reason = clean_line(reason)
    if not reason:
        raise ValidationError({"reason": "Say why it no longer holds."})
    if len(reason) > MAX_REASON:
        raise ValidationError({"reason": f"Keep the reason to {MAX_REASON} characters."})
    with transaction.atomic():
        actor = _locked_member(actor)
        rule = _manual_rule(rule_pk)
        found = Confirmation.objects.filter(
            pk=confirmation_pk, rule=rule, withdrawn_at__isnull=True
        ).first()
        if found is None:
            raise ValidationError("That confirmation is already withdrawn. Reload the page.")
        withdraw_now(actor, rule, found, reason, request)
