#!/usr/bin/env python
import os
import sys
import django
import datetime

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User, DriverProfile

# Get all users with 'driver' in username
drivers = User.objects.filter(username__icontains='driver')

print(f"Total users with 'driver' in username: {drivers.count()}")
print()

for driver in drivers:
    print(f"Driver: {driver.username} (ID: {driver.id})")
    try:
        profile = driver.driver_profile
        print(f"  - Has DriverProfile: Yes (Status: {profile.status})")
    except:
        print(f"  - Has DriverProfile: NO - THIS IS THE PROBLEM")
    print()

# Create missing DriverProfiles
print("\nCreating missing DriverProfiles...")
for driver in drivers:
    profile, created = DriverProfile.objects.get_or_create(
        user=driver,
        defaults={
            'license_number': f'DL-{driver.id}',
            'license_expiry': datetime.date.today() + datetime.timedelta(days=365),
            'hire_date': datetime.date.today() - datetime.timedelta(days=365),
            'base_salary': 5000,
            'status': 'available'
        }
    )
    if created:
        print(f"  ✓ Created profile for {driver.username}")
    else:
        print(f"  ✓ Profile already exists for {driver.username}")

print("\nDone!")
