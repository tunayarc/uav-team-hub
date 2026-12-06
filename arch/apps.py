from django.apps import AppConfig


class ArchConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "arch"
    verbose_name = "Architecture model"

    def ready(self):
        from .audit_display import register

        register()
