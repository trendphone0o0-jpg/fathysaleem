import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# First reset driver statuses to available
for i in range(1, 4):
    requests.patch(f'{base}/api/auth/drivers/{i}/status/', 
                   json={'status': 'available'}, headers=headers)

# Check current drivers
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers_before = resp.json().get('results', resp.json())
print(f'Drivers before: {len(drivers_before)}')
for d in drivers_before:
    print(f'  {d["id"]}: {d["user"]["username"]} - {d["status"]}')

# Create a new driver (password must be >= 8 chars)
new_driver = {
    "username": "testdriver",
    "email": "test@test.com",
    "first_name": "أختبار",
    "last_name": "سائق",
    "role": "driver",
    "phone": "0128888888",
    "password": "Test@123456",
    "password_confirm": "Test@123456"
}
resp = requests.post(f'{base}/api/auth/register/', json=new_driver, headers=headers)
print(f'\nCreate driver: {resp.status_code}')
print(resp.text[:300])

# Check drivers after
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers_after = resp.json().get('results', resp.json())
print(f'\nDrivers after: {len(drivers_after)}')
for d in drivers_after:
    print(f'  {d["id"]}: {d["user"]["username"]} - {d["status"]}')

# Also check the frontend format
if drivers_after:
    print(f'\nLast driver object (frontend expects this):')
    import json
    last = drivers_after[-1]
    print(json.dumps({
        'id': last['id'],
        'user': {'id': last['user']['id'], 'username': last['user']['username']},
        'status': last['status'],
        'driver_profile': last  # full object
    }, ensure_ascii=False, indent=2))
