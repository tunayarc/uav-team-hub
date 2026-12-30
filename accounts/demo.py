"""Makes a restored copy of the site safe to show over an unencrypted connection (D96).

Everybody's real password hash and session leaves the copy, and a few demo accounts with
random passwords come in. It must never run on the real data, so it works only inside a
folder that `tools/demo.ps1` marked.
"""

import secrets
from dataclasses import dataclass
from pathlib import Path

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone

from audit.actions import Action
from audit.services import record

from .models import Role
from .services import snapshot

MARKER = "uav-demo.marker"
# (address, last name, role, subteam). ".test" can never be a real address.
ACCOUNTS = [
    ("admin@demo.test", "Admin", Role.ADMIN, "avionics"),
    ("one@demo.test", "One", Role.MEMBER, "structures"),
    ("two@demo.test", "Two", Role.MEMBER, "aerodynamics"),
    ("three@demo.test", "Three", Role.MEMBER, "software"),
]
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # none that look alike on a phone


class DemoError(RuntimeError):
    """Why this is not a demo copy."""


@dataclass(frozen=True)
class Login:
    email: str
    password: str


def _password() -> str:
    return "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(3))


def check_folder(folder: Path) -> None:
    """Refuse anything but a marked folder that holds the database and the uploads in use."""
    folder, code = Path(folder).resolve(), Path(settings.BASE_DIR).resolve()
    if not (folder / MARKER).is_file():
        raise DemoError(f"{folder} is not a demo folder: it has no {MARKER}.")
    if folder == code or code in folder.parents or folder in code.parents:
        raise DemoError(f"{folder} is this code folder, or in or above it.")
    if connection.vendor != "sqlite":
        raise DemoError("The demo runs on an SQLite copy.")
    for what, path in (
        ("The database", connection.settings_dict["NAME"]),
        ("MEDIA_ROOT", settings.MEDIA_ROOT),
    ):
        if folder not in Path(path).resolve().parents:
            raise DemoError(f"{what} is not in {folder}. Nothing was changed.")


@transaction.atomic
def prepare(folder: Path) -> list[Login]:
    check_folder(folder)
    User = get_user_model()
    for user in User.objects.all():
        user.set_unusable_password()
        user.save(update_fields=["password"])
    Session.objects.all().delete()
    cache.clear()
    logins = []
    for email, last_name, role, subteam in ACCOUNTS:
        login = Login(email, _password())
        user = User.objects.create_user(
            email,
            login.password,
            first_name="Demo",
            last_name=last_name,
            department="OTHER",
            subteam=subteam,
            role=role,
            approved_at=timezone.now(),
        )
        EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
        record(actor=user, action=Action.USER_SIGNUP, target=user, after=snapshot(user))
        logins.append(login)
    return logins
