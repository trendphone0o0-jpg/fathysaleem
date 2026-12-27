import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

# Simulate exactly what the frontend sends
base = 'http://127.0.0.1:8000'

# Login as staff first
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# The data from Drivers.js form (all fields)
driver_data = {
    "username": "testdriver_new",
    "email": "testnew@test.com",
    "first_name": "أختبار",
    "last_name": "سائق جديد",
    "role": "driver",
    "phone": "01299999999",
    "password": "Test@123456",
    "password_confirm": "Test@123456",
    "license_number": "LIC99999",
    "license_expiry": "2026-12-31",
    "hire_date": "2024-01-01",
    "base_salary": "3000.00"  # Note: Decimal field, send as string or number
}

print("=== Creating driver with all required fields ===")
resp = requests.post(f'{base}/api/auth/register/', json=driver_data, headers=headers)
print(f'Status: {resp.status_code}')
print(f'Response: {resp.text[:1000]}')
