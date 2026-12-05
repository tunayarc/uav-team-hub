"""Validation of the values people type into account forms: email and names."""

import unicodedata

from django.core.exceptions import ValidationError

TEAM_EMAIL_DOMAIN = "metu.edu.tr"


def normalize_email_address(email: str | None) -> str:
    """Email as stored: surrounding space removed, all lowercase (D3)."""
    return (email or "").strip().lower()


def validate_team_email(email: str) -> str:
    """Accept only a plain address at exactly @metu.edu.tr; return it normalized.

    Used for password sign-ups and createsuperuser. Google sign-in accepts any
    address (D2). Subdomains, non-ASCII look-alikes, spaces and extra "@" are
    rejected; the message does not say whether the address is registered.
    """
    email = normalize_email_address(email)
    local, at, domain = email.rpartition("@")
    if (
        not at
        or not local
        or "@" in local
        or not email.isascii()
        or any(ch.isspace() for ch in email)
        or domain != TEAM_EMAIL_DOMAIN
    ):
        raise ValidationError(
            f"Use your university address ending in @{TEAM_EMAIL_DOMAIN}.",
            code="team_email",
        )
    return email


def clean_person_name(value: str | None) -> str:
    """Remove control and formatting characters, collapse spaces.

    Turkish letters are kept as typed ("Tunay Arıcı").
    """
    value = unicodedata.normalize("NFC", value or "")
    value = " ".join(value.split())  # newlines and tabs become spaces first
    value = "".join(ch for ch in value if not unicodedata.category(ch).startswith("C"))
    value = " ".join(value.split())
    if not value:
        raise ValidationError("This field is required.", code="required")
    return value
