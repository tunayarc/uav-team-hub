"""The progress rail (SPEC §5): phases of the V-model, their items and review gates.

Phases and the model's items come from data/model.json (`import_model`); members
add their own items. An item's tick is kept on the row (`checked_at`, `checked_by`);
its history is in the audit trail.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length, Trim
from django.db.models.lookups import GreaterThan

from arch.models import Imported, not_blank


class Phase(Imported):
    name = models.CharField(max_length=120)
    lead = models.CharField(max_length=200, blank=True)
    gate_code = models.CharField(max_length=60, blank=True)
    gate_text = models.CharField(max_length=200, blank=True)

    class Meta(Imported.Meta):
        constraints = [not_blank("key", "progress_phase_key_not_blank")]

    def __str__(self):
        return self.name


class Origin(models.TextChoices):
    MODEL = "model", "From the model"
    TEAM = "team", "Added by the team"


class ItemQuerySet(models.QuerySet):
    def live(self):
        return self.filter(deleted_at__isnull=True, retired_at__isnull=True)


ITEM_TEXT_MAX = 200


class Item(models.Model):
    key = models.CharField(
        max_length=40,
        unique=True,
        null=True,
        blank=True,
        help_text="The id in data/model.json; empty for items added by the team.",
    )
    phase = models.ForeignKey(Phase, on_delete=models.PROTECT, related_name="items")
    text = models.CharField(max_length=300)
    node = models.ForeignKey(
        "arch.Node",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="items",
        help_text="The model element this step is about (the rail's “show” link).",
    )
    origin = models.CharField(max_length=8, choices=Origin.choices)
    order = models.PositiveSmallIntegerField(default=0)

    checked_at = models.DateTimeField(null=True, blank=True)
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Empty for ticks imported from the prototype (D53).",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    delete_reason = models.TextField(blank=True)
    retired_at = models.DateTimeField(
        null=True, blank=True, help_text="Set when the model file no longer has this item."
    )

    objects = ItemQuerySet.as_manager()

    class Meta:
        ordering = ["phase__order", "order", "pk"]
        indexes = [
            models.Index(
                fields=["phase", "order"],
                condition=Q(deleted_at__isnull=True, retired_at__isnull=True),
                name="progress_item_live_order",
            )
        ]
        constraints = [
            not_blank("text", "progress_item_text_not_blank"),
            models.CheckConstraint(
                condition=Q(origin__in=Origin.values), name="progress_item_origin_valid"
            ),
            models.CheckConstraint(
                condition=(Q(origin=Origin.MODEL) & Q(key__isnull=False))
                | (Q(origin=Origin.TEAM) & Q(key__isnull=True)),
                name="progress_item_key_only_for_model",
            ),
            models.CheckConstraint(
                condition=(Q(origin=Origin.TEAM) & Q(created_by__isnull=False))
                | (Q(origin=Origin.MODEL) & Q(created_by__isnull=True)),
                name="progress_item_team_has_creator",
            ),
            models.CheckConstraint(
                condition=Q(checked_by__isnull=True) | Q(checked_at__isnull=False),
                name="progress_item_checker_needs_check",
            ),
            models.CheckConstraint(
                condition=Q(deleted_at__isnull=True)
                | (
                    Q(deleted_by__isnull=False)
                    & Q(origin=Origin.TEAM)
                    & GreaterThan(Length(Trim("delete_reason")), 0)
                ),
                name="progress_item_delete_is_complete",
            ),
            models.CheckConstraint(
                condition=Q(retired_at__isnull=True) | Q(origin=Origin.MODEL),
                name="progress_item_retired_only_model",
            ),
        ]

    def __str__(self):
        return self.text

    @property
    def is_checked(self) -> bool:
        return self.checked_at is not None

    @property
    def is_team(self) -> bool:
        return self.origin == Origin.TEAM
