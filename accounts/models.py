"""Team members. The email is the login; there is no username (D3).

States (D4):
- pending: signed up, `approved_at` empty. Cannot sign in.
- active: approved and `is_active`.
- deactivated: `is_active` false. Cannot sign in; history stays.
"""

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length, Lower, Trim
from django.db.models.lookups import GreaterThan
from django.utils import timezone

from core.text import fold

from .validation import normalize_email_address


class Role(models.TextChoices):
    VIEWER = "viewer", "Viewer"
    MEMBER = "member", "Member"
    ADMIN = "admin", "Admin"


ROLE_RANK = {Role.VIEWER: 0, Role.MEMBER: 1, Role.ADMIN: 2}


class Theme(models.TextChoices):
    """Light or dark display. A personal preference, not audited (D31)."""

    SYSTEM = "system", "Device"
    LIGHT = "light", "Light"
    DARK = "dark", "Dark"


# The fields `search_text` is made from; saving any of them refreshes it.
SEARCH_SOURCE_FIELDS = frozenset({"first_name", "last_name", "email", "department", "subteam"})


def person_search_text(first_name, last_name, email, department, subteam) -> str:
    """Folded text people are found by: name, email, department and subteam (code and name)."""
    departments = dict(settings.TEAM_DEPARTMENTS)
    subteams = dict(settings.TEAM_SUBTEAMS)
    short_names = getattr(settings, "TEAM_SUBTEAM_SHORT_NAMES", {})
    parts = [
        first_name,
        last_name,
        email,
        department,
        departments.get(department, ""),
        subteams.get(subteam, ""),
        short_names.get(subteam, ""),
    ]
    return fold(" ".join(p for p in parts if p))


def department_choices():
    """settings.TEAM_DEPARTMENTS, read when used, so extending it needs no migration."""
    return settings.TEAM_DEPARTMENTS


def subteam_choices():
    return settings.TEAM_SUBTEAMS


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        email = normalize_email_address(email)
        if not email:
            raise ValueError("An email address is required.")
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # None gives an unusable password
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Create an approved admin superuser; enforces @metu.edu.tr and writes an audit event."""
        from .services import create_superuser

        return create_superuser(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("email address", max_length=254, unique=True)
    first_name = models.CharField("first name", max_length=150)
    last_name = models.CharField("last name", max_length=150)
    department = models.CharField(max_length=32, choices=department_choices)
    subteam = models.CharField(
        max_length=32, choices=subteam_choices, blank=True, help_text="Set by admins."
    )
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.VIEWER)
    is_active = models.BooleanField(
        "active", default=True, help_text="Unticked means deactivated: cannot sign in."
    )
    is_staff = models.BooleanField(
        "Django admin access", default=False, help_text="Superusers only (D6)."
    )
    date_joined = models.DateTimeField(default=timezone.now)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    theme = models.CharField(
        max_length=8,
        choices=Theme.choices,
        default=Theme.SYSTEM,
        help_text="Light or dark display; Device follows the phone or computer setting.",
    )
    search_text = models.TextField(
        blank=True, editable=False, help_text="Folded name, email, department, subteam."
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name", "department"]

    class Meta:
        ordering = ["first_name", "last_name", "email"]
        constraints = [
            # Stored lowercase, so the plain unique index is case-insensitive.
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="accounts_user_email_lowercase"
            ),
            models.CheckConstraint(
                condition=Q(role__in=Role.values), name="accounts_user_role_valid"
            ),
            models.CheckConstraint(
                condition=Q(approved_by__isnull=True) | Q(approved_at__isnull=False),
                name="accounts_user_approver_needs_approval",
            ),
            models.CheckConstraint(
                condition=GreaterThan(Length(Trim("first_name")), 0),
                name="accounts_user_first_name_not_blank",
            ),
            models.CheckConstraint(
                condition=GreaterThan(Length(Trim("last_name")), 0),
                name="accounts_user_last_name_not_blank",
            ),
            # Not a fixed list in the database, so settings can grow without a migration.
            models.CheckConstraint(
                condition=~Q(department=""), name="accounts_user_department_not_blank"
            ),
            models.CheckConstraint(
                condition=Q(is_superuser=False) | Q(role=Role.ADMIN),
                name="accounts_user_superuser_is_admin",
            ),
        ]

    def __str__(self):
        return self.credit or self.email

    def save(self, *args, **kwargs):
        self.email = normalize_email_address(self.email)
        self.search_text = person_search_text(
            self.first_name, self.last_name, self.email, self.department, self.subteam
        )
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and SEARCH_SOURCE_FIELDS & set(update_fields):
            kwargs["update_fields"] = {*update_fields, "search_text"}
        super().save(*args, **kwargs)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def subteam_short_name(self) -> str:
        if not self.subteam:
            return ""
        short_names = getattr(settings, "TEAM_SUBTEAM_SHORT_NAMES", {})
        return short_names.get(self.subteam) or self.get_subteam_display()

    @property
    def credit(self) -> str:
        """How a person is credited everywhere: "Name · Department · Subteam".

        The department appears as its short code (EEE), the subteam by its short
        name (settings.TEAM_SUBTEAM_SHORT_NAMES, falling back to its label).
        """
        parts = [self.full_name, self.department, self.subteam_short_name]
        return " · ".join(p for p in parts if p)

    def get_full_name(self) -> str:
        return self.full_name

    def get_short_name(self) -> str:
        return self.first_name

    @property
    def is_approved(self) -> bool:
        return self.approved_at is not None

    @property
    def is_pending(self) -> bool:
        return self.approved_at is None and self.is_active

    def has_role(self, role: str) -> bool:
        """True if this user may act with at least `role` right now."""
        return (
            self.is_active
            and self.is_approved
            and ROLE_RANK.get(self.role, -1) >= ROLE_RANK[Role(role)]
        )

    @property
    def is_app_admin(self) -> bool:
        return self.has_role(Role.ADMIN)
