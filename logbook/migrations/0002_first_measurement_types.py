"""The six measurement types of SPEC §10e, and the one row of the verified rule (D47).

Created here, in a migration of their own, on the historical models. Each type is also
recorded in the audit trail as made by the system, so the registry's history starts
complete.
"""

from django.db import migrations
from django.utils import timezone

TYPES = [
    ("setup_time", "Setup time", "s"),
    ("failsafe_reaction", "Failsafe reaction time", "s"),
    ("lap_time", "Lap time", "s"),
    ("drop_error_2x2", "Drop error on the 2×2 target", "m"),
    ("drop_error_4x4", "Drop error on the 4×4 target", "m"),
    ("takeoff_mass", "Take-off mass", "g"),
]


def create(apps, schema_editor):
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    TestRules = apps.get_model("logbook", "TestRules")
    AuditEvent = apps.get_model("audit", "AuditEvent")
    now = timezone.now()
    for order, (code, label, unit) in enumerate(TYPES, start=1):
        kind, made = MeasurementType.objects.get_or_create(
            code=code, defaults={"label": label, "unit": unit, "order": order}
        )
        if made:
            AuditEvent.objects.create(
                at=now,
                actor=None,
                action="measurement_type.create",
                target_type="logbook.measurementtype",
                target_id=str(kind.pk),
                after={"code": code, "label": label, "unit": unit},
            )
    TestRules.objects.get_or_create(pk=1, defaults={"verified_streak": 3})


def remove(apps, schema_editor):
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    TestRules = apps.get_model("logbook", "TestRules")
    TestRules.objects.filter(pk=1).delete()
    # Only a type nothing refers to can go; the audit events stay (append-only).
    MeasurementType.objects.filter(
        code__in=[c for c, _, _ in TYPES], measurements__isnull=True
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("logbook", "0001_initial"), ("audit", "0005_add_log_actions")]
    operations = [migrations.RunPython(create, remove)]
