import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Login as staff
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# Check drivers before creation
print("=== Drivers BEFORE creating new driver ===")
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = resp.json().get('results', resp.json()) if resp.ok else []
print(f'Count: {len(drivers)}')
for d in drivers:
    print(f'  ID: {d["id"]}, Username: {d["user"]["username"]}, Status: {d["status"]}')

# Create a new driver
new_driver = {
    "username": "driver_new",
    "email": "new@test.com",
    "first_name": "إختبار",
    "last_name": "سائق",
    "role": "driver",
    "phone": "0129999999",
    "password": "test123",
    "password_confirm": "test123"
}
resp = requests.post(f'{base}/api/auth/register/', json=new_driver, headers=headers)
print(f'\n=== Create driver: {resp.status_code} ===')
print(resp.text[:500])

# Check drivers after creation
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers_after = resp.json().get('results', resp.json()) if resp.ok else []
print(f'\n=== Drivers AFTER creating new driver ===')
print(f'Count: {len(drivers_after)}')
for d in drivers_after:
    print(f'  ID: {d["id"]}, Username: {d["user"]["username"]}, Status: {d["status"]}')
