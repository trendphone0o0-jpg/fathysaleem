#!/usr/bin/env python
import os
import sys
import django

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.authentication.models import DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.companies.models import Company, Route

User = get_user_model()

def test_data():
    print("Testing database data...")
    
    # Test users
    print(f"\nUsers: {User.objects.count()}")
    for user in User.objects.all():
        print(f"  - {user.username} ({user.role})")
    
    # Test drivers
    print(f"\nDrivers: {DriverProfile.objects.count()}")
    for driver in DriverProfile.objects.all():
        print(f"  - {driver.user.username} ({driver.status})")
    
    # Test branches
    print(f"\nBranches: {Branch.objects.count()}")
    for branch in Branch.objects.all():
        print(f"  - {branch.name} ({branch.code})")
    
    # Test vehicles
    print(f"\nVehicles: {Vehicle.objects.count()}")
    for vehicle in Vehicle.objects.all():
        print(f"  - {vehicle.plate_number} ({vehicle.status})")
    
    # Test companies
    print(f"\nCompanies: {Company.objects.count()}")
    for company in Company.objects.all():
        print(f"  - {company.name}")
    
    # Test routes
    print(f"\nRoutes: {Route.objects.count()}")
    for route in Route.objects.all():
        print(f"  - {route.company.name}: {route.from_location} -> {route.to_location}")

if __name__ == '__main__':
    test_data()
