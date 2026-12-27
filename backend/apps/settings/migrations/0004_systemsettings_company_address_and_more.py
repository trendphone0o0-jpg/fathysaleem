from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('settings', '0003_oiltype_description_oiltopup'),
    ]

    operations = [
        migrations.AddField(
            model_name='systemsettings',
            name='company_address',
            field=models.CharField(blank=True, default='', max_length=300, verbose_name='عنوان الشركة'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='company_name',
            field=models.CharField(default='فتحي سليم للنقل والتجارة', max_length=200, verbose_name='اسم الشركة'),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='company_phone',
            field=models.CharField(blank=True, default='', max_length=50, verbose_name='تليفون الشركة'),
        ),
    ]
