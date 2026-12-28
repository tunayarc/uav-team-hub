"""Calendar changes: admin only, each audited in the same transaction (CLAUDE.md 3, 5, 10)."""

from contextlib import contextmanager

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.actions import Action
from audit.services import record
from rules import services as rules

from .models import INSPECTION_TAKEN, Deadline

FIELDS = (
    "name",
    "kind",
    "start_date",
    "end_date",
    "time",
    "status",
    "note",
    "order",
    "is_inspection",
)


@contextmanager
def _write():
    """One transaction. Two admins marking the inspection at once: the second gets the same
    message as if the first mark had been there already."""
    try:
        with transaction.atomic():
            yield
    except IntegrityError as error:
        # PostgreSQL names the constraint, SQLite the column.
        if "deadline_one_inspection" in str(error) or "is_inspection" in str(error):
            raise ValidationError(INSPECTION_TAKEN) from None
        raise


def snapshot(deadline: Deadline) -> dict:
    return {
        field: (value.isoformat() if hasattr(value, "isoformat") else value)
        for field in FIELDS
        for value in [getattr(deadline, field)]
    }


def _require_admin(actor) -> None:
    if not (actor is not None and actor.is_authenticated and actor.is_app_admin):
        raise PermissionDenied("Only admins can change the calendar.")


def _locked(pk) -> Deadline:
    try:
        return Deadline.objects.live().select_for_update().get(pk=pk)
    except Deadline.DoesNotExist:
        raise ValidationError("That date no longer exists. Reload the calendar.") from None


def _apply(deadline: Deadline, data: dict) -> None:
    for field in FIELDS:
        if field in data:
            setattr(deadline, field, data[field])
    deadline.name = (deadline.name or "").strip()
    if deadline.end_date == deadline.start_date:
        deadline.end_date = None
    deadline.full_clean(exclude=["deleted_by"])


def create_deadline(actor, data: dict, *, request=None) -> Deadline:
    _require_admin(actor)
    deadline = Deadline()
    _apply(deadline, data)
    with _write():
        deadline.save()
        event = record(
            actor=actor,
            action=Action.DEADLINE_CREATE,
            target=deadline,
            after=snapshot(deadline),
            request=request,
        )
        if deadline.is_inspection:
            rules.recheck("calendar", event)
    return deadline


def update_deadline(actor, pk, data: dict, *, request=None) -> Deadline:
    _require_admin(actor)
    with _write():
        deadline = _locked(pk)
        before = snapshot(deadline)
        _apply(deadline, data)
        after = snapshot(deadline)
        if after == before:
            return deadline
        deadline.save()
        changed = [k for k in FIELDS if before[k] != after[k]]
        event = record(
            actor=actor,
            action=Action.DEADLINE_UPDATE,
            target=deadline,
            before={k: before[k] for k in changed},
            after={k: after[k] for k in changed},
            request=request,
        )
        if before["is_inspection"] or after["is_inspection"]:
            rules.recheck("calendar", event)
    return deadline


def delete_deadline(actor, pk, reason: str, *, request=None) -> Deadline:
    """Soft delete: the row stays, hidden from the calendar (CLAUDE.md rule 4)."""
    _require_admin(actor)
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Say why this date is being deleted.")
    with transaction.atomic():
        deadline = _locked(pk)
        deadline.deleted_at = timezone.now()
        deadline.deleted_by = actor
        deadline.delete_reason = reason
        deadline.save(update_fields=["deleted_at", "deleted_by", "delete_reason", "updated_at"])
        event = record(
            actor=actor,
            action=Action.DEADLINE_DELETE,
            target=deadline,
            before=snapshot(deadline),
            after=None,
            reason=reason,
            request=request,
        )
        if deadline.is_inspection:
            rules.recheck("calendar", event)
    return deadline
