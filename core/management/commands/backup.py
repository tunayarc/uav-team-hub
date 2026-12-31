"""python manage.py backup [--to folder] [--keep 10] [--keep-months 6]"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.backup import KEEP, KEEP_MONTHS, BackupError, create
from core.pgtools import refused


class Command(BaseCommand):
    help = "Copy the database and the uploaded files into one verified archive."

    def add_arguments(self, parser):
        parser.add_argument("--to", help="The folder for the archives (default: BACKUP_DIR).")
        parser.add_argument("--keep", type=int, default=KEEP, help="How many of the newest stay.")
        parser.add_argument(
            "--keep-months",
            type=int,
            default=KEEP_MONTHS,
            help="Of how many months the newest archive stays as well.",
        )

    def handle(self, *args, to=None, keep, keep_months, **options):
        if keep < 1 or keep_months < 0:
            raise CommandError("--keep must be at least 1 and --keep-months at least 0.")
        try:
            made = create(to or settings.BACKUP_DIR, keep=keep, months=keep_months)
        except BackupError as error:
            raise CommandError(str(error)) from error
        except OSError as error:
            raise CommandError(refused(error)) from error
        size = made.path.stat().st_size / 2**20
        self.stdout.write(f"{made.path} ({size:.1f} MB)")
        self.stdout.write(f"The database and {made.files} uploaded files, read back and verified.")
        self.stdout.write(f"SHA-256: {made.sha256}")
        for name in made.missing:
            self.stderr.write(f"File missing: {name}")
        if made.no_copy:
            raise CommandError(
                f"The archive is kept, but it has no SQLite copy: {made.no_copy} It can only be "
                "restored with PostgreSQL. No old archive was removed."
            )
        for name in made.removed:
            self.stdout.write(f"Removed the old archive {name}")
        if made.missing:
            raise CommandError(
                f"The archive is kept, but {len(made.missing)} files that the database names "
                "were already missing. No old archive was removed."
            )
        self.stdout.write("It holds personal data: keep a copy on another, encrypted disk.")
