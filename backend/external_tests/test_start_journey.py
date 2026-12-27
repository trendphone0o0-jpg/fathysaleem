#!/usr/bin/env python
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from rest_framework.test import APIRequestFactory
from rest_framework.test import force_authenticate
from django.contrib.auth import get_user_model
from apps.journeys.views import start_journey
from apps.vehicles.models import Vehicle
from apps.drivers.models import Driver, DriverProfile
from apps.companies.models import Company, Route
import json

User = get_user_model()

# Get test data
try:
    driver = Driver.objects.first()
    vehicle = Vehicle.objects.first()
    company = Company.objects.first()
    route = Route.objects.filter(company=company).first()
    user = User.objects.filter(is_staff=True).first()
    
    print(f"Driver: {driver}")
    print(f"Vehicle: {vehicle}")
    print(f"Company: {company}")
    print(f"Route: {route}")
    print(f"User: {user}")
    
    # Prepare test data
    data = {
        'driver': driver.id if driver else None,
        'vehicle': vehicle.id if vehicle else None,
        'company': company.id if company else None,
        'route': route.id if route else None,
        'branch': 1,
        'notes': 'test'
    }
    
    print(f"\nTest data: {data}")
    
    # Create request
    factory = APIRequestFactory()
    request = factory.post('/journeys/start/', data, format='json')
    force_authenticate(request, user=user)
    
    # Call view
    response = start_journey(request)
    print(f"\nResponse status: {response.status_code}")
    print(f"Response data: {response.data}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
