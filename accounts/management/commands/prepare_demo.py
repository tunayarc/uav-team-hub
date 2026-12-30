"""python manage.py prepare_demo <folder>: used by tools/demo.ps1, on its copy only."""

from django.core.management.base import BaseCommand, CommandError

from accounts.demo import DemoError, prepare


class Command(BaseCommand):
    help = "Remove the real passwords from a demo copy and add demo accounts."

    def add_arguments(self, parser):
        parser.add_argument("folder", help="The folder tools/demo.ps1 made and marked.")

    def handle(self, *args, folder, **options):
        try:
            logins = prepare(folder)
        except DemoError as error:
            raise CommandError(str(error)) from error
        for login in logins:
            self.stdout.write(f"{login.email:<18} {login.password}")
