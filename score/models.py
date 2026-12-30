"""What the score is computed from, besides the log, the inventory and the rulebook
(SPEC §10c; D79, D83).

`BaseValue`: what we take the other teams to have, one row per number. `Estimate`: a value of
ours that nobody has measured yet. The formula itself is `score.formulas`, its numbers are
`rules.ScoreFormula`.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from arch.models import not_blank
from core.models import SoftDeletable

SOURCE_LENGTH = 300
NOTE_LENGTH = 300
NAME_LENGTH = 80


class Quantity(models.TextChoices):
    """What the formula compares. The setup time is one value for the field and one for each
    of our tasks (S10)."""

    BOX = "box", "Box volume"
    SETUP = "setup", "Setup time"
    SETUP1 = "setup1", "Setup time, Task 1"
    SETUP2 = "setup2", "Setup time, Task 2"
    MASS = "mass", "Empty mass"
    PAYLOAD = "payload", "Payload, both together"
    TIME1 = "time1", "Task 1 time"
    TIME2 = "time2", "Task 2 time"
    DROP_4X4 = "drop_4x4", "4×4 drop distance"
    DROP_2X2 = "drop_2x2", "2×2 drop distance"
    VIDEO = "video", "Video"
    AUTONOMOUS = "autonomous", "Autonomous take-off and landing"


UNITS = {
    "box": "L",
    "setup": "s",
    "setup1": "s",
    "setup2": "s",
    "mass": "g",
    "payload": "g",
    "time1": "s",
    "time2": "s",
    "drop_4x4": "m",
    "drop_2x2": "m",
    "video": "points",
    "autonomous": "",
}
FIELD_QUANTITIES = (
    "box",
    "setup",
    "mass",
    "payload",
    "time1",
    "time2",
    "drop_4x4",
    "drop_2x2",
    "video",
)
OWN_QUANTITIES = tuple(one for one in Quantity.values if one != "setup")
# The formula divides by these, so 0 is not a value.
DIVISORS = ("box", "setup1", "setup2", "mass", "time1", "time2")
HIGHER_IS_BETTER = ("payload", "video")


class Slot(models.TextChoices):
    """Which number of a quantity. The first three are the fields to compare with."""

    WEAK = "weak", "Weak field"
    TYPICAL = "typical", "Typical field"
    STRONG = "strong", "Strong field"
    LOW = "low", "Lowest realistic"
    STEP = "step", "Step for advice"


FIELDS = (Slot.WEAK.value, Slot.TYPICAL.value, Slot.STRONG.value)


def slots_of(quantity: str) -> tuple[str, ...]:
    """The video is not compared with others, and more payload is better, so neither has a
    lowest realistic value."""
    if quantity == Quantity.VIDEO:
        return (Slot.STEP.value,)
    if quantity == Quantity.PAYLOAD:
        return (*FIELDS, Slot.STEP.value)
    return tuple(Slot.values)


class Basis(models.TextChoices):
    ASSUMPTION = "assumption", "Assumption"
    CALIBRATED = "calibrated", "Calibrated"  # a published result or our own measurement


class BaseValue(models.Model):
    """One number about the other teams, with its own source and status."""

    quantity = models.CharField(max_length=12, choices=Quantity.choices)
    slot = models.CharField(max_length=8, choices=Slot.choices)
    value = models.DecimalField(max_digits=12, decimal_places=3)
    status = models.CharField(max_length=10, choices=Basis.choices, default=Basis.ASSUMPTION)
    source = models.CharField(max_length=SOURCE_LENGTH, help_text="Where the number comes from.")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Empty: the starting value, set by the system.",
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["quantity", "slot"], name="score_base_one_per_slot"),
            models.CheckConstraint(
                condition=Q(quantity__in=FIELD_QUANTITIES), name="score_base_quantity_valid"
            ),
            models.CheckConstraint(condition=Q(slot__in=Slot.values), name="score_base_slot_valid"),
            models.CheckConstraint(
                condition=(~Q(quantity="video") | Q(slot="step"))
                & (~Q(quantity="payload") | ~Q(slot="low")),
                name="score_base_slot_of_quantity",
            ),
            models.CheckConstraint(condition=Q(value__gt=0), name="score_base_value_positive"),
            models.CheckConstraint(
                condition=~Q(quantity="video") | Q(value__lte=10), name="score_base_video_step"
            ),
            models.CheckConstraint(
                condition=Q(status__in=Basis.values), name="score_base_status_valid"
            ),
            not_blank("source", "score_base_source_not_blank"),
        ]

    def __str__(self):
        return f"{self.quantity} {self.slot}: {self.value}"


class Estimate(models.Model):
    """A value of ours typed in by a member, used only while there is no data. One row per
    quantity; taken back, it stays with no value."""

    quantity = models.CharField(max_length=12, choices=Quantity.choices, unique=True)
    value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    note = models.CharField(max_length=NOTE_LENGTH, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__in=OWN_QUANTITIES), name="score_estimate_quantity_valid"
            ),
            models.CheckConstraint(
                condition=Q(value__isnull=True) | Q(value__gte=0),
                name="score_estimate_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(value__isnull=True) | ~Q(quantity__in=DIVISORS) | Q(value__gt=0),
                name="score_estimate_divisor_positive",
            ),
            models.CheckConstraint(
                condition=Q(value__isnull=True) | ~Q(quantity="video") | Q(value__lte=10),
                name="score_estimate_video_range",
            ),
            models.CheckConstraint(
                condition=Q(value__isnull=True) | ~Q(quantity="autonomous") | Q(value__in=[0, 1]),
                name="score_estimate_autonomous_yes_no",
            ),
        ]

    def __str__(self):
        return f"{self.quantity}: {self.value}"


class Side(models.TextChoices):
    OURS = "ours", "Ours"
    FIELD = "field", "Best of the others"
    LIMIT = "limit", "Limit"


class Origin(models.TextChoices):
    DATA = "data", "data"
    ESTIMATE = "estimate", "estimate"
    ASSUMPTION = "assumption", "assumption"
    CALIBRATED = "calibrated", "calibrated"
    MANUAL = "manual", "entered by hand"
    RULEBOOK = "rulebook", "rulebook"


# What a scenario stores, by side. Ours are the fields of `formulas.Own`, the others' those
# of `formulas.Field`, the limits those of `formulas.Limits`.
YES_NO_VALUES = ("task1", "task2", "autonomous1", "autonomous2", "detected", "pole1", "pole2")
OUR_NUMBERS = tuple(one for one in OWN_QUANTITIES if one != "autonomous")
OUR_VALUES = (*OUR_NUMBERS, *YES_NO_VALUES, "conduct")
FIELD_VALUES = tuple(one for one in FIELD_QUANTITIES if one != "video")
LIMIT_VALUES = ("mass_g", "setup_s", "time1_s", "time2_s", "drop_m")


class Scenario(SoftDeletable):
    """A named copy of all values, ours and the field's. Written once: to change one, copy
    it and save again."""

    name = models.CharField(max_length=NAME_LENGTH)
    note = models.CharField(max_length=NOTE_LENGTH, blank=True)
    version = models.ForeignKey("rules.RulebookVersion", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("name", "score_scenario_name_not_blank"),
            models.UniqueConstraint(
                Lower("name"),
                condition=Q(deleted_at__isnull=True),
                name="score_scenario_live_name",
            ),
        ]

    def __str__(self):
        return self.name


class ScenarioValue(models.Model):
    scenario = models.ForeignKey(Scenario, on_delete=models.PROTECT, related_name="values")
    side = models.CharField(max_length=6, choices=Side.choices)
    quantity = models.CharField(max_length=12)
    value = models.DecimalField(max_digits=12, decimal_places=3)
    origin = models.CharField(max_length=10, choices=Origin.choices)
    source = models.CharField(max_length=SOURCE_LENGTH, blank=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["scenario", "side", "quantity"], name="score_svalue_one_per_quantity"
            ),
            models.CheckConstraint(
                condition=Q(side="ours", quantity__in=OUR_VALUES)
                | Q(side="field", quantity__in=FIELD_VALUES)
                | Q(side="limit", quantity__in=LIMIT_VALUES),
                name="score_svalue_quantity_of_side",
            ),
            models.CheckConstraint(
                condition=Q(origin__in=Origin.values), name="score_svalue_origin_valid"
            ),
            models.CheckConstraint(condition=Q(value__gte=0), name="score_svalue_not_negative"),
            models.CheckConstraint(
                condition=~(Q(quantity__in=(*DIVISORS, "setup")) | Q(side="limit"))
                | Q(value__gt=0),
                name="score_svalue_divisor_positive",
            ),
            models.CheckConstraint(
                condition=~Q(quantity="video") | Q(value__lte=10), name="score_svalue_video_range"
            ),
            models.CheckConstraint(
                condition=~Q(quantity__in=YES_NO_VALUES) | Q(value__in=[0, 1]),
                name="score_svalue_yes_no",
            ),
        ]

    def __str__(self):
        return f"{self.side} {self.quantity}: {self.value}"
