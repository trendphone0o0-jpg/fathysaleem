from django.db import migrations


def backfill_signed_amounts(apps, schema_editor):
    CustodyTransaction = apps.get_model('branches', 'CustodyTransaction')
    for transaction in CustodyTransaction.objects.all().iterator():
        amount = abs(transaction.amount)
        signed_amount = -amount if transaction.transaction_type == 'deduct' else amount
        CustodyTransaction.objects.filter(pk=transaction.pk).update(signed_amount=signed_amount)


class Migration(migrations.Migration):

    dependencies = [
        ('branches', '0005_custodytransaction_driver_custodytransaction_journey_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_signed_amounts, migrations.RunPython.noop),
    ]