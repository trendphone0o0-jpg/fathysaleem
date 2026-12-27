import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

# Login to get token
resp = requests.post('http://127.0.0.1:8000/api/auth/login/',
                     json={'username':'admin','password':'admin'})
token = resp.json()['token']
headers = {'Authorization': f'Token {token}'}

# Call getProfile
resp = requests.get('http://127.0.0.1:8000/api/auth/profile/', headers=headers)
print(f'Profile status: {resp.status_code}')
print(f'Response: {resp.text[:500]}')
