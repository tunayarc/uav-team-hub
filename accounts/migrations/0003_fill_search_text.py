"""Fill the new search_text column for accounts that existed before it (D33).

Only adds derived data: names and emails are not changed, so it is not audited.
"""

from django.db import migrations


def fill(apps, schema_editor):
    from accounts.models import person_search_text

    User = apps.get_model("accounts", "User")
    for user in User.objects.all().only(
        "pk", "first_name", "last_name", "email", "department", "subteam"
    ):
        user.search_text = person_search_text(
            user.first_name, user.last_name, user.email, user.department, user.subteam
        )
        user.save(update_fields=["search_text"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_theme_and_search_text"),
    ]

    operations = [
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
