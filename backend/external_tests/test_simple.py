#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os, sys, django, requests, json
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.journeys.models import Journey
from rest_framework.authtoken.models import Token

# Find first active journey
journey = Journey.objects.filter(status__in=['on_way', 'created']).first()
if not journey:
    print("NO_ACTIVE_JOURNEY")
    sys.exit(1)

user = journey.driver
token, _ = Token.objects.get_or_create(user=user)

# Test data
end_data = {
    'driver_status': 'available',
    'vehicle_status': 'in_garage',
    'maintenance_notes': '',
    'defect_type': '',
    'leave_end_date': None
}

# Make request
url = f'http://127.0.0.1:8000/api/journeys/{journey.id}/end/'
headers = {'Content-Type': 'application/json', 'Authorization': f'Token {token.key}'}

try:
    response = requests.post(url, json=end_data, headers=headers, timeout=10)
    print(f"STATUS:{response.status_code}")
    print(f"BODY:{json.dumps(response.json(), ensure_ascii=False)}")
except Exception as e:
    print(f"ERROR:{str(e)}")
