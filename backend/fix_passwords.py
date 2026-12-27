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
User = get_user_model()

# Fix admin
admin = User.objects.get(username='admin')
admin.set_password('admin')
admin.save()
print('Admin password set:', admin.check_password('admin'))

# Fix staff
staff = User.objects.get(username='staff')
staff.set_password('staff')
staff.save()
print('Staff password set:', staff.check_password('staff'))

# Fix drivers
for driver_user in User.objects.filter(username__startswith='driver'):
    driver_user.set_password('driver')
    driver_user.save()
    print(f'{driver_user.username} password set:', driver_user.check_password('driver'))

print('\nAll passwords fixed!')
