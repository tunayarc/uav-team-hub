"""The rulebook as data (SPEC §10b; docs/plans/milestone-3b.md; D69-D72).

A `RulebookVersion` holds `Rule`s. A rule is checked over site data by its `RuleCheck`s, or,
if it has none, confirmed by a member (`Confirmation`). What a check last found is a
`CheckState`: derived data that can be rebuilt at any time, so it is not audited. An
`Alert` is the history of one violation, from raised to cleared.

Pages are the ones printed at the foot of the rulebook's pages.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Length, Lower, Round, Trim
from django.db.models.lookups import Exact, GreaterThan

from arch.models import Capability, Requirement, not_blank
from core.models import SHA256, SoftDeletable
from inventory.models import Category
from logbook.models import MeasurementType

QUOTE_LENGTH = 600
SUMMARY_LENGTH = 400
QUESTION_LENGTH = 600
NOTE_LENGTH = 1000
CODE_LENGTH = 40

# Read the same way by SQLite and PostgreSQL (see core.models).
CODE = r"^[a-z0-9]+(-[a-z0-9]+)*\Z"
PAGES = r"^[0-9]{1,3}(, [0-9]{1,3})*\Z"


class VersionStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ACTIVE = "active", "Active"
    ARCHIVED = "archived", "Archived"


class Outcome(models.TextChoices):
    """What breaking a rule costs, worst first. The Turkish terms are the team's (D42)."""

    ELIMINATED = "eliminated", "Eliminated"
    CANNOT_FLY = "cannot_fly", "Cannot fly"
    LOSES_ATTEMPT = "loses_attempt", "Loses the flight attempt"
    FLIGHT_FAILED = "flight_failed", "Flight failed"
    TASK_CHAIN = "task_chain", "Task chain"
    MANDATORY = "mandatory", "Mandatory"
    SCORE_LOSS = "score_loss", "Score loss"
    PENALTY = "penalty", "Penalty"


class Section(models.TextChoices):
    TEAM = "team", "Team and application"
    REPORT = "report", "Report (PSR)"
    VIDEO = "video", "Video"
    AIRCRAFT = "aircraft", "Aircraft"
    PAYLOADS = "payloads", "Payloads"
    BOX = "box", "Storage box"
    SITE = "site", "Registration, inspection and the site"
    SETUP = "setup", "Setup and time"
    FLYING = "flying", "Flying the tasks"
    CONDUCT = "conduct", "Conduct"
    TEST_FLIGHTS = "test_flights", "Test flights before the competition"


class CheckType(models.TextChoices):
    MASS_MAX = "mass_max", "Take-off mass at most"
    UNIT_COUNT = "unit_count", "Units on the aircraft"
    MEASUREMENT_MAX = "measurement_max", "Latest measurement at most"
    CAPABILITY = "capability", "Latest test result"
    UNCHANGED = "unchanged_since_inspection", "Unchanged since inspection"


class Compliance(models.TextChoices):
    COMPLIANT = "compliant", "Compliant"
    AT_RISK = "at_risk", "At risk"
    NOT_CHECKED = "not_checked", "Not checked"


def status_on(status: str, applies_from, now) -> str:
    """An inspection check says nothing until the inspection was passed (D74)."""
    if applies_from is not None and now < applies_from:
        return Compliance.NOT_CHECKED.value
    return status


class ClearReason(models.TextChoices):
    COMPLIANT = "compliant", "The rule is met"
    RULE_CHANGED = "rule_changed", "The rule was corrected"
    VERSION = "version", "Another rulebook version was activated"
    CORRECTED = "corrected", "Record corrected"


class RulebookVersion(SoftDeletable):
    """One published rulebook: a year and a revision, as one season can bring several."""

    year = models.PositiveSmallIntegerField()
    revision = models.CharField(max_length=20, help_text="As published, e.g. V7.")
    status = models.CharField(
        max_length=8, choices=VersionStatus.choices, default=VersionStatus.DRAFT
    )
    source_name = models.CharField(max_length=200, help_text="The rulebook's file name.")
    source_sha256 = models.CharField(max_length=64)
    published_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-year", "-pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("revision", "rules_version_revision_not_blank"),
            not_blank("source_name", "rules_version_source_not_blank"),
            models.CheckConstraint(
                condition=Q(year__gte=2020, year__lte=2100), name="rules_version_year_range"
            ),
            models.CheckConstraint(
                condition=Q(status__in=VersionStatus.values), name="rules_version_status_valid"
            ),
            models.CheckConstraint(
                condition=Q(source_sha256__regex=SHA256), name="rules_version_sha256"
            ),
            models.CheckConstraint(
                condition=Q(status="draft", activated_at__isnull=True, activated_by__isnull=True)
                | (~Q(status="draft") & Q(activated_at__isnull=False, activated_by__isnull=False)),
                name="rules_version_activation_complete",
            ),
            models.CheckConstraint(
                condition=Q(deleted_at__isnull=True) | Q(status="draft"),
                name="rules_version_only_drafts_deleted",
            ),
            models.UniqueConstraint(
                F("year"),
                Lower("revision"),
                condition=Q(deleted_at__isnull=True),
                name="rules_version_year_revision",
            ),
            models.UniqueConstraint(
                fields=["status"], condition=Q(status="active"), name="rules_version_one_active"
            ),
        ]

    def __str__(self):
        return f"{self.year} {self.revision}"


class ScoreStructure(models.TextChoices):
    """Which formula, written in code (`score.formulas`). Its numbers are a `ScoreFormula`."""

    FIXED_WING_2026 = "fixed_wing_2026", "Fixed wing 2026"


# What the weights of a structure add up to, as the rulebook's own table says (V7, p. 61).
SCORE_TOTALS = {
    ScoreStructure.FIXED_WING_2026.value: {"video": 10, "task1": 30, "task2": 70},
}
TASK_WEIGHTS = {
    "task1": ("task1_box", "task1_setup", "task1_mass", "task1_time"),
    "task2": (
        "task2_box",
        "task2_setup",
        "task2_mass",
        "task2_payload",
        "task2_drop_4x4",
        "task2_drop_2x2",
        "task2_time",
    ),
}


def _weight(label: str) -> models.DecimalField:
    return models.DecimalField(label, max_digits=5, decimal_places=2)


def _adds_up(structure: str, task: str) -> models.CheckConstraint:
    # Rounded, because SQLite adds decimals as floating point.
    first, *rest = TASK_WEIGHTS[task]
    total = F(first)
    for name in rest:
        total = total + F(name)
    return models.CheckConstraint(
        condition=~Q(structure=structure)
        | Exact(Round(total, precision=2), SCORE_TOTALS[structure][task]),
        name=f"rules_formula_{task}_adds_up",
    )


class ScoreFormula(models.Model):
    """The numbers of a version's score formula (SPEC §10b, §10e; D82). The structure is code.

    Import, copy, comparison and audit read the list of columns (`SCORE_FIELDS`), so a new
    column cannot be forgotten in one of them. Only a draft's formula ever changes."""

    version = models.OneToOneField(
        RulebookVersion, on_delete=models.PROTECT, related_name="score_formula"
    )
    structure = models.CharField("Formula", max_length=20, choices=ScoreStructure.choices)
    page = models.PositiveSmallIntegerField("Page", help_text="The printed page of the formulas.")
    video_max = _weight("Video, maximum")
    task1_box = _weight("Task 1: box volume")
    task1_setup = _weight("Task 1: setup time")
    task1_mass = _weight("Task 1: empty mass")
    task1_time = _weight("Task 1: flight time")
    task2_box = _weight("Task 2: box volume")
    task2_setup = _weight("Task 2: setup time")
    task2_mass = _weight("Task 2: empty mass")
    task2_payload = _weight("Task 2: payload")
    task2_drop_4x4 = _weight("Task 2: 4×4 drop")
    task2_drop_2x2 = _weight("Task 2: 2×2 drop")
    task2_time = _weight("Task 2: flight time")
    manual_factor = _weight("Factor with a manual take-off or landing")
    pole_penalty = _weight("Penalty for a pole passed on the inside")
    conduct_penalty_max = _weight("Penalty for conduct, maximum")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(structure__in=ScoreStructure.values),
                name="rules_formula_structure_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    **{f"{name}__gte": 0 for names in TASK_WEIGHTS.values() for name in names},
                    video_max__gte=0,
                    pole_penalty__gte=0,
                    conduct_penalty_max__gte=0,
                ),
                name="rules_formula_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(manual_factor__gt=0, manual_factor__lte=1),
                name="rules_formula_factor_range",
            ),
            models.CheckConstraint(
                condition=~Q(structure="fixed_wing_2026") | Q(video_max=10),
                name="rules_formula_video_adds_up",
            ),
            _adds_up("fixed_wing_2026", "task1"),
            _adds_up("fixed_wing_2026", "task2"),
        ]

    def __str__(self):
        return f"{self.version_id}: {self.structure}"


SCORE_FIELDS = {
    field.name: str(field.verbose_name)
    for field in ScoreFormula._meta.concrete_fields
    if field.name not in ("id", "version")
}
SCORE_NUMBERS = tuple(name for name in SCORE_FIELDS if name not in ("structure", "page"))


class Rule(SoftDeletable):
    """One rule. `code` names the same rule in every version, so it never changes."""

    version = models.ForeignKey(RulebookVersion, on_delete=models.PROTECT, related_name="rules")
    code = models.CharField(max_length=CODE_LENGTH)
    section = models.CharField(max_length=16, choices=Section.choices)
    order = models.PositiveSmallIntegerField(default=0)
    page = models.PositiveSmallIntegerField(help_text="The printed page of the quote.")
    other_pages = models.CharField(max_length=60, blank=True, help_text='Such as "26, 61".')
    quote_tr = models.CharField(max_length=QUOTE_LENGTH)
    summary_en = models.CharField(max_length=SUMMARY_LENGTH)
    outcome = models.CharField(max_length=16, choices=Outcome.choices)
    outcome_inferred = models.BooleanField(
        default=False,
        help_text="The rule's own page states no such consequence; it follows from another page.",
    )
    discretionary = models.BooleanField(
        default=False, help_text='The officials decide ("elenebilir").'
    )
    open_question = models.CharField(max_length=QUESTION_LENGTH, blank=True)
    requirements = models.ManyToManyField(Requirement, related_name="rules", blank=True)
    capabilities = models.ManyToManyField(Capability, related_name="rules", blank=True)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("quote_tr", "rules_rule_quote_not_blank"),
            not_blank("summary_en", "rules_rule_summary_not_blank"),
            models.CheckConstraint(condition=Q(code__regex=CODE), name="rules_rule_code_format"),
            models.CheckConstraint(
                condition=Q(other_pages="") | Q(other_pages__regex=PAGES),
                name="rules_rule_other_pages_format",
            ),
            models.CheckConstraint(
                condition=Q(section__in=Section.values), name="rules_rule_section_valid"
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=Outcome.values), name="rules_rule_outcome_valid"
            ),
            models.CheckConstraint(
                condition=Q(discretionary=False) | Q(outcome="eliminated"),
                name="rules_rule_discretionary_elimination",
            ),
            # Deleted rules too: a code means one rule for good. The import restores it.
            models.UniqueConstraint(fields=["version", "code"], name="rules_rule_code_unique"),
        ]

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values_list("code", flat=True).first()
            if old is not None and old != self.code:
                raise ValueError("The code of a rule never changes.")
        super().save(*args, **kwargs)


# Which parameters each check type has; all others are empty. NULL would pass a plain
# comparison in SQL, so "filled" is always written out.
_FILLED = {
    "limit": Q(limit__isnull=False, limit__gt=0),
    "unit": ~Q(unit=""),
    "category": ~Q(category=""),
    "units": Q(units__isnull=False, units__gte=1),
    "measurement_type": Q(measurement_type__isnull=False),
    "capability": Q(capability__isnull=False),
}
_EMPTY = {
    "limit": Q(limit__isnull=True),
    "unit": Q(unit=""),
    "category": Q(category=""),
    "units": Q(units__isnull=True),
    "measurement_type": Q(measurement_type__isnull=True),
    "capability": Q(capability__isnull=True),
}
CHECK_FIELDS = {
    "mass_max": ("limit", "unit", "category", "units", "measurement_type"),
    "unit_count": ("category", "units"),
    "measurement_max": ("limit", "unit", "measurement_type"),
    "capability": ("capability",),
    "unchanged_since_inspection": ("category",),
}


def _parameters(kind: str) -> models.CheckConstraint:
    condition = Q()
    for field in _FILLED:
        condition &= (_FILLED if field in CHECK_FIELDS[kind] else _EMPTY)[field]
    return models.CheckConstraint(
        condition=~Q(type=kind) | condition, name=f"rules_check_{kind}_fields"
    )


def _once(kind: str, *fields: str) -> models.UniqueConstraint:
    return models.UniqueConstraint(
        fields=["rule", *fields],
        condition=Q(type=kind, deleted_at__isnull=True),
        name=f"rules_check_{kind}_once",
    )


class RuleCheck(SoftDeletable):
    """An automatic check of a rule: one of the types in code, with typed parameters."""

    rule = models.ForeignKey(Rule, on_delete=models.PROTECT, related_name="checks")
    type = models.CharField(max_length=32, choices=CheckType.choices)
    limit = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    unit = models.CharField(max_length=20, blank=True)
    category = models.CharField(max_length=12, choices=Category.choices, blank=True)
    units = models.PositiveSmallIntegerField(null=True, blank=True)
    measurement_type = models.ForeignKey(
        MeasurementType,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="rule_checks",
    )
    capability = models.ForeignKey(
        Capability, null=True, blank=True, on_delete=models.PROTECT, related_name="rule_checks"
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            models.CheckConstraint(
                condition=Q(type__in=CheckType.values), name="rules_check_type_valid"
            ),
            models.CheckConstraint(
                condition=Q(category="") | Q(category__in=Category.values),
                name="rules_check_category_valid",
            ),
            *[_parameters(kind) for kind in CHECK_FIELDS],
            _once("mass_max"),
            _once("unit_count", "category"),
            _once("measurement_max", "measurement_type"),
            _once("capability", "capability"),
            _once("unchanged_since_inspection", "category"),
        ]

    def __str__(self):
        return f"{self.rule_id}: {self.type}"


class Confirmation(models.Model):
    """A member's word that a rule without an automatic check is met."""

    rule = models.ForeignKey(Rule, on_delete=models.PROTECT, related_name="confirmations")
    note = models.CharField(max_length=NOTE_LENGTH)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    confirmed_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    withdraw_reason = models.CharField(max_length=NOTE_LENGTH, blank=True)

    class Meta:
        ordering = ["-confirmed_at", "-pk"]
        constraints = [
            not_blank("note", "rules_confirmation_note_not_blank"),
            models.CheckConstraint(
                condition=Q(
                    withdrawn_at__isnull=True, withdrawn_by__isnull=True, withdraw_reason=""
                )
                | (
                    Q(withdrawn_at__isnull=False, withdrawn_by__isnull=False)
                    & Q(withdrawn_at__gte=F("confirmed_at"))
                    & GreaterThan(Length(Trim("withdraw_reason")), 0)
                ),
                name="rules_confirmation_withdrawal_complete",
            ),
            models.UniqueConstraint(
                fields=["rule"],
                condition=Q(withdrawn_at__isnull=True),
                name="rules_confirmation_one_open",
            ),
        ]

    def __str__(self):
        return f"{self.rule_id}: {self.confirmed_at:%Y-%m-%d}"


class CheckState(models.Model):
    """What a check last found: derived, so that no page view computes a check.

    `evidence` holds [type, id] pairs only; pages build the links from them."""

    check_row = models.OneToOneField(
        RuleCheck, on_delete=models.PROTECT, related_name="state", db_column="check_id"
    )
    status = models.CharField(
        max_length=12, choices=Compliance.choices, default=Compliance.NOT_CHECKED
    )
    reason = models.CharField(max_length=40, blank=True, help_text="A reason code.")
    value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    applies_from = models.DateTimeField(
        null=True, blank=True, help_text="Not checked before this moment."
    )
    evidence = models.JSONField(default=list, blank=True)
    checked_at = models.DateTimeField()
    error_at = models.DateTimeField(
        null=True, blank=True, help_text="The check failed to run; the rest is the last result."
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=Compliance.values), name="rules_state_status_valid"
            ),
        ]

    def __str__(self):
        return f"{self.check_row_id}: {self.status}"

    def status_on(self, now) -> str:
        return status_on(self.status, self.applies_from, now)


class Alert(models.Model):
    """One violation, from raised to cleared. Never deleted, never dismissed (D43, D72); who
    closed it as "Record corrected", and why, is in the audit trail (D73)."""

    check_row = models.ForeignKey(
        RuleCheck, on_delete=models.PROTECT, related_name="alerts", db_column="check_id"
    )
    raised_at = models.DateTimeField()
    raised_value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    raised_limit = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    cleared_at = models.DateTimeField(null=True, blank=True)
    cleared_value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    clear_reason = models.CharField(max_length=12, choices=ClearReason.choices, blank=True)

    class Meta:
        ordering = ["-raised_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(cleared_at__isnull=True, cleared_value__isnull=True, clear_reason="")
                | (
                    Q(cleared_at__isnull=False, clear_reason__in=ClearReason.values)
                    & Q(cleared_at__gte=F("raised_at"))
                ),
                name="rules_alert_clearing_complete",
            ),
            models.UniqueConstraint(
                fields=["check_row"],
                condition=Q(cleared_at__isnull=True),
                name="rules_alert_one_open",
            ),
        ]

    def __str__(self):
        return f"{self.check_row_id}: {self.raised_at:%Y-%m-%d}"


class RuleGuard(models.Model):
    """One row that exists only to be locked, so that checks run one after another."""

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(pk=1), name="rules_guard_single_row")]

    def __str__(self):
        return "Rule guard"
