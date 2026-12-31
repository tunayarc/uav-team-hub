"""A small site on disk to back up: the test database as a file, and two uploads."""

import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from django.conf import settings
from django.db import connection

from core import backup


def make_site(root: Path, settings, monkeypatch) -> Path:
    """Write the test database's present state to a file and let the commands use it."""
    if connection.vendor != "sqlite":
        pytest.skip("backs up an SQLite database")
    path = root / "live" / "db.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    connection.ensure_connection()
    # Not `backup()`: it waits for the test's own open transaction to end.
    path.write_bytes(connection.connection.serialize())
    monkeypatch.setattr(backup, "database_path", lambda: path)
    settings.BACKUP_DIR = root / "backups"
    return path


def dump(path: Path) -> list[str]:
    """Every table and every row, as SQL."""
    with closing(sqlite3.connect(path)) as db:
        return list(db.iterdump())


def tree(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def migrate(url: str, var: Path) -> None:
    """`migrate` and `createcachetable` on another database, as an admin runs them."""
    env = os.environ | {"DATABASE_URL": url, "VAR_DIR": str(var), "SITE_ENV": "local"}
    for command in ("migrate", "createcachetable"):
        done = subprocess.run(
            [sys.executable, "manage.py", command, "-v0"],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            encoding="utf-8",
        )
        assert done.returncode == 0, done.stderr
