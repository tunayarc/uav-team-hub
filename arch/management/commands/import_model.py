"""python manage.py import_model data/model.json [--actor email]  (SPEC §4, D51)"""

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User

from ...importer import ModelFileError, apply, counts, load, warnings


def admin_actor(email: str | None):
    """The admin a command acts as; None means the system."""
    if not email:
        return None
    user = User.objects.filter(email=email.strip().lower()).first()
    if user is None or not user.is_app_admin:
        raise CommandError(f"{email} is not an active admin.")
    return user


class Command(BaseCommand):
    help = "Import the architecture model and the rail's phases and items. Safe to run again."

    def add_arguments(self, parser):
        parser.add_argument("path", help="The model file, e.g. data/model.json")
        parser.add_argument("--actor", help="Email of the admin running the import (optional).")

    def handle(self, *args, path, actor=None, **options):
        user = admin_actor(actor)
        try:
            data, sha = load(path)
            for warning in warnings(data):
                self.stderr.write(f"Warning: {warning}")
            result = apply(data, actor=user, file_sha256=sha)
        except FileNotFoundError:
            raise CommandError(f"No file at {path}.") from None
        except ModelFileError as exc:
            raise CommandError(
                "Nothing was imported. Fix these in the file:\n- " + "\n- ".join(exc.problems)
            ) from None
        if result is None:
            self.stdout.write("No changes.")
            return
        for table, changed in counts(result.summary).items():
            if isinstance(changed, dict):
                text = ", ".join(f"{n} {kind}" for kind, n in changed.items())
            else:
                text = f"{changed} changed"
            self.stdout.write(f"{table}: {text}")
        self.stdout.write(self.style.SUCCESS("Imported."))
