#!/usr/bin/env python
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User, DriverProfile

print("=" * 60)
print("Checking Driver Profiles")
print("=" * 60)

drivers = User.objects.filter(role='driver')
print(f"\nTotal Driver Users: {drivers.count()}")

for driver in drivers[:10]:
    has_profile = DriverProfile.objects.filter(user=driver).exists()
    status = "✅ HAS PROFILE" if has_profile else "❌ NO PROFILE"
    print(f"  ID: {driver.id}, Username: {driver.username:15} | {status}")

print("\n" + "=" * 60)
print("Driver Profiles in Database")
print("=" * 60)

profiles = DriverProfile.objects.all()
print(f"Total Profiles: {profiles.count()}\n")

for profile in profiles[:10]:
    print(f"  ID: {profile.id}, User: {profile.user.username:15} (ID: {profile.user.id})")
