"""Seed the calendar with the competition's 2027 stages, estimated (D32).

The dates are the 2026 official calendar shifted by one year, marked Estimated
until an admin marks each one Official. Each row gets a `deadline.create` audit
event with no actor (the system). Admins change everything else on the Calendar
page; this migration only fills the new, empty table.
"""

from datetime import date

from django.db import migrations
from django.utils import timezone

NOTE = "Estimated: the 2026 date shifted by one year."
REASON = "Seeded from the 2026 official calendar, shifted by one year."

STAGES = [
    ("Application deadline", date(2027, 2, 28), None, NOTE),
    ("Project Presentation Report (PSR) submission", date(2027, 3, 9), date(2027, 3, 16), NOTE),
    ("PSR results", date(2027, 4, 13), date(2027, 4, 17), NOTE),
    ("Commitment and consent forms", date(2027, 4, 21), date(2027, 5, 8), NOTE),
    ("Withdrawal and member change deadline", date(2027, 6, 5), None, NOTE),
    ("Preparation and Mission Video submission", date(2027, 7, 13), date(2027, 7, 17), NOTE),
    ("Video results (finalists)", date(2027, 8, 10), date(2027, 8, 14), NOTE),
    (
        "Competition week",
        date(2027, 9, 8),
        date(2027, 9, 13),
        NOTE + " Held at Malatya Tulga Airport in 2026.",
    ),
]


def seed(apps, schema_editor):
    Deadline = apps.get_model("deadlines", "Deadline")
    AuditEvent = apps.get_model("audit", "AuditEvent")
    if Deadline.objects.exists():
        return
    now = timezone.now()
    for order, (name, start, end, note) in enumerate(STAGES):
        deadline = Deadline.objects.create(
            name=name,
            kind="official",
            start_date=start,
            end_date=end,
            status="estimated",
            note=note,
            order=order,
        )
        AuditEvent.objects.create(
            at=now,
            actor=None,
            action="deadline.create",
            target_type="deadlines.deadline",
            target_id=str(deadline.pk),
            before=None,
            after={
                "name": name,
                "kind": "official",
                "start_date": start.isoformat(),
                "end_date": end.isoformat() if end else None,
                "status": "estimated",
                "note": note,
                "order": order,
            },
            reason=REASON,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("deadlines", "0001_initial"),
        ("audit", "0003_alter_auditevent_action"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
