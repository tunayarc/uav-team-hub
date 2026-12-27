"""python manage.py import_seed data/seed_state.json [--actor email]"""

from django.core.management.base import BaseCommand, CommandError

from arch.management.commands.import_model import admin_actor
from inventory.seed import InventorySeedError
from logbook.seed import LogSeedError

from ...seed import SeedFileError, apply, load


class Command(BaseCommand):
    help = "Import the prototype's ticks, extra steps, log and inventory."

    def add_arguments(self, parser):
        parser.add_argument("path", help="The seed file, e.g. data/seed_state.json")
        parser.add_argument("--actor", help="Email of the admin, needed only for extra items.")

    def handle(self, *args, path, actor=None, **options):
        try:
            result = apply(load(path), actor=admin_actor(actor))
        except FileNotFoundError:
            raise CommandError(f"No file at {path}.") from None
        except (SeedFileError, LogSeedError, InventorySeedError) as exc:
            raise CommandError(f"Nothing was imported. {exc}") from None
        self.stdout.write(f"Ticked {len(result.ticked)}; already ticked {len(result.already)}.")
        self.stdout.write(
            f"Log: added {len(result.logged)} entries; already there {len(result.log_existing)}."
        )
        self.stdout.write(
            f"Inventory: added {len(result.parts)} parts with {result.units} units; "
            f"already there {len(result.parts_existing)}."
        )
        for warning in result.warnings:
            self.stderr.write(warning)
        if result.added:
            self.stdout.write(f"Added {len(result.added)} team steps.")
        if result.unknown:
            self.stderr.write("Skipped, not in the model: " + ", ".join(result.unknown))
