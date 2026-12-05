from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Accounts"

    def ready(self):
        from django.urls import reverse

        from audit import targets

        from .models import User

        def describe_users(ids, viewer):
            users = User.objects.in_bulk([int(i) for i in ids if i.isdigit()])
            link = getattr(viewer, "is_app_admin", False)
            return {
                str(pk): targets.Target(
                    user.credit or user.email,
                    f"{reverse('team')}#user-{pk}" if link else None,
                )
                for pk, user in users.items()
            }

        targets.register(User._meta.label_lower, describe_users)
