import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model, authenticate

User = get_user_model()

print("=== All Users ===")
for u in User.objects.all():
    print(f'{u.username}: role={u.role}, is_active={u.is_active}, is_staff={u.is_staff}, is_superuser={u.is_superuser}')

print("\n=== Authenticate Tests ===")
for creds in [('admin','admin'), ('staff','staff'), ('driver1','driver')]:
    user = authenticate(username=creds[0], password=creds[1])
    print(f'{creds[0]}/{creds[1]}: {"OK" if user else "FAIL"}')
