import requests
import json
import sys
from datetime import date

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# Reset all drivers to available first
for i in range(1,4):
    requests.patch(f'{base}/api/auth/drivers/{i}/status/', json={'status':'available'}, headers=headers)

import time
ts = int(time.time())
new_driver = {
    "username": f"driver_new_{ts}",
    "email": f"test{ts}@test.com",
    "first_name": "إختبار",
    "last_name": "سائق",
    "role": "driver",
    "phone": f"012{ts%100000000:08d}",
    "password": "Test@123456",
    "password_confirm": "Test@123456",
    "license_number": f"LIC{ts%100000}",
    "license_expiry": str(date(2026, 12, 31)),
    "hire_date": str(date(2024, 1, 1)),
    "base_salary": 3000
}

resp = requests.post(f'{base}/api/auth/register/', json=new_driver, headers=headers)
print(f'Create driver: {resp.status_code}')
print(resp.text[:500])

# List drivers after
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = resp.json().get('results', resp.json())
print(f'\nTotal drivers: {len(drivers)}')
for d in drivers:
    print(f'  ID: {d["id"]}, Username: {d["user"]["username"]}, Status: {d["status"]}')

new_found = any(d['user']['username'] == new_driver['username'] for d in drivers)
print(f'\nNew driver in list: {new_found}')
