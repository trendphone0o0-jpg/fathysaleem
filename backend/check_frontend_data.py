import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

# Login as staff
resp = requests.post('http://127.0.0.1:8000/api/auth/login/', 
                     json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

# Test each endpoint the frontend calls
print("=== fetchInitialData simulation ===\n")

endpoints = {
    'Drivers': 'http://127.0.0.1:8000/api/auth/drivers/',
    'Available Vehicles': 'http://127.0.0.1:8000/api/vehicles/available/',
    'Branches': 'http://127.0.0.1:8000/api/branches/',
    'Companies': 'http://127.0.0.1:8000/api/companies/',
    'Routes': 'http://127.0.0.1:8000/api/companies/routes/',
}

for name, url in endpoints.items():
    resp = requests.get(url, headers=headers)
    print(f'{name}: Status {resp.status_code}')
    if resp.ok:
        data = resp.json()
        if isinstance(data, dict) and 'results' in data:
            count = len(data['results'])
            print(f'  Count: {count}')
            if count > 0:
                first = data['results'][0]
                print(f'  First item keys: {list(first.keys())[:5]}')
                # Show what the frontend would display
                if name == 'Drivers':
                    print(f'    Display: {first.get("user", {}).get("username", "N/A")} (status: {first.get("status")})')
                elif name == 'Available Vehicles':
                    print(f'    Display: {first.get("plate_number")} - {first.get("make")} (status: {first.get("status")})')
                elif name == 'Branches':
                    print(f'    Display: {first.get("name")} (code: {first.get("code")})')
                elif name == 'Companies':
                    print(f'    Display: {first.get("name")}')
        elif isinstance(data, list):
            print(f'  Count: {len(data)}')
            if len(data) > 0:
                print(f'  First: {data[0]}')
    else:
        print(f'  Error: {resp.text[:200]}')
    print()
