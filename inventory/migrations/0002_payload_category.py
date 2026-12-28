"""Adds the category "payload".

Going back fails while a part uses it: give those parts another category first.
"""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('arch', '0001_initial'),
        ('inventory', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='parttype',
            name='inventory_part_category_valid',
        ),
        migrations.AlterField(
            model_name='parttype',
            name='category',
            field=models.CharField(choices=[('fc', 'Flight controller'), ('compute', 'Companion computer'), ('sensor', 'Sensor'), ('camera', 'Camera'), ('radio', 'Radio / link'), ('motor', 'Motor'), ('esc', 'ESC'), ('prop', 'Propeller'), ('battery', 'Battery'), ('servo', 'Servo'), ('power', 'Power / PCB'), ('airframe', 'Airframe segment'), ('mech', 'Mechanism'), ('payload', 'Payload'), ('gcs', 'Ground equipment'), ('other', 'Other')], max_length=12),
        ),
        migrations.AddConstraint(
            model_name='parttype',
            constraint=models.CheckConstraint(condition=models.Q(('category__in', ['fc', 'compute', 'sensor', 'camera', 'radio', 'motor', 'esc', 'prop', 'battery', 'servo', 'power', 'airframe', 'mech', 'payload', 'gcs', 'other'])), name='inventory_part_category_valid'),
        ),
    ]
