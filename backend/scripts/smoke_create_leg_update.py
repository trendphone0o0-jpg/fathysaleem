from apps.journeys.models import Journey, Leg
from apps.companies.models import Route
from apps.journeys.serializers import LegSerializer

journey = Journey.objects.filter(journey_number__startswith='J010').first()
if not journey:
    journey = Journey.objects.last()
print('Testing journey:', journey and journey.journey_number)
route = Route.objects.first()
if not journey or not route:
    print('Missing journey or route')
else:
    # Create or get a sub-leg (sequence_number=2)
    leg, created = Leg.objects.get_or_create(
        journey=journey,
        sequence_number=2,
        defaults={
            'leg_date': journey.start_date.date(),
            'start_date': journey.start_date,
            'from_location': route.from_location,
            'to_location': route.to_location,
            'trip_type': 'company',
            'company': route.company,
            'route': route,
            'distance_km': route.distance_km,
            'salary': route.fixed_salary,
            'nollon': route.nollon,
            'advance_amount': 0,
            'fuel_cost': 0,
            'odometer_start': 0,
            'odometer_end': 0
        }
    )
    print(('Created' if created else 'Found'), 'leg', leg.id, 'seq', leg.sequence_number)

    # Try to update a locked field via serializer
    serializer = LegSerializer(leg)
    try:
        serializer.update(leg, {'from_location': 'Hacked Location'})
        print('Update succeeded unexpectedly')
    except Exception as e:
        print('Update rejected as expected:', type(e), e)
