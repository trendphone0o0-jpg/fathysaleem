from django.db import migrations, models


def mark_completed_legs_as_recorded(apps, schema_editor):
    Journey = apps.get_model('journeys', 'Journey')
    Leg = apps.get_model('journeys', 'Leg')
    completed_journey_ids = Journey.objects.filter(status='completed').values_list('id', flat=True)
    Leg.objects.filter(journey_id__in=completed_journey_ids).update(expenses_recorded=True)


class Migration(migrations.Migration):

    dependencies = [
        ('journeys', '0017_journey_final_expenses'),
    ]

    operations = [
        migrations.AddField(
            model_name='leg',
            name='expenses_recorded',
            field=models.BooleanField(default=False, verbose_name='تم تسجيل المصروفات'),
        ),
        migrations.RunPython(mark_completed_legs_as_recorded, migrations.RunPython.noop),
    ]
