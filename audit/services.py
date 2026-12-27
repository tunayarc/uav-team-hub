"""Writing audit events. Every service that changes data calls `record()` inside
the same `transaction.atomic()` block as the change (SPEC 3)."""

import ipaddress

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from .actions import REASON_REQUIRED, Action
from .models import AuditEvent


class AuditUsageError(RuntimeError):
    """A programming error in how `record()` is called."""


def target_ref(target: models.Model | tuple[str, str]) -> tuple[str, str]:
    """The (target_type, target_id) pair stored for a model instance. A change to something
    that has no row (the stored files) gives the pair itself."""
    if isinstance(target, tuple):
        return target
    if target.pk is None:
        raise AuditUsageError("Save the target before auditing it.")
    return target._meta.label_lower, str(target.pk)


def client_ip(request) -> str | None:
    """The connecting address (REMOTE_ADDR). Proxy headers are not trusted (D9)."""
    if request is None:
        return None
    value = request.META.get("REMOTE_ADDR", "")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def record(
    *,
    actor,
    action: str,
    target: models.Model | tuple[str, str],
    before: dict | None = None,
    after: dict | None = None,
    reason: str = "",
    request=None,
) -> AuditEvent:
    """Append one audit event.

    `actor` is the user who made the change, or None for the system. `before`
    and `after` are snapshots of the changed fields only (never secrets):
    None means "did not exist". Raises ValidationError if the action needs a
    reason and none is given.
    """
    if not transaction.get_connection().in_atomic_block:
        raise AuditUsageError(
            "audit.record() must run inside transaction.atomic(), "
            "in the same transaction as the change it records."
        )
    action = Action(action)  # ValueError for an unknown code
    reason = (reason or "").strip()
    if action in REASON_REQUIRED and not reason:
        raise ValidationError({"reason": "A reason is required for this change."})
    if actor is not None and not getattr(actor, "is_authenticated", False):
        actor = None
    target_type, target_id = target_ref(target)
    return AuditEvent.objects.create(
        at=timezone.now(),
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        before=before,
        after=after,
        reason=reason,
        ip=client_ip(request),
    )
