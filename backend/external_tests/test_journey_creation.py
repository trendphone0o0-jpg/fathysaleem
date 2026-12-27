import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.journeys.serializers import CreateJourneySerializer
from django.test import RequestFactory

factory = RequestFactory()
request = factory.post('/api/journeys/start/')
request.user = User.objects.get(username='admin')

data = {
    'driver': 3,
    'vehicle': 1,
    'branch': 1,
    'company': 1,
    'route': 1,
    'night_allowance_rate': 150,
    'advance': 0
}

serializer = CreateJourneySerializer(data=data, context={'request': request})

if serializer.is_valid():
    print("Serializer is valid!")
    try:
        journey = serializer.save()
        print(f"Journey created: {journey.id} - {journey.journey_number}")
    except Exception as e:
        print(f"Error creating journey: {e}")
        import traceback
        traceback.print_exc()
else:
    print(f"Serializer errors: {serializer.errors}")
