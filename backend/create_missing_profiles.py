#!/usr/bin/env python
import os
import django
from datetime import date, timedelta
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User, DriverProfile

print("=" * 60)
print("Creating Missing Driver Profiles")
print("=" * 60)

drivers = User.objects.filter(role='driver')
created_count = 0
today = date.today()
expiry_date = today + timedelta(days=365)

for driver in drivers:
    profile, created = DriverProfile.objects.get_or_create(
        user=driver,
        defaults={
            'license_number': f'DL-{driver.id:03d}',
            'license_expiry': expiry_date,
            'hire_date': today,
            'status': 'available',
            'base_salary': 0
        }
    )
    
    if created:
        print(f"✅ Created profile for: {driver.username} (ID: {driver.id})")
        created_count += 1
    else:
        print(f"✔️  Profile exists: {driver.username} (ID: {driver.id})")

print("\n" + "=" * 60)
print(f"Created {created_count} new profiles")
print(f"Total profiles now: {DriverProfile.objects.count()}")
print("=" * 60)
