"""python manage.py move_database --from <SQLite file> | --to <new SQLite file>"""

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections

from core import move
from core.backup import check_database, check_target
from core.logs import clean
from core.pgtools import BackupError


class Command(BaseCommand):
    help = (
        "Move every row between an SQLite file and the PostgreSQL database of DATABASE_URL, and "
        "compare each value. Stop the site first, and run it as the owner of the tables. The "
        "uploaded files do not move: restore_backup unpacks them."
    )

    def add_arguments(self, parser):
        way = parser.add_mutually_exclusive_group(required=True)
        way.add_argument("--from", dest="source", help="Fill PostgreSQL from this SQLite file.")
        way.add_argument("--to", dest="target", help="Write PostgreSQL into this new SQLite file.")

    def handle(self, *args, source=None, target=None, **options):
        if connections[DEFAULT_DB_ALIAS].vendor != "postgresql":
            raise CommandError("DATABASE_URL must name the PostgreSQL database.")
        try:
            rows = self._fill(Path(source)) if source else self._write(Path(target))
        except (move.MoveError, BackupError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"{rows} rows moved, and every value compared.")
        if source:
            self.stdout.write("Next: check_rules, then start the site and look at it.")
        self.stdout.write("Everybody signs in again.")

    def _fill(self, file: Path) -> int:
        if not file.is_file():
            raise move.MoveError(f"There is no file {file}.")
        check_database(file)
        move.connect(move.SOURCE, move.sqlite(file, read_only=True))
        try:
            return move.move(move.SOURCE, DEFAULT_DB_ALIAS)
        finally:
            move.disconnect(move.SOURCE)

    def _write(self, file: Path) -> int:
        file = file.resolve()
        check_target(file.parent)
        if file.exists():
            raise move.MoveError(f"{file} exists already. Nothing is overwritten.")
        file.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._new_sqlite(file)
            move.connect(move.TARGET, move.sqlite(file, read_only=False))
            rows = move.move(DEFAULT_DB_ALIAS, move.TARGET)
            move.disconnect(move.TARGET)
            check_database(file)
        except BaseException:
            move.disconnect(move.TARGET)
            file.unlink(missing_ok=True)  # never half a database under a good name
            raise
        return rows

    def _new_sqlite(self, file: Path) -> None:
        """In a process of its own: our migrations write to the default database, which here is
        the one we must only read."""
        with tempfile.TemporaryDirectory() as work:
            self._migrate(file, work)

    def _migrate(self, file: Path, work: str) -> None:
        keep = {n: v for n, v in os.environ.items() if n.upper() in ("PATH", "SYSTEMROOT")}
        env = keep | {
            "SITE_ENV": "local",
            "SECRET_KEY": secrets.token_urlsafe(50),
            "DATABASE_URL": f"sqlite:///{file.as_posix()}",
            "VAR_DIR": work,
            "ALLOWED_HOSTS": "localhost",
            "PYTHONUTF8": "1",
        }
        file.touch(mode=0o600)
        for command in ("migrate", "createcachetable"):
            done = subprocess.run(
                [sys.executable, str(settings.BASE_DIR / "manage.py"), command, "-v", "0"],
                cwd=settings.BASE_DIR,
                env=env,
                capture_output=True,
                encoding="utf-8",
            )
            if done.returncode:
                last = (done.stderr.strip().splitlines() or ["no message"])[-1]
                raise move.MoveError(f"{command} failed on the new file: {clean(last)}")
