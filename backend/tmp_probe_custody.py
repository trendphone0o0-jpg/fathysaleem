import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
u = User.objects.filter(username='admin').first() or User.objects.create_user(username='admin', password='adminpass', role='manager')
c = Client()
c.force_login(u)

for path in ['/api/branches/', '/api/branches/summary/', '/api/branches/1/statistics/', '/api/branches/1/transactions/']:
    resp = c.get(path)
    print('PATH', path)
    print('STATUS', resp.status_code)
    print(resp.content.decode()[:2000])
    print('---')
