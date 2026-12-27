from django.db import migrations


def recalculate_due_odometer(apps, schema_editor):
    OilChange = apps.get_model('maintenance', 'OilChange')
    database = schema_editor.connection.alias

    for oil_change in OilChange.objects.using(database).select_related('oil_type').iterator():
        interval_km = oil_change.oil_type.change_interval_km
        if interval_km > 0:
            OilChange.objects.using(database).filter(pk=oil_change.pk).update(
                next_change_at_km=oil_change.odometer_at_change + interval_km,
            )


class Migration(migrations.Migration):

    dependencies = [
        ('maintenance', '0005_annualinspection_maintenanceexecution_and_more'),
    ]

    operations = [
        migrations.RunPython(recalculate_due_odometer, migrations.RunPython.noop),
    ]