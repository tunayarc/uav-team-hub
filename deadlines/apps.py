from django.apps import AppConfig


class DeadlinesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "deadlines"
    verbose_name = "Calendar"

    def ready(self):
        from audit import targets

        from .audit_display import (
            describe_deadline_changes,
            describe_deadline_phrases,
            describe_deadlines,
        )
        from .models import Deadline

        targets.register(Deadline._meta.label_lower, describe_deadlines)
        targets.register_changes(Deadline._meta.label_lower, describe_deadline_changes)
        targets.register_phrases(Deadline._meta.label_lower, describe_deadline_phrases)
