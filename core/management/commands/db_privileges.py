"""python manage.py db_privileges [--user uavhub] [--check]"""

from django.core.management.base import BaseCommand, CommandError

from core.privileges import PrivilegeError, grant, problems


class Command(BaseCommand):
    help = (
        "Give the site's database user its rights, after every migrate and as the user who owns "
        "the tables. With --check: only report what is wrong."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--user", default="uavhub", help="The database user the site runs as (uavhub)."
        )
        parser.add_argument("--check", action="store_true", help="Change nothing.")

    def handle(self, *args, user, check, **options):
        try:
            if not check:
                self.stdout.write(f"{user} has its rights on {grant(user)} tables.")
                return
            found = problems(user)
        except PrivilegeError as error:
            raise CommandError(str(error)) from error
        for line in found:
            self.stderr.write(line)
        if found:
            raise CommandError(
                f"{len(found)} wrong. Run db_privileges without --check, as the owner."
            )
        self.stdout.write(f"{user} has exactly the rights it needs: audit events, add and read.")
