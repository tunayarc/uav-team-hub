"""python manage.py move_database --from <SQLite file> | --to <new SQLite file>"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections

from core import move
from core.backup import check_database, check_target
from core.pgtools import BackupError, check_readable, refused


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
        except OSError as error:
            raise CommandError(refused(error)) from error
        self.stdout.write(f"{rows} rows moved, and every value compared.")
        if source:
            self.stdout.write("Next: check_rules, then start the site and look at it.")
        self.stdout.write("Everybody signs in again.")

    def _fill(self, file: Path) -> int:
        check_readable(file)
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
            move.new_sqlite(file)
            rows = move.fill_sqlite(file)
            check_database(file)
        except BaseException:
            file.unlink(missing_ok=True)  # never half a database under a good name
            raise
        return rows
