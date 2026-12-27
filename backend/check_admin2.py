import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()
admin = User.objects.get(username='admin')
print(f'Admin user:')
print(f'  is_active: {admin.is_active}')
print(f'  is_staff: {admin.is_staff}')
print(f'  is_superuser: {admin.is_superuser}')
print(f'  role: {admin.role}')

# Check if user can authenticate
from django.contrib.auth import authenticate
user = authenticate(username='admin', password='admin')
print(f'\nAuthenticate: {"Success" if user else "Failed"}')
if user:
    print(f'  User: {user.username}, is_staff: {user.is_staff}')
