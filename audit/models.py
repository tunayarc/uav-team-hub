"""The audit trail: one row per change, never edited or deleted (CLAUDE.md rule 3).

Append-only is enforced in Python: rows can be inserted but not saved again,
deleted, or changed through queryset bulk operations, and the admin is
read-only. On the server the database user also gets no UPDATE/DELETE
privilege on this table (DECISIONS D17, Milestone 7).
"""

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.db.models import Q

from .actions import Action


class AppendOnlyError(RuntimeError):
    """Raised on any attempt to change or remove an audit event."""

    def __init__(self, what: str = "Audit events"):
        super().__init__(f"{what} are append-only: they cannot be changed or deleted.")


class AuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AppendOnlyError()

    def delete(self):
        raise AppendOnlyError()

    def bulk_update(self, objs, fields, batch_size=None):
        raise AppendOnlyError()

    def _raw_delete(self, using):
        raise AppendOnlyError()

    def update_or_create(self, *args, **kwargs):
        raise AppendOnlyError()


class AuditEvent(models.Model):
    at = models.DateTimeField(db_index=True)  # set by the service, UTC
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="audit_events",
        help_text="Who made the change. Empty means the system (a management command).",
    )
    action = models.CharField(max_length=64, choices=Action.choices, db_index=True)
    target_type = models.CharField(
        max_length=64, help_text='What was changed, as "app_label.model".'
    )
    target_id = models.CharField(max_length=64)
    before = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    after = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    reason = models.TextField(blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ["-at", "-id"]
        indexes = [
            models.Index(fields=["target_type", "target_id", "at"], name="audit_target_at_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(action=""), name="audit_event_action_not_empty"),
            models.CheckConstraint(
                condition=~Q(target_type="") & ~Q(target_id=""),
                name="audit_event_target_not_empty",
            ),
        ]

    def __str__(self):
        return f"{self.at:%Y-%m-%d %H:%M} {self.action} {self.target_type}:{self.target_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AppendOnlyError()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError()

    def changes(self) -> list[tuple[str, object, object]]:
        """Fields whose value differs between `before` and `after`, in a stable order."""
        before = self.before or {}
        after = self.after or {}
        keys = list(dict.fromkeys([*before, *after]))
        return [(k, before.get(k), after.get(k)) for k in keys if before.get(k) != after.get(k)]
