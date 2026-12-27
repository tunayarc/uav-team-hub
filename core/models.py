"""Abstract bases shared by the apps. This app has no tables of its own."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length, Trim
from django.db.models.lookups import GreaterThan

from .images import LONG_SIDE

# Checks on stored text use regular expressions written so that SQLite (Python's `re`) and
# PostgreSQL read them the same way: [0-9] and not \d (which matches other digits in Python),
# \Z and not $ (which also matches before a final newline in Python).
SHA256 = r"^[0-9a-f]{64}\Z"
PHOTO_PATH = r"^(parts|log)/[0-9]{4}/[0-9]{2}/[0-9a-f]{32}\.webp\Z"
THUMB_PATH = r"^(parts|log)/[0-9]{4}/[0-9]{2}/[0-9a-f]{32}_t\.webp\Z"
DOCUMENT_PATH = r"^documents/[0-9]{4}/[0-9]{2}/[0-9a-f]{32}\.pdf\Z"


class SoftDeleteQuerySet(models.QuerySet):
    def live(self):
        return self.filter(deleted_at__isnull=True)


class SoftDeletable(models.Model):
    """Rows are marked deleted with who and why, never removed (CLAUDE.md rule 4).

    A subclass with its own constraints lists `*SoftDeletable.Meta.constraints` first."""

    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )
    delete_reason = models.TextField(blank=True, editable=False)

    objects = SoftDeleteQuerySet.as_manager()

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=Q(deleted_at__isnull=True)
                | (Q(deleted_by__isnull=False) & GreaterThan(Length(Trim("delete_reason")), 0)),
                name="%(app_label)s_%(class)s_delete_is_complete",
            ),
        ]


class StoredImage(SoftDeletable):
    """A processed photo (core.images): the paths of the photo and its thumbnail.

    No ImageField: it would decode the file again on every validation (D62)."""

    file = models.CharField(max_length=120, unique=True, editable=False)
    thumb = models.CharField(max_length=120, unique=True, editable=False)
    width = models.PositiveSmallIntegerField(editable=False)
    height = models.PositiveSmallIntegerField(editable=False)
    bytes = models.PositiveIntegerField(editable=False)
    sha256 = models.CharField(max_length=64, editable=False)
    alt = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", editable=False
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["order", "pk"]
        constraints = [
            *SoftDeletable.Meta.constraints,
            models.CheckConstraint(
                condition=Q(file__regex=PHOTO_PATH), name="%(app_label)s_%(class)s_file_path"
            ),
            models.CheckConstraint(
                condition=Q(thumb__regex=THUMB_PATH), name="%(app_label)s_%(class)s_thumb_path"
            ),
            models.CheckConstraint(
                condition=Q(width__gte=1, width__lte=LONG_SIDE)
                & Q(height__gte=1, height__lte=LONG_SIDE),
                name="%(app_label)s_%(class)s_dimensions",
            ),
            models.CheckConstraint(
                condition=Q(bytes__gt=0), name="%(app_label)s_%(class)s_has_bytes"
            ),
            models.CheckConstraint(
                condition=Q(sha256__regex=SHA256), name="%(app_label)s_%(class)s_sha256"
            ),
        ]
