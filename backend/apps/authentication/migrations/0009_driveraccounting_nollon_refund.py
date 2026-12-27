from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('authentication', '0008_alter_driverprofile_options_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='driveraccounting',
            name='custody_refund',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name='فرق العهدة المسترد للسائق'),
        ),
        migrations.AddField(
            model_name='driveraccounting',
            name='total_nollon',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name='إجمالي النولون'),
        ),
    ]
