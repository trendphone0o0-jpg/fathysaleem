#!/usr/bin/env python
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import DriverProfile

print("=" * 70)
print("Driver Availability Status")
print("=" * 70)

profiles = DriverProfile.objects.all().order_by('user__id')

for profile in profiles:
    status_color = "✅" if profile.is_available else "❌"
    print(f"{status_color} {profile.user.username:15} | Status: {profile.status:15} | Available: {profile.is_available}")

print("\n" + "=" * 70)
print(f"Total Drivers: {profiles.count()}")
print(f"Available: {profiles.filter(status='available').count()}")
print(f"On Journey: {profiles.filter(status='on_journey').count()}")
print("=" * 70)
