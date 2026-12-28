"""python manage.py check_rules: run every rule check again (after a restore, or nightly)."""

from django.core.management.base import BaseCommand

from ... import checks
from ...models import CheckState
from ...services import active_version, recheck_all


class Command(BaseCommand):
    help = "Run every check of the active rulebook version again and say what changed."

    def handle(self, *args, **options):
        version = active_version()
        if version is None:
            self.stdout.write("No rulebook version is active: nothing to check.")
            return

        def found():
            states = CheckState.objects.filter(check_row__rule__version=version)
            return {s.check_row_id: (s.status, s.reason, s.value) for s in states}

        before = found()
        result = recheck_all()
        after = found()
        changed = sum(after[pk] != before.get(pk) for pk in after)
        self.stdout.write(f"{version}: {result.checked} checks, {changed} with a new result.")
        for word, alerts in (("Raised", result.raised), ("Cleared", result.cleared)):
            for alert in alerts:
                check = alert.check_row
                self.stdout.write(f"{word}: {check.rule.code} ({checks.subject(check)})")
        for check in result.failed:
            self.stderr.write(
                f"Could not run: {check.rule.code} ({checks.subject(check)}). See the server log."
            )
