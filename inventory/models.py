"""The inventory (SPEC §8): part types, their physical units, photos and documents.

A `PartType` is what a part is ("Cube Orange+"); a `Unit` is one piece of it, with its own
place and history. `SpecRow`s are owned by their part type: only the services change or
remove them, and their history is the part's audit events (as D58). Everything else is
soft-deleted with a reason (CLAUDE.md rule 4).

`mass_g` is what the team weighed. A manufacturer's weight is a spec row (D64).
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length, Lower, Trim
from django.db.models.lookups import GreaterThan

from arch.models import Node, not_blank
from core.documents import NAME_MAX
from core.models import DOCUMENT_PATH, SHA256, SoftDeletable, StoredImage

NAME_LENGTH = 120
REVISION_LENGTH = 20
URL_LENGTH = 500
NOTES_LENGTH = 2000
NOT_IN_USE_LENGTH = 200
SPEC_KEY_LENGTH = 60
SPEC_VALUE_LENGTH = 200
LABEL_LENGTH = 40
SERIAL_LENGTH = 80
UNIT_NOTES_LENGTH = 500
TITLE_LENGTH = 120


class Category(models.TextChoices):
    FLIGHT_CONTROLLER = "fc", "Flight controller"
    COMPUTE = "compute", "Companion computer"
    SENSOR = "sensor", "Sensor"
    CAMERA = "camera", "Camera"
    RADIO = "radio", "Radio / link"
    MOTOR = "motor", "Motor"
    ESC = "esc", "ESC"
    PROP = "prop", "Propeller"
    BATTERY = "battery", "Battery"
    SERVO = "servo", "Servo"
    POWER = "power", "Power / PCB"
    AIRFRAME = "airframe", "Airframe segment"
    MECHANISM = "mech", "Mechanism"
    PAYLOAD = "payload", "Payload"
    GROUND = "gcs", "Ground equipment"
    OTHER = "other", "Other"


class Make(models.TextChoices):
    COTS = "cots", "Bought"
    CUSTOM = "custom", "Own design"


class Status(models.TextChoices):
    ON_AIRCRAFT = "on_aircraft", "On aircraft"
    GROUND = "ground", "Ground"
    SPARE = "spare", "Spare"
    ORDERED = "ordered", "Ordered"
    FAULTY = "faulty", "Faulty"
    RETIRED = "retired", "Retired"


# A unit with one of these is being used, so its part type must be "in use" (plan, Q6).
STATUSES_IN_USE = (Status.ON_AIRCRAFT, Status.GROUND)


class Source(models.TextChoices):
    OFFICIAL = "official", "Official"
    COMPILED = "compiled", "Compiled by the team"


def revision_label(revision: str) -> str:
    """ "Rev B" for the stored "B". One typed with its "Rev" is left as it is."""
    if not revision or revision.lower().startswith("rev"):
        return revision
    return f"Rev {revision}"


class PartType(SoftDeletable):
    category = models.CharField(max_length=12, choices=Category.choices)
    name = models.CharField(max_length=NAME_LENGTH)
    manufacturer = models.CharField(max_length=NAME_LENGTH, blank=True)
    make = models.CharField(max_length=8, choices=Make.choices, default=Make.COTS)
    revision = models.CharField(
        max_length=REVISION_LENGTH, blank=True, help_text="Own designs only."
    )
    mass_g = models.DecimalField(
        max_digits=8,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Weighed mass of one unit, in grams. Empty: not weighed yet.",
    )
    pa_node = models.ForeignKey(
        Node,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="part_types",
        help_text="The physical node this part realises. Empty: not linked yet.",
    )
    datasheet_url = models.CharField(max_length=URL_LENGTH, blank=True)
    notes = models.TextField(blank=True)
    in_use = models.BooleanField(default=True)
    not_in_use_note = models.CharField(max_length=NOT_IN_USE_LENGTH, blank=True)
    search_text = models.TextField(blank=True, editable=False)
    seed_key = models.CharField(max_length=10, unique=True, null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )

    class Meta:
        ordering = ["name", "revision", "pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("name", "inventory_part_name_not_blank"),
            models.CheckConstraint(
                condition=Q(category__in=Category.values), name="inventory_part_category_valid"
            ),
            models.CheckConstraint(
                condition=Q(make__in=Make.values), name="inventory_part_make_valid"
            ),
            models.CheckConstraint(
                condition=Q(revision="") | Q(make=Make.CUSTOM),
                name="inventory_part_revision_is_custom",
            ),
            models.CheckConstraint(
                condition=Q(mass_g__isnull=True) | Q(mass_g__gt=0, mass_g__lt=100_000),
                name="inventory_part_mass_range",
            ),
            # A regex, not `startswith`: LIKE ignores case on SQLite but not on PostgreSQL.
            models.CheckConstraint(
                condition=Q(datasheet_url="") | Q(datasheet_url__regex=r"^https://"),
                name="inventory_part_datasheet_https",
            ),
            models.CheckConstraint(
                condition=Q(in_use=True) | GreaterThan(Length(Trim("not_in_use_note")), 0),
                name="inventory_part_not_in_use_says_why",
            ),
            models.CheckConstraint(
                condition=Q(in_use=False) | Q(not_in_use_note=""),
                name="inventory_part_in_use_has_no_note",
            ),
            models.UniqueConstraint(
                Lower("name"),
                "revision",
                condition=Q(deleted_at__isnull=True),
                name="inventory_part_name_live",
            ),
        ]

    @property
    def revision_label(self) -> str:
        return revision_label(self.revision)

    def __str__(self):
        return f"{self.name} {self.revision_label}".strip()


class SpecRow(models.Model):
    part_type = models.ForeignKey(PartType, on_delete=models.PROTECT, related_name="specs")
    order = models.PositiveSmallIntegerField()
    key = models.CharField(max_length=SPEC_KEY_LENGTH)
    value = models.CharField(max_length=SPEC_VALUE_LENGTH, blank=True)

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["part_type", "order"], name="inventory_spec_order"),
            not_blank("key", "inventory_spec_key_not_blank"),
        ]

    def __str__(self):
        return f"{self.key}: {self.value}"


class Unit(SoftDeletable):
    part_type = models.ForeignKey(PartType, on_delete=models.PROTECT, related_name="units")
    label = models.CharField(max_length=LABEL_LENGTH)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SPARE)
    serial = models.CharField(max_length=SERIAL_LENGTH, blank=True)
    notes = models.CharField(max_length=UNIT_NOTES_LENGTH, blank=True)
    cycles = models.PositiveIntegerField(
        null=True, blank=True, help_text="Charge cycles; batteries only."
    )
    seed_key = models.CharField(max_length=14, unique=True, null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )

    class Meta:
        ordering = ["pk"]  # the order they were added: "#10" after "#9"
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("label", "inventory_unit_label_not_blank"),
            models.CheckConstraint(
                condition=Q(status__in=Status.values), name="inventory_unit_status_valid"
            ),
            models.UniqueConstraint(
                "part_type",
                Lower("label"),
                condition=Q(deleted_at__isnull=True),
                name="inventory_unit_label_live",
            ),
            models.UniqueConstraint(
                "part_type",
                Lower("serial"),
                condition=Q(deleted_at__isnull=True) & ~Q(serial=""),
                name="inventory_unit_serial_live",
            ),
        ]

    def __str__(self):
        return self.label


class PartImage(StoredImage):
    part_type = models.ForeignKey(PartType, on_delete=models.PROTECT, related_name="images")

    class Meta(StoredImage.Meta):
        constraints = [
            *StoredImage.Meta.constraints,
            models.UniqueConstraint(
                fields=["part_type", "order"],
                condition=Q(deleted_at__isnull=True),
                name="inventory_partimage_order_live",
            ),
        ]

    def __str__(self):
        return self.alt or f"Photo {self.pk}"


class PartDocument(SoftDeletable):
    """A datasheet PDF, stored as uploaded and only ever downloaded (D63)."""

    part_type = models.ForeignKey(PartType, on_delete=models.PROTECT, related_name="documents")
    title = models.CharField(max_length=TITLE_LENGTH)
    source = models.CharField(max_length=10, choices=Source.choices)
    file = models.CharField(max_length=120, unique=True, editable=False)
    original_name = models.CharField(
        max_length=NAME_MAX, editable=False, help_text="Sanitised; only the download's name."
    )
    bytes = models.PositiveIntegerField(editable=False)
    sha256 = models.CharField(max_length=64, editable=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", editable=False
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            not_blank("title", "inventory_document_title_not_blank"),
            not_blank("original_name", "inventory_document_name_not_blank"),
            models.CheckConstraint(
                condition=Q(source__in=Source.values), name="inventory_document_source_valid"
            ),
            models.CheckConstraint(
                condition=Q(file__regex=DOCUMENT_PATH), name="inventory_document_file_path"
            ),
            models.CheckConstraint(condition=Q(bytes__gt=0), name="inventory_document_has_bytes"),
            models.CheckConstraint(
                condition=Q(sha256__regex=SHA256), name="inventory_document_sha256"
            ),
        ]

    def __str__(self):
        return self.title
