"""python manage.py restore_backup <archive> --to <empty folder>"""

from django.core.management.base import BaseCommand, CommandError

from core.backup import BackupError, restore


class Command(BaseCommand):
    help = "Unpack a backup into an empty folder and check it. The live site is not changed."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="The uav-hub-….zip to restore.")
        parser.add_argument("--to", required=True, help="A new or empty folder.")

    def handle(self, *args, archive, to, **options):
        try:
            done = restore(archive, to)
        except BackupError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Restored the backup of {done.created_at} and checked it:")
        self.stdout.write(f"the database and {done.files} uploaded files.")
        for name in done.missing:
            self.stderr.write(f"Was already missing when the backup was made: {name}")
        self.stdout.write("The site still uses its old data. To switch, stop it and set in .env:")
        self.stdout.write(f"DATABASE_URL=sqlite:///{done.database.as_posix()}")
        self.stdout.write(f"MEDIA_ROOT={done.media.as_posix()}")
        self.stdout.write("Then follow the steps under “Restore a backup” in README.md.")
