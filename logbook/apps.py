from django.apps import AppConfig


class LogbookConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "logbook"
    verbose_name = "Project log"

    def ready(self):
        from . import media
        from .audit_display import register

        register()
        media.register()
