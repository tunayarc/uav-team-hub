"""Competition stages and team milestones: the data behind the countdowns and the
phase bar (DESIGN.md). Admins keep them current on the Calendar page; nothing
about the calendar is hard-coded."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Length, Trim
from django.db.models.lookups import GreaterThan

# Official TEKNOFEST times of day are given in Turkish time; the team works in
# local time (settings.TIME_ZONE, Cyprus). The two differ by an hour in winter (D35).
COMPETITION_TIME_ZONE = "Europe/Istanbul"


INSPECTION_TAKEN = (
    "Another date is already marked as the technical inspection. Remove that mark first."
)


class Kind(models.TextChoices):
    OFFICIAL = "official", "Competition stage"
    TEAM = "team", "Team milestone"


class DateStatus(models.TextChoices):
    ESTIMATED = "estimated", "Estimated"
    OFFICIAL = "official", "Official"


class DeadlineQuerySet(models.QuerySet):
    def live(self):
        return self.filter(deleted_at__isnull=True)


class Deadline(models.Model):
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OFFICIAL)
    start_date = models.DateField(help_text="The date, or the first day of a range.")
    end_date = models.DateField(
        null=True, blank=True, help_text="Last day of a range; empty for a single date."
    )
    time = models.TimeField(
        null=True,
        blank=True,
        help_text="Time of day, if one is given: Turkish time for competition stages, "
        "local time for team milestones.",
    )
    status = models.CharField(
        max_length=16, choices=DateStatus.choices, default=DateStatus.ESTIMATED
    )
    note = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField(
        default=0, help_text="Breaks ties between dates on the same day; lower comes first."
    )
    is_inspection = models.BooleanField(
        default=False,
        help_text="The team's technical inspection: the rule checks compare the aircraft with it.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    delete_reason = models.TextField(blank=True)

    objects = DeadlineQuerySet.as_manager()

    class Meta:
        ordering = ["start_date", "order", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="deadline_end_not_before_start",
                violation_error_message="The last day cannot be before the first day.",
            ),
            models.CheckConstraint(
                condition=GreaterThan(Length(Trim("name")), 0),
                name="deadline_name_not_blank",
                violation_error_message="Give the date a name.",
            ),
            models.CheckConstraint(condition=Q(kind__in=Kind.values), name="deadline_kind_valid"),
            models.CheckConstraint(
                condition=Q(status__in=DateStatus.values), name="deadline_status_valid"
            ),
            models.CheckConstraint(
                condition=Q(deleted_at__isnull=True) | ~Q(delete_reason=""),
                name="deadline_delete_has_reason",
            ),
            models.CheckConstraint(
                condition=Q(is_inspection=False) | Q(kind=Kind.TEAM, end_date__isnull=True),
                name="deadline_inspection_is_a_team_day",
                violation_error_message="Only a team milestone on a single day can be the "
                "technical inspection.",
            ),
            models.UniqueConstraint(
                fields=["is_inspection"],
                condition=Q(is_inspection=True, deleted_at__isnull=True),
                name="deadline_one_inspection",
                violation_error_message=INSPECTION_TAKEN,
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def last_date(self):
        return self.end_date or self.start_date

    @property
    def is_range(self) -> bool:
        return self.end_date is not None and self.end_date != self.start_date

    @property
    def time_zone(self) -> str:
        """The zone `time` is given in."""
        return COMPETITION_TIME_ZONE if self.kind == Kind.OFFICIAL else settings.TIME_ZONE

    @property
    def is_estimated(self) -> bool:
        return self.status == DateStatus.ESTIMATED
