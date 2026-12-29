"""The storage box is measured, not typed in on the Score page (Q2, D80): its outermost
diameter and length, logged at a setup test. A code that exists is left as it is; a label that
is taken under another code is reported."""

from django.db import migrations
from django.utils import timezone

TYPES = [
    ("box_diameter", "Storage box diameter, outermost", "mm"),
    ("box_length", "Storage box length, outermost", "mm"),
]


def create(apps, schema_editor):
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    last = MeasurementType.objects.order_by("-order").values_list("order", flat=True).first() or 0
    for order, (code, label, unit) in enumerate(TYPES, start=last + 1):
        if MeasurementType.objects.filter(code=code).exists():
            continue
        if MeasurementType.objects.filter(label__iexact=label).exists():
            print(f'\n  "{label}" exists under another code: {code} was not added.')
            continue
        kind = MeasurementType.objects.create(code=code, label=label, unit=unit, order=order)
        apps.get_model("audit", "AuditEvent").objects.create(
            at=timezone.now(),
            actor=None,
            action="measurement_type.create",
            target_type="logbook.measurementtype",
            target_id=str(kind.pk),
            after={"code": code, "label": label, "unit": unit},
        )


def remove(apps, schema_editor):
    """Only types that no entry and no check uses; the audit events stay (append-only)."""
    apps.get_model("logbook", "MeasurementType").objects.filter(
        code__in=[code for code, _, _ in TYPES],
        measurements__isnull=True,
        rule_checks__isnull=True,
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("score", "0002_starting_base_values"),
        ("logbook", "0003_logimage"),
        # The first types and their order, and the checks that may read a type.
        ("rules", "0005_v7_score_formula"),
        ("audit", "0010_score_actions"),
    ]
    operations = [migrations.RunPython(create, remove)]
