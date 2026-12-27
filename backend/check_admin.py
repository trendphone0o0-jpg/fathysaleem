import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

# Check all users
print("=== All Users ===")
for user in User.objects.all():
    print(f'ID: {user.id}, Username: {user.username}, Role: {user.role}, Active: {user.is_active}')
    
# Specifically check admin
admin = User.objects.filter(username='admin').first()
if admin:
    print(f'\nAdmin user found: ID={admin.id}, role={admin.role}, active={admin.is_active}')
    # Check password
    print(f'Password check: {admin.check_password("admin")}')
else:
    print('\nAdmin user NOT found!')
