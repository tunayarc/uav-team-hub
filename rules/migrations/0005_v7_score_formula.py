"""Give 2026 V7 its score formula (V7, p. 62; docs/plans/milestone-3c.md, Q3; D82).

The import refuses an active version, so a V7 imported before the formula existed gets it here:
every live version made from this very PDF that has none, whatever its status, with one audit
event each. A version from another PDF is only named: its formula is not ours to guess.
"""

from decimal import Decimal

from django.db import migrations
from django.utils import timezone

V7_PDF = "8fae1724091aa55bb0b2a71f490e0269c989643195e72f0427ebaa66ad479eb7"
NAMES = {"structure": "fixed_wing_2026", "page": 62}
NUMBERS = {
    "video_max": "10",
    "task1_box": "6",
    "task1_setup": "6",
    "task1_mass": "6",
    "task1_time": "12",
    "task2_box": "4",
    "task2_setup": "4",
    "task2_mass": "4",
    "task2_payload": "20",
    "task2_drop_4x4": "10",
    "task2_drop_2x2": "20",
    "task2_time": "8",
    "manual_factor": "0.7",
    "pole_penalty": "10",
    "conduct_penalty_max": "5",
}


def _columns():
    return {**NAMES, **{name: Decimal(value) for name, value in NUMBERS.items()}}


def add(apps, schema_editor):
    ScoreFormula = apps.get_model("rules", "ScoreFormula")
    AuditEvent = apps.get_model("audit", "AuditEvent")
    versions = apps.get_model("rules", "RulebookVersion").objects.filter(
        deleted_at__isnull=True, score_formula__isnull=True
    )
    for version in versions.order_by("pk"):
        if version.source_sha256 != V7_PDF:
            print(f"\n  {version.year} {version.revision} has no score formula: another PDF.")
            continue
        ScoreFormula.objects.create(version=version, **_columns())
        AuditEvent.objects.create(
            at=timezone.now(),
            actor=None,
            action="rulebook.update",
            target_type="rules.rulebookversion",
            target_id=str(version.pk),
            before={"score": None},
            after={"score": {**NAMES, **NUMBERS}},
        )


def remove(apps, schema_editor):
    """Only formulas with exactly these numbers; the audit events stay (append-only)."""
    ScoreFormula = apps.get_model("rules", "ScoreFormula")
    ScoreFormula.objects.filter(version__source_sha256=V7_PDF, **_columns()).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("rules", "0004_score_formula"),
        ("audit", "0009_rulebook_update_action"),
    ]
    operations = [migrations.RunPython(add, remove)]
