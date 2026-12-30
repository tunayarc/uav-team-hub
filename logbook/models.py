"""The project log and what is computed from it (SPEC §6, §7, §10e).

A `LogEntry` is what happened on one day. A test entry also carries capability results
(`CapabilityResult`) and typed measurements (`Measurement`, from the registry
`MeasurementType`); every entry may carry free key/value rows (`InfoRow`) for
information only (D47). The children are owned parts of an entry: only the services
change or remove them, and their history is the entry's audit events (D58).

Entries are soft-deleted with a reason, never removed (CLAUDE.md rule 4). An entry's
photos (`LogImage`) are soft-deleted the same way.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length, Lower, Trim
from django.db.models.lookups import GreaterThan

from accounts.models import subteam_choices
from arch.models import Capability, Node, not_blank
from core.models import StoredImage

TITLE_MAX = 200
TEXT_MAX = 20_000
CONFIG_MAX = 200
INFO_KEY_MAX = 60
INFO_VALUE_MAX = 200
INFO_UNIT_MAX = 20
MAX_ROWS = 20  # measurement rows, other values: per entry


class EntryType(models.TextChoices):
    TEST = "test", "Test"
    DECISION = "decision", "Decision"
    ISSUE = "issue", "Issue"
    CHANGE = "change", "Change"
    ANALYSIS = "analysis", "Analysis"


class Lang(models.TextChoices):
    EN = "en", "English"
    TR = "tr", "Turkish"


class Result(models.TextChoices):
    SUCCESS = "success", "Success"
    PARTIAL = "partial", "Partial"
    FAILED = "failed", "Failed"


# How a result is drawn: the status family's class and icon (DESIGN.md §3, "Status").
RESULT_STATUS = {Result.SUCCESS: "pass", Result.PARTIAL: "partial", Result.FAILED: "fail"}
NOT_TRIED = "todo"


class MeasurementType(models.Model):
    """A standard measurement (SPEC §10e): code, English label, unit. The code is what the
    rule checks and the score refer to, so it never changes after creation."""

    code = models.SlugField(max_length=40, unique=True, allow_unicode=False)
    label = models.CharField(max_length=80)
    unit = models.CharField(max_length=20)
    order = models.PositiveSmallIntegerField(default=0)
    retired_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            not_blank("code", "logbook_mtype_code_not_blank"),
            not_blank("label", "logbook_mtype_label_not_blank"),
            not_blank("unit", "logbook_mtype_unit_not_blank"),
            models.UniqueConstraint(Lower("label"), name="logbook_mtype_label_unique"),
        ]

    def __str__(self):
        return f"{self.label} ({self.unit})"

    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values_list("code", flat=True).first()
            if old is not None and old != self.code:
                raise ValueError("The code of a measurement type never changes.")
        super().save(*args, **kwargs)


class EntryQuerySet(models.QuerySet):
    def live(self):
        return self.filter(deleted_at__isnull=True)


class LogEntry(models.Model):
    date = models.DateField(help_text="The day it happened (local), not when it was typed in.")
    type = models.CharField(max_length=16, choices=EntryType.choices)
    title = models.CharField(max_length=TITLE_MAX)
    text = models.TextField(blank=True, help_text="Markdown source; HTML is made on display.")
    configuration = models.CharField(max_length=CONFIG_MAX, blank=True)
    node = models.ForeignKey(
        Node, null=True, blank=True, on_delete=models.PROTECT, related_name="log_entries"
    )
    lang = models.CharField(max_length=2, choices=Lang.choices, default=Lang.EN)
    lang_manual = models.BooleanField(
        default=False, help_text="The author chose the language: do not detect it again."
    )
    subteam = models.CharField(max_length=32, choices=subteam_choices, blank=True)
    is_flight = models.BooleanField(default=False, help_text="A test flown with the aircraft.")
    in_export = models.BooleanField(
        default=False, help_text="Its text, photos and results go into the export (D89)."
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    author_label = models.CharField(
        max_length=200, blank=True, help_text="Who the prototype named, for a seeded entry (D8)."
    )
    seed_key = models.CharField(max_length=20, unique=True, null=True, blank=True)
    search_text = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    delete_reason = models.TextField(blank=True)

    objects = EntryQuerySet.as_manager()

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name_plural = "log entries"
        indexes = [
            models.Index(
                fields=["date", "id"],
                condition=Q(deleted_at__isnull=True),
                name="logbook_entry_live_date",
            ),
            models.Index(fields=["type", "date"], name="logbook_entry_type_date"),
        ]
        constraints = [
            not_blank("title", "logbook_entry_title_not_blank"),
            models.CheckConstraint(
                condition=Q(type__in=EntryType.values), name="logbook_entry_type_valid"
            ),
            models.CheckConstraint(
                condition=Q(lang__in=Lang.values), name="logbook_entry_lang_valid"
            ),
            models.CheckConstraint(
                condition=Q(is_flight=False) | Q(type=EntryType.TEST),
                name="logbook_entry_flight_is_a_test",
            ),
            models.CheckConstraint(
                condition=(Q(author__isnull=False) & Q(author_label=""))
                | (Q(author__isnull=True) & GreaterThan(Length(Trim("author_label")), 0)),
                name="logbook_entry_one_author_source",
            ),
            models.CheckConstraint(
                condition=Q(seed_key__isnull=True) | Q(author__isnull=True),
                name="logbook_entry_seed_has_no_author",
            ),
            models.CheckConstraint(
                condition=Q(deleted_at__isnull=True)
                | (Q(deleted_by__isnull=False) & GreaterThan(Length(Trim("delete_reason")), 0)),
                name="logbook_entry_delete_is_complete",
            ),
        ]

    def __str__(self):
        return f"{self.date} {self.title}"

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class CapabilityResult(models.Model):
    entry = models.ForeignKey(LogEntry, on_delete=models.PROTECT, related_name="results")
    capability = models.ForeignKey(Capability, on_delete=models.PROTECT, related_name="results")
    result = models.CharField(max_length=8, choices=Result.choices)

    class Meta:
        ordering = ["capability__order", "capability_id"]
        indexes = [models.Index(fields=["capability", "entry"], name="logbook_result_cap_entry")]
        constraints = [
            models.UniqueConstraint(
                fields=["entry", "capability"], name="logbook_result_one_per_capability"
            ),
            models.CheckConstraint(
                condition=Q(result__in=Result.values), name="logbook_result_valid"
            ),
        ]

    def __str__(self):
        return f"{self.capability_id}: {self.result}"

    @property
    def status(self) -> str:
        return RESULT_STATUS[self.result]


class Measurement(models.Model):
    """A typed value from the registry. One flight may log several (laps)."""

    entry = models.ForeignKey(LogEntry, on_delete=models.PROTECT, related_name="measurements")
    type = models.ForeignKey(MeasurementType, on_delete=models.PROTECT, related_name="measurements")
    value = models.DecimalField(max_digits=12, decimal_places=3)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["entry", "order"], name="logbook_measurement_order"),
            models.CheckConstraint(
                condition=Q(value__gte=0), name="logbook_measurement_not_negative"
            ),
        ]

    def __str__(self):
        return f"{self.type.label}: {self.value} {self.type.unit}"


class InfoRow(models.Model):
    """A free key, value and unit for information only: nothing computes with it (D47)."""

    entry = models.ForeignKey(LogEntry, on_delete=models.PROTECT, related_name="info_rows")
    key = models.CharField(max_length=INFO_KEY_MAX)
    value = models.CharField(max_length=INFO_VALUE_MAX)
    unit = models.CharField(max_length=INFO_UNIT_MAX, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["entry", "order"], name="logbook_inforow_order"),
            not_blank("key", "logbook_inforow_key_not_blank"),
        ]

    def __str__(self):
        return f"{self.key}: {self.value}"


class TestRules(models.Model):
    """The team's "verified" rule (SPEC §7): this many successes in a row. One row, pk 1."""

    __test__ = False  # not a pytest class

    verified_streak = models.PositiveSmallIntegerField(default=3)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        verbose_name_plural = "test rules"
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="logbook_rules_singleton"),
            models.CheckConstraint(
                condition=Q(verified_streak__gte=1, verified_streak__lte=20),
                name="logbook_rules_streak_range",
            ),
        ]

    def __str__(self):
        return f"Verified after {self.verified_streak} successes in a row"


class LogImage(StoredImage):
    """A photo of a log entry (SPEC §9: up to 6 per entry)."""

    entry = models.ForeignKey(LogEntry, on_delete=models.PROTECT, related_name="images")

    class Meta(StoredImage.Meta):
        constraints = [
            *StoredImage.Meta.constraints,
            models.UniqueConstraint(
                fields=["entry", "order"],
                condition=Q(deleted_at__isnull=True),
                name="logbook_logimage_order_live",
            ),
        ]

    def __str__(self):
        return self.alt or f"Photo {self.pk}"
