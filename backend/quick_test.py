import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

resp = requests.post('http://127.0.0.1:8000/api/auth/login/', 
                     json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

resp = requests.get('http://127.0.0.1:8000/api/companies/', headers=headers)
print(f'Companies status: {resp.status_code}')
if resp.ok:
    data = resp.json()
    print(f'Count: {len(data.get("results", data))}')
else:
    print(f'Error: {resp.text[:300]}')
