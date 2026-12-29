"""python manage.py import_rules data/rules/2026-v7.json --actor email [--dry-run]"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from arch.management.commands.import_model import admin_actor

from ...importer import RulesFileError, import_rules, load


class Command(BaseCommand):
    help = "Import a rulebook version as a draft, or update that draft. Safe to run again."

    def add_arguments(self, parser):
        parser.add_argument("path", help="The rules file, e.g. data/rules/2026-v7.json")
        parser.add_argument("--actor", required=True, help="Email of the admin who imports.")
        parser.add_argument(
            "--dry-run", action="store_true", help="Say what would change and write nothing."
        )

    def handle(self, *args, path, actor, dry_run=False, **options):
        user = admin_actor(actor)
        if user is None:
            raise CommandError("Name the admin who imports: --actor you@example.com")
        try:
            data, sha = load(path)
            with transaction.atomic():
                result = import_rules(user, data, file_sha256=sha)
                transaction.set_rollback(dry_run)
        except OSError:
            raise CommandError(f"Cannot read a file at {path}.") from None
        except RulesFileError as error:
            raise CommandError(
                "Nothing was imported. Fix these:\n- " + "\n- ".join(error.problems)
            ) from None
        if result.nothing:
            self.stdout.write(f"{result.version}: no changes.")
            return
        if result.created:
            self.stdout.write(f"{result.version}: new draft with {len(result.added)} rules.")
        else:
            if result.updated:
                self.stdout.write(
                    "Changed the version's own fields, its score formula or the order of its rules."
                )
            for word, codes in (
                ("Added", result.added),
                ("Changed", result.changed),
                ("Removed", result.removed),
            ):
                if codes:
                    self.stdout.write(f"{word} {len(codes)}: {', '.join(codes)}")
        if dry_run:
            self.stdout.write("Dry run: nothing was written.")
        else:
            self.stdout.write(self.style.SUCCESS("Imported as a draft: no rule is checked yet."))
