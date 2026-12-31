"""What only the web process must check before it answers its first request (D99).

`config/wsgi.py` and `config/asgi.py` call it. The commands do not: the user who migrates or
makes the backups may do things that the site must not.
"""

import os
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.exceptions import ImproperlyConfigured
from django.db import Error, connection

from core.logs import describe
from core.privileges import problems

from . import site_env


def _writable(path: Path) -> Path | None:
    """The folder itself or one above it that this process can change. Whoever can write to
    a folder above can rename the one below and put another in its place."""
    return next((p for p in (path, *path.parents) if os.access(p, os.W_OK)), None)


def _folders() -> str | None:
    code, backups = Path(settings.BASE_DIR), Path(settings.BACKUP_DIR)
    if found := _writable(code):
        return (
            f"The site can write to {found}, so a break-in could change its code. Give the "
            "code to root, and run the site as a user of its own, never as root."
        )
    if found := _writable(backups):
        return (
            f"The site can write to {found}, so a break-in could delete the backups in "
            f"{backups}. Give them to a user of their own."
        )
    if os.access(backups, os.R_OK):
        return f"The site can read the backups in {backups}. Only their own user may (mode 0700)."
    try:
        Path(settings.FILE_UPLOAD_TEMP_DIR).mkdir(mode=0o750, exist_ok=True)
        Path(settings.MEDIA_ROOT).mkdir(mode=0o750, exist_ok=True)
    except OSError as error:
        return f"The site cannot use its own folders in VAR_DIR and MEDIA_ROOT: {error.strerror}."
    for path in (settings.FILE_UPLOAD_TEMP_DIR, settings.MEDIA_ROOT):
        if not os.access(path, os.W_OK):
            return f"The site cannot write to {path}. The folder must belong to the site's user."
    return None


def _static_files() -> str | None:
    if not getattr(staticfiles_storage, "hashed_files", None):
        return (
            f"There are no static files in {settings.STATIC_ROOT}. "
            "Run: python manage.py collectstatic"
        )
    return None


def _database() -> str | None:
    try:
        found = problems()
    except Error as error:
        return f"The database does not answer: {describe(error)}. Is DATABASE_URL right?"
    finally:
        connection.close()  # a server may start its workers from this process
    if found:
        return (
            f"{found[0]} As the owner of the tables, run migrate, createcachetable and "
            "db_privileges."
        )
    return None


def check_web_process() -> None:
    if settings.SITE_ENV != site_env.PRODUCTION:
        return
    if settings.COMMANDS_ONLY:
        raise ImproperlyConfigured(
            "The site does not start. COMMANDS_ONLY is set: these are the settings of a job, "
            "such as the backup, without the site's secrets. Start the site with its own."
        )
    if problem := _folders() or _static_files() or _database():
        raise ImproperlyConfigured(f"The site does not start. {problem}")
