#!/usr/bin/env python
"""
Test script to verify journey creation with fixed int conversion
"""
import os
import sys
import django
import json

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
django.setup()

from apps.journeys.models import Journey
from apps.authentication.models import DriverProfile, User as DjangoUser
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

# Create test user
print("Creating test user...")
try:
    test_user = DjangoUser.objects.get(username='testadmin')
except:
    test_user = DjangoUser.objects.create_superuser(
        username='testadmin',
        email='admin@example.com',
        password='testpass123',
        first_name='Test',
        last_name='Admin'
    )
    Token.objects.get_or_create(user=test_user)

print(f"Test user: {test_user.username}")

# Get first available driver
print("\nGetting first available driver...")
driver = DriverProfile.objects.filter(status='available').first()
if not driver:
    print("❌ No available drivers found!")
    # List all drivers
    all_drivers = DriverProfile.objects.all()
    print("Available drivers:")
    for d in all_drivers:
        print(f"  {d.user.username}: {d.status}")
    sys.exit(1)
print(f"✓ Driver: {driver.user.get_full_name()} (User ID: {driver.user.id}, Status: {driver.status})")

# Get first available vehicle
print("Getting first available vehicle...")
vehicle = Vehicle.objects.first()
if not vehicle:
    print("❌ No vehicles found!")
    sys.exit(1)
print(f"✓ Vehicle: {vehicle.plate_number} (ID: {vehicle.id})")

# Get first branch
print("Getting first branch...")
branch = Branch.objects.first()
if not branch:
    print("❌ No branches found!")
    sys.exit(1)
print(f"✓ Branch: {branch.name} (ID: {branch.id})")

# Get first company
print("Getting first company...")
company = Company.objects.first()
if not company:
    print("❌ No companies found!")
    sys.exit(1)
print(f"✓ Company: {company.name} (ID: {company.id})")

# Get first route
print("Getting first route...")
route = Route.objects.first()
if not route:
    print("❌ No routes found!")
    sys.exit(1)
print(f"✓ Route: {route.from_location} → {route.to_location} (ID: {route.id})")

# Prepare test data with INTEGER values
print("\n" + "="*50)
print("Test Data (with INTEGER values):")
print("="*50)

test_data = {
    "driver": driver.user.id,  # INTEGER - User ID, not DriverProfile ID
    "vehicle": vehicle.id,  # INTEGER
    "branch": branch.id,  # INTEGER
    "company": company.id,  # INTEGER
    "route": route.id,  # INTEGER
    "night_allowance_rate": 50.00,
    "advance": 200.00
}

print(json.dumps(test_data, indent=2))
print(f"\nData types:")
for key, value in test_data.items():
    print(f"  {key}: {type(value).__name__} = {value}")

# Test with API client
print("\n" + "="*50)
print("Testing API Endpoint:")
print("="*50)

client = APIClient()
client.force_authenticate(user=test_user)

# Make the request
response = client.post('/api/journeys/start/', test_data, format='json')

print(f"Status Code: {response.status_code}")
print(f"Response:")
print(json.dumps(response.data, indent=2, default=str))

if response.status_code == 201:
    print("\n✅ SUCCESS - Journey created successfully!")
    journey_id = response.data['id']
    journey = Journey.objects.get(id=journey_id)
    print(f"  Journey Number: {journey.journey_number}")
    print(f"  Driver: {journey.driver.get_full_name()}")
    print(f"  Vehicle: {journey.vehicle.plate_number}")
    print(f"  Status: {journey.status}")
else:
    print("\n❌ FAILED - Journey creation failed!")
    if isinstance(response.data, dict):
        for key, value in response.data.items():
            print(f"  {key}: {value}")

