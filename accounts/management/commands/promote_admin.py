"""Make an existing account a superuser admin: approved, role admin, Django
admin access, email verified. Written to the audit trail (actor: system,
unless --actor names an existing superuser).

    python manage.py promote_admin e123456@metu.edu.tr --reason "First admin"
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.services import promote_to_superuser
from accounts.validation import normalize_email_address

DEFAULT_REASON = "Promoted with the promote_admin command"


class Command(BaseCommand):
    help = "Make an existing @metu.edu.tr account a superuser admin (audited)."

    def add_arguments(self, parser):
        parser.add_argument("email", help="Email of the account to promote.")
        parser.add_argument(
            "--reason", default=DEFAULT_REASON, help="Why (stored in the audit trail)."
        )
        parser.add_argument(
            "--actor",
            metavar="EMAIL",
            help="Existing superuser to record as the actor (default: the system).",
        )

    def handle(self, *args, email, reason, actor, **options):
        actor_user = None
        if actor:
            actor_user = (
                get_user_model().objects.filter(email=normalize_email_address(actor)).first()
            )
            if actor_user is None:
                raise CommandError(f"No account with the email {actor}.")
        try:
            user = promote_to_superuser(email, reason=reason, actor=actor_user)
        except (ValidationError, PermissionDenied) as exc:
            messages = exc.messages if isinstance(exc, ValidationError) else [str(exc)]
            raise CommandError("; ".join(messages)) from exc
        self.stdout.write(
            self.style.SUCCESS(f"{user.credit} <{user.email}> is now a superuser admin.")
        )
