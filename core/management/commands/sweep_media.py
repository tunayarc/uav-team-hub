"""python manage.py sweep_media [--delete] [--actor email]"""

from django.core.management.base import BaseCommand

from arch.management.commands.import_model import admin_actor
from core.media import delete_orphans, sweep


class Command(BaseCommand):
    help = "List stored files that no row names, and rows whose file is missing."

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true", help="Remove the orphan files.")
        parser.add_argument("--actor", help="Email of the admin running it (optional).")
        parser.add_argument(
            "--min-age-minutes",
            type=int,
            default=60,
            help="Leave younger files alone: they may belong to an upload that is running.",
        )

    def handle(self, *args, delete, actor=None, min_age_minutes, **options):
        user = admin_actor(actor)
        found = sweep(max(min_age_minutes, 0) * 60)
        for path in found.orphans:
            self.stdout.write(f"No row names {path}")
        for path in found.missing:
            self.stderr.write(f"File missing: {path}")
        if delete:
            delete_orphans(found.orphans, actor=user)
            self.stdout.write(f"Removed {len(found.orphans)} files.")
        else:
            self.stdout.write(
                f"{len(found.orphans)} orphan files, {len(found.missing)} missing. "
                "Nothing was changed (--delete removes the orphans)."
            )
