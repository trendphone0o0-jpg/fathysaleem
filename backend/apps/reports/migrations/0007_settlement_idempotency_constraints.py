from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('reports', '0006_reportdefinition_reportexecution'),
    ]

    operations = [
        migrations.AddConstraint(
            model_name='entitydocument',
            constraint=models.UniqueConstraint(
                condition=~models.Q(document_number=''),
                fields=('document_number',),
                name='unique_entity_document_number',
            ),
        ),
        migrations.AddConstraint(
            model_name='notification',
            constraint=models.UniqueConstraint(
                condition=(
                    models.Q(entity_id__isnull=False)
                    & ~models.Q(entity_type='')
                ),
                fields=('user', 'notification_type', 'entity_type', 'entity_id'),
                name='unique_user_notification_entity',
            ),
        ),
    ]