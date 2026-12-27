import requests
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Test admin login
print("=== Testing admin/admin ===")
resp = requests.post(f'{base}/api/auth/login/', 
                    json={'username': 'admin', 'password': 'admin'})
print(f'Status: {resp.status_code}')
print(f'Response: {resp.text[:500]}')

# Also test with staff
print("\n=== Testing staff/staff ===")
resp = requests.post(f'{base}/api/auth/login/', 
                    json={'username': 'staff', 'password': 'staff'})
print(f'Status: {resp.status_code}')
print(f'Response: {resp.text[:300]}')
