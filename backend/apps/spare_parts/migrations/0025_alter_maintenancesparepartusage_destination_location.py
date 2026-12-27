from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('spare_parts', '0024_materialrequestitem_part_units'),
    ]

    operations = [
        migrations.AlterField(
            model_name='maintenancesparepartusage',
            name='destination_location',
            field=models.CharField(blank=True, choices=[('warehouse', 'مخزن'), ('vehicle', 'سيارة'), ('trailer', 'مقطورة')], default='warehouse', max_length=30),
        ),
    ]
