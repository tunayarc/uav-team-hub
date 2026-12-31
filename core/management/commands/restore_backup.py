"""python manage.py restore_backup <archive> --to <empty folder> [--database <empty database>]"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from core.backup import BackupError, restore


class Command(BaseCommand):
    help = (
        "Unpack a backup into an empty folder and check it. The live site is not changed. "
        "Only for archives this site made itself: a PostgreSQL archive can run SQL."
    )

    def add_arguments(self, parser):
        parser.add_argument("archive", help="The uav-hub-….zip to restore.")
        parser.add_argument("--to", required=True, help="A new or empty folder.")
        parser.add_argument(
            "--database",
            help="For an archive from PostgreSQL: the name of a new, empty database on the "
            "server of DATABASE_URL. Run it as the owner of the site's tables.",
        )

    def handle(self, *args, archive, to, database=None, **options):
        try:
            done = restore(archive, to, database)
        except BackupError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Restored the backup of {done.created_at} and checked it:")
        self.stdout.write(f"the database and {done.files} uploaded files.")
        for name in done.missing:
            self.stderr.write(f"Was already missing when the backup was made: {name}")
        if database:
            self.stdout.write("The site still uses its old data. To switch, stop it, then:")
            self.stdout.write(f"in every DATABASE_URL, put {database} as the database's name")
            self.stdout.write(f"MEDIA_ROOT={done.media.as_posix()}")
            self.stdout.write("Then, as the owner: migrate, createcachetable, db_privileges.")
            return
        if connection.vendor == "postgresql":
            self.stdout.write("Next: bring it into the site's PostgreSQL database with")
            self.stdout.write(f"python manage.py move_database --from {done.database.as_posix()}")
            self.stdout.write(f"MEDIA_ROOT={done.media.as_posix()}")
            return
        self.stdout.write("The site still uses its old data. To switch, stop it and set in .env:")
        self.stdout.write(f"DATABASE_URL=sqlite:///{done.database.as_posix()}")
        self.stdout.write(f"MEDIA_ROOT={done.media.as_posix()}")
        self.stdout.write("Then follow the steps under “Restore a backup” in README.md.")
