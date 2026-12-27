# Generated migration to remove night_allowance_rate field from Journey model
# This field is now retrieved from SystemSettings (Alert Center) as a read-only property

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('journeys', '0004_fix_leg_date_default'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='journey',
            name='night_allowance_rate',
        ),
    ]
