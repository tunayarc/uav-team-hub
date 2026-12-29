"""The starting numbers about the other teams (docs/plans/milestone-3c.md, "Starting numbers").

All are assumptions: no measured value of another team is published (D49, D79). Admins change
them in the app. A number that exists is left alone; each quantity that gets any writes one
audit event by the system. Going back does nothing: the table goes with the migration before.
"""

from decimal import Decimal

from django.db import migrations
from django.utils import timezone

FIELD = "Judgement, no published value"
LOW = "Judgement: advice does not go below this"
STEP = "Judgement: one realistic improvement"

# quantity: (where the three fields come from, {slot: value})
VALUES = {
    "box": (
        "Judgement: cylinders of 27 x 105, 22 x 95 and 18 x 80 cm",
        {"weak": "60", "typical": "36", "strong": "20", "low": "20", "step": "5"},
    ),
    "setup": (
        "Judgement, below the 480 s limit (V7, p. 29)",
        {"weak": "240", "typical": "120", "strong": "60", "low": "60", "step": "30"},
    ),
    "mass": (
        "Judgement, around our own design target of 1700 g (R25)",
        {"weak": "2200", "typical": "1600", "strong": "1200", "low": "1200", "step": "100"},
    ),
    "payload": (
        "Judgement, within 4000 g minus the empty mass (V7, p. 34)",
        {"weak": "1200", "typical": "2000", "strong": "2400", "step": "100"},
    ),
    "time1": (
        "Judgement: about 1.1 km (V7, p. 26) at 10, 15 and 20 m/s",
        {"weak": "110", "typical": "75", "strong": "55", "low": "50", "step": "5"},
    ),
    "time2": (
        "Judgement, below the 600 s limit (V7, p. 29)",
        {"weak": "240", "typical": "160", "strong": "100", "low": "90", "step": "10"},
    ),
    "drop_4x4": (FIELD, {"weak": "3", "typical": "1", "strong": "0.3", "low": "0.3", "step": "1"}),
    "drop_2x2": (FIELD, {"weak": "3", "typical": "1", "strong": "0.3", "low": "0.3", "step": "1"}),
    "video": (FIELD, {"step": "1"}),
}


def add(apps, schema_editor):
    BaseValue = apps.get_model("score", "BaseValue")
    AuditEvent = apps.get_model("audit", "AuditEvent")
    for quantity, (source, numbers) in VALUES.items():
        added = {}
        for slot, value in numbers.items():
            text = {"low": LOW, "step": STEP}.get(slot, source)
            _, made = BaseValue.objects.get_or_create(
                quantity=quantity,
                slot=slot,
                defaults={"value": Decimal(value), "status": "assumption", "source": text},
            )
            if made:
                added[slot] = {"value": value, "status": "assumption", "source": text}
        if added:
            AuditEvent.objects.create(
                at=timezone.now(),
                actor=None,
                action="score.base_value",
                target_type="score.basevalue",
                target_id=quantity,
                before=None,
                after=added,
            )


class Migration(migrations.Migration):
    dependencies = [("score", "0001_initial"), ("audit", "0010_score_actions")]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
