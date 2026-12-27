import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

# Login as staff
resp = requests.post('http://127.0.0.1:8000/api/auth/login/', 
                     json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# Test companies endpoint
print("=== Testing /api/companies/ ===")
resp = requests.get('http://127.0.0.1:8000/api/companies/', headers=headers)
print(f'Status: {resp.status_code}')
if resp.ok:
    data = resp.json()
    count = len(data.get('results', data)) if isinstance(data, dict) else len(data)
    print(f'Success! Companies count: {count}')
    if data.get('results'):
        print(f'First company: {data["results"][0]["name"]}')
else:
    print(f'Error: {resp.text[:500]}')

# Also check via frontend proxy
print("\n=== Testing via frontend proxy (localhost:3000) ===")
resp2 = requests.get('http://localhost:3000/api/companies/', headers=headers)
print(f'Status: {resp2.status_code}')
if not resp2.ok:
    print(f'Error: {resp2.text[:500]}')
