import requests
import sys
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

def get_results(data):
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    return data if isinstance(data, list) else []

# Check all drivers
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = get_results(resp.json()) if resp.ok else []
print(f'Total drivers: {len(drivers)}')
for d in drivers:
    user = d.get('user', {})
    print(f'  DriverProfile ID: {d["id"]}, User: {user.get("username")}, Role: {user.get("role")}, Status: {d.get("status")}')

# Check available vehicles
resp = requests.get(f'{base}/api/vehicles/available/', headers=headers)
vehicles = get_results(resp.json()) if resp.ok else []
print(f'\nAvailable vehicles: {len(vehicles)}')
for v in vehicles:
    print(f'  Vehicle ID: {v["id"]}, Plate: {v["plate_number"]}, Status: {v["status"]}')
