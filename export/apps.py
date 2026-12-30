from django.apps import AppConfig


class ExportConfig(AppConfig):
    """The one-way mirror for the paper (SPEC §10). It has no tables."""

    name = "export"

    def ready(self):
        from .audit_display import register

        register()
