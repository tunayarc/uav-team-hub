"""The measurement types the rule checks read, and the row that `recheck` locks.

`takeoff_mass` keeps its code and gets a label that says "loaded". It is renamed only if
no entry uses it and nobody renamed it: what an existing entry meant is for the team to
say, so those are listed and left alone (D69). A code that exists is left as it is. A label
that is taken under another code is reported; `import_rules` then names the missing type.
"""

from django.db import migrations
from django.utils import timezone

TYPES = [
    ("takeoff_mass_unloaded", "Take-off mass, unloaded (Task 1)", "g"),
    ("prep_time", "Flight preparation time", "s"),
    ("task1_time", "Task 1 flight time", "s"),
    ("task2_time", "Task 2 flight time", "s"),
    ("power_cut_time", "Power switch cut-off time", "s"),
    ("max_altitude", "Highest altitude above ground", "m"),
]
OLD_LABEL = "Take-off mass"
LOADED_LABEL = "Take-off mass, loaded (heaviest payload set)"


def _audit(apps, action, kind, **payload):
    apps.get_model("audit", "AuditEvent").objects.create(
        at=timezone.now(),
        actor=None,
        action=action,
        target_type="logbook.measurementtype",
        target_id=str(kind.pk),
        **payload,
    )


def _relabel(apps, old, new):
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    kind = MeasurementType.objects.filter(code="takeoff_mass", label=old).first()
    if kind is None:
        return
    entries = sorted(set(kind.measurements.values_list("entry_id", flat=True)))
    if entries:
        print(f'\n  "{old}" is used by log entries {entries}: label left as it is.')
        return
    if MeasurementType.objects.filter(label__iexact=new).exists():
        print(f'\n  There is already a type called "{new}": label left as it is.')
        return
    kind.label = new
    kind.save(update_fields=["label"])
    _audit(apps, "measurement_type.edit", kind, before={"label": old}, after={"label": new})


def create(apps, schema_editor):
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    apps.get_model("rules", "RuleGuard").objects.get_or_create(pk=1)
    _relabel(apps, OLD_LABEL, LOADED_LABEL)
    last = MeasurementType.objects.order_by("-order").values_list("order", flat=True).first() or 0
    for order, (code, label, unit) in enumerate(TYPES, start=last + 1):
        if MeasurementType.objects.filter(code=code).exists():
            continue
        if MeasurementType.objects.filter(label__iexact=label).exists():
            print(f'\n  "{label}" exists under another code: {code} was not added.')
            continue
        kind = MeasurementType.objects.create(code=code, label=label, unit=unit, order=order)
        _audit(
            apps,
            "measurement_type.create",
            kind,
            after={"code": code, "label": label, "unit": unit},
        )


def remove(apps, schema_editor):
    """Only types that no entry and no check uses; the audit events stay (append-only)."""
    MeasurementType = apps.get_model("logbook", "MeasurementType")
    MeasurementType.objects.filter(
        code__in=[code for code, _, _ in TYPES],
        measurements__isnull=True,
        rule_checks__isnull=True,
    ).delete()
    _relabel(apps, LOADED_LABEL, OLD_LABEL)


class Migration(migrations.Migration):
    dependencies = [
        ("rules", "0001_initial"),
        ("logbook", "0003_logimage"),
        ("audit", "0008_rule_actions"),
    ]
    operations = [migrations.RunPython(create, remove)]
