from django.db import migrations, models
from django.db.models import DecimalField, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce


def refresh_cached_fuel_totals(apps, schema_editor):
    Journey = apps.get_model('journeys', 'Journey')
    FuelTransaction = apps.get_model('journeys', 'FuelTransaction')
    Leg = apps.get_model('journeys', 'Leg')
    database = schema_editor.connection.alias

    transactions = FuelTransaction.objects.using(database).filter(
        journey_id=OuterRef('pk')
    ).values('journey_id').annotate(total=Sum('total')).values('total')
    leg_fuel = Leg.objects.using(database).filter(
        journey_id=OuterRef('pk')
    ).values('journey_id').annotate(total=Sum('fuel_cost')).values('total')
    Journey.objects.using(database).update(
        total_fuel_cost=Coalesce(
            Subquery(transactions),
            Subquery(leg_fuel),
            Value(0),
            output_field=DecimalField(max_digits=10, decimal_places=2),
        )
    )


class Migration(migrations.Migration):

    dependencies = [
        ('journeys', '0019_alter_journey_options_alter_leg_options_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='leg',
            name='scale_expenses',
            field=models.DecimalField(
                decimal_places=2,
                default=0,
                max_digits=8,
                verbose_name='مصاريف الميزان',
            ),
        ),
        migrations.RunPython(refresh_cached_fuel_totals, migrations.RunPython.noop),
    ]
