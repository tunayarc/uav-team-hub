"""Django's createsuperuser, asking again when the email is not @metu.edu.tr,
and listing the department codes in the prompt.

The rule itself is enforced in accounts.services.create_superuser, so it also
holds with --noinput; this only makes the interactive prompt friendlier.
"""

from django.contrib.auth.management.commands.createsuperuser import Command as BaseCommand
from django.core.exceptions import ValidationError

from accounts.validation import validate_team_email


class Command(BaseCommand):
    help = "Create an approved admin superuser with an @metu.edu.tr email address."

    def get_input_data(self, field, message, default=None):
        if field.name == "department":
            codes = ", ".join(f"{code} = {label}" for code, label in field.choices)
            message = f"Department ({codes}): "
        value = super().get_input_data(field, message, default)
        if value is not None and field.name == self.UserModel.USERNAME_FIELD:
            try:
                value = validate_team_email(value)
            except ValidationError as exc:
                self.stderr.write("Error: " + "; ".join(exc.messages))
                return None
        return value
