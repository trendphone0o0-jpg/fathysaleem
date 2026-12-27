import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import DriverProfile

# Check the latest driver
dp = DriverProfile.objects.order_by('-id').first()
if dp:
    print(f'DriverProfile ID: {dp.id}')
    print(f'User: {dp.user.username}')
    print(f'License: {dp.license_number}')
    print(f'Base salary: {dp.base_salary}')
    print(f'Hire date: {dp.hire_date}')
    print(f'Expiry: {dp.license_expiry}')
else:
    print('No driver profiles found')
