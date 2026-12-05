from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Accounts"

    def ready(self):
        from audit import targets

        from .audit_display import describe_user_changes, describe_user_phrases, describe_users
        from .models import User

        targets.register(User._meta.label_lower, describe_users)
        targets.register_changes(User._meta.label_lower, describe_user_changes)
        targets.register_phrases(User._meta.label_lower, describe_user_phrases)
