from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('authentication', '0010_driveraccounting_total_fuel_paid_from_custody'),
    ]

    operations = [
        migrations.AddField(
            model_name='driveraccounting',
            name='correction_delta',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name='فرق تصحيح تسوية'),
        ),
        migrations.AddField(
            model_name='driveraccounting',
            name='correction_reason',
            field=models.TextField(blank=True, verbose_name='سبب التصحيح'),
        ),
    ]
