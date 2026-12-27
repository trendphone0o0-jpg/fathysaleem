import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# Create a new driver with unique username
import time
ts = int(time.time())
new_driver = {
    "username": f"driver_{ts}",
    "email": f"test{ts}@test.com",
    "first_name": "إختبار",
    "last_name": "سائق",
    "role": "driver",
    "phone": f"012{ts%100000000:08d}",
    "password": "Test@123456",
    "password_confirm": "Test@123456"
}
resp = requests.post(f'{base}/api/auth/register/', json=new_driver, headers=headers)
print(f'Create driver: {resp.status_code}')
print(resp.text[:500])

# Get drivers list
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = resp.json().get('results', resp.json())
print(f'\nTotal drivers after creation: {len(drivers)}')
for d in drivers:
    print(f'  ID: {d["id"]}, Username: {d["user"]["username"]}, Status: {d["status"]}')

# Verify the new one is in the list
new_found = any(d['user']['username'] == new_driver['username'] for d in drivers)
print(f'\nNew driver "{new_driver["username"]}" in list: {new_found}')
