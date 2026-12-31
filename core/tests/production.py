"""A complete, safe set of production settings, and a way to start the site with them."""

import os
import subprocess
import sys

from django.conf import settings

SECRET = "k3v9-Zt7!qLw2_Xr8mBn4#Yc6pHd1sGf5uJe0aTiOoVzRbQxMKW"


def good_env(root) -> dict[str, str]:
    """What an admin sets. `root` is a temporary folder that stands for the server's disk."""
    return {
        "SITE_ENV": "production",
        "SECRET_KEY": SECRET,
        "ALLOWED_HOSTS": "uav.example.org",
        "DATABASE_URL": "postgres://uavhub:s3cr%40t@localhost:5432/uavhub",
        "VAR_DIR": str(root / "var"),
        "BACKUP_DIR": str(root / "backups"),
        "CLIENT_IP_HEADER": "X-Real-IP",
        "EMAIL_HOST": "smtp.example.org",
        "EMAIL_HOST_USER": "uav",
        "EMAIL_HOST_PASSWORD": "mail-s3cret",
        "DEFAULT_FROM_EMAIL": "UAV Team Hub <noreply@example.org>",
    }


def run(env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    """`python <args>` in the code folder with these settings and nothing else of ours."""
    keep = {
        name: value
        for name, value in os.environ.items()
        if name.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE")
    }
    return subprocess.run(
        [sys.executable, *args],
        cwd=settings.BASE_DIR,
        env=keep | {"PYTHONUTF8": "1", "DJANGO_SETTINGS_MODULE": "config.settings"} | env,
        capture_output=True,
        encoding="utf-8",
    )
