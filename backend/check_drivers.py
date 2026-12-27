import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

drivers = requests.get(f'{base}/api/auth/drivers/', headers=headers).json().get('results', [])
print('Driver statuses:')
for d in drivers:
    user = d.get('user', {})
    print(f'  DriverProfile id={d["id"]}, user={user.get("username")}, status={d.get("status")}')

available = [d for d in drivers if d.get('status') == 'available']
print(f'\nAvailable count: {len(available)}')
if available:
    print(f'First available: user_id={available[0]["user"]["id"]}')
else:
    print('No available drivers!')
