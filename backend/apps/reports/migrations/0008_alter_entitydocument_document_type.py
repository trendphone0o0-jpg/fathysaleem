from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('reports', '0007_settlement_idempotency_constraints'),
    ]

    operations = [
        migrations.AlterField(
            model_name='entitydocument',
            name='document_type',
            field=models.CharField(
                choices=[
                    ('license', 'ترخيص'),
                    ('insurance', 'تأمين'),
                    ('inspection', 'فحص'),
                    ('contract', 'عقد'),
                    ('invoice', 'فاتورة'),
                    ('receipt', 'إيصال'),
                    ('photo', 'صورة'),
                    ('other', 'أخرى'),
                ],
                default='other',
                max_length=30,
            ),
        ),
    ]