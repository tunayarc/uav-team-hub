"""python manage.py export_log <clone> [--init] [--commit] [--push] [--actor email]"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from arch.management.commands.import_model import admin_actor
from audit.actions import Action
from audit.services import record
from export import mirror
from export.audit_display import TARGET
from export.files import ExportError, build


class Command(BaseCommand):
    help = "Write the log entries chosen for the export, and the tables, into their own clone."

    def add_arguments(self, parser):
        parser.add_argument("folder", help="The top folder of the export's own git clone.")
        parser.add_argument(
            "--init", action="store_true", help="Mark a new, empty clone as the export's (once)."
        )
        parser.add_argument("--commit", action="store_true", help="Commit the exported files.")
        parser.add_argument("--push", action="store_true", help="Push after --commit.")
        parser.add_argument("--actor", help="Email of the admin running it (optional).")

    def handle(self, *args, folder, init, commit, push, actor=None, **options):
        if push and not commit:
            raise CommandError("--push needs --commit.")
        user = admin_actor(actor)
        try:
            export = build()
            folder = mirror.check(folder, init=init)
            changes = mirror.write(folder, export)
            self._report(export, changes)
            made = mirror.commit(folder, export.entries) if commit else ""
        except ExportError as error:
            raise CommandError(str(error)) from error
        failed = None
        if push:
            try:
                mirror.push(folder)
            except ExportError as error:
                failed = error
        if changes or made:
            self._audit(user, export, changes, made, pushed=push and not failed)
        self._say_what_git_did(folder, commit, made, push and not failed)
        if failed:
            raise CommandError(str(failed)) from failed

    def _report(self, export, changes) -> None:
        self.stdout.write(f"{str(changes)}." if changes else "No file changed.")
        self.stdout.write(f"Log entries in the export: {export.entries}")
        self.stdout.write(f"Left out: {export.left_out} entries without “Include in the export”.")
        for path in export.cleaned:
            self.stdout.write(f"An e-mail address was taken out of {path}")

    def _audit(self, user, export, changes, made, *, pushed) -> None:
        with transaction.atomic():
            record(
                actor=user,
                action=Action.EXPORT_RUN,
                target=TARGET,
                after={
                    "entries": export.entries,
                    "left_out": export.left_out,
                    "added": len(changes.added),
                    "changed": len(changes.changed),
                    "removed": len(changes.removed),
                    "commit": made,
                    "pushed": bool(pushed),
                },
            )

    def _say_what_git_did(self, folder, commit, made, pushed) -> None:
        if not commit:
            self.stdout.write(f"Nothing was committed. Look at it with: git -C {folder} status")
            return
        self.stdout.write(f"Committed {made[:10]}." if made else "Nothing new to commit.")
        self.stdout.write("Pushed." if pushed else "Not pushed.")
        if others := mirror.other_authors(folder):
            self.stderr.write(
                f"Warning: {others} commits in this clone carry a person's name and e-mail. "
                "They become public with the repository (docs/GOING_PUBLIC.md)."
            )
