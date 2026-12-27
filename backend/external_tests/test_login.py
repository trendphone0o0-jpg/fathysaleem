import requests
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Test all default credentials from README
credentials = [
    ('admin', 'admin'),
    ('staff', 'staff'),
    ('driver1', 'driver'),
    ('driver2', 'driver'),
    ('driver3', 'driver'),
]

for username, password in credentials:
    resp = requests.post(f'{base}/api/auth/login/', 
                        json={'username': username, 'password': password})
    print(f'{username}/{password}: {resp.status_code}')
    if not resp.ok:
        print(f'  Error: {resp.text[:200]}')
    else:
        data = resp.json()
        token = data.get('token', 'N/A')
        user = data.get('user', {})
        print(f'  Token: {token[:20]}..., Role: {user.get("role")}')
