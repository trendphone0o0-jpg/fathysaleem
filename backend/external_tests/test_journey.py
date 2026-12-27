import requests
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Login as staff
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
print('Login:', resp.status_code)
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

def get_results(data):
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    return data if isinstance(data, list) else []

# Get all drivers (DriverProfile objects with nested user)
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = get_results(resp.json()) if resp.ok else []
print(f'Total driver profiles: {len(drivers)}')
for d in drivers:
    user = d.get('user', {})
    print(f'  DriverProfile ID: {d["id"]}, User ID: {user.get("id")}, Username: {user.get("username")}, Status: {d.get("status")}')

# Find an available driver and get its User ID
available_drivers = [d for d in drivers if d.get('status') == 'available']
if available_drivers:
    driver_user_id = available_drivers[0]['user']['id']
    print(f'\nSelected driver user ID: {driver_user_id}')
else:
    print('No available drivers!')
    driver_user_id = None

# Get available vehicles
resp = requests.get(f'{base}/api/vehicles/available/', headers=headers)
vehicles = get_results(resp.json()) if resp.ok else []
print(f'\nAvailable vehicles: {len(vehicles)}')
if vehicles:
    vehicle_id = vehicles[0]['id']
    print(f'Using vehicle ID: {vehicle_id}')
else:
    vehicle_id = None

# Get branches
resp = requests.get(f'{base}/api/branches/', headers=headers)
branches = get_results(resp.json()) if resp.ok else []
print(f'\nBranches: {len(branches)}')
if branches:
    branch_id = branches[0]['id']
    print(f'Using branch ID: {branch_id}')
else:
    branch_id = None

# Get companies
resp = requests.get(f'{base}/api/companies/', headers=headers)
companies = get_results(resp.json()) if resp.ok else []
print(f'\nCompanies: {len(companies)}')
if companies:
    company_id = companies[0]['id']
    print(f'Using company ID: {company_id}')
else:
    company_id = None

# Get routes
resp = requests.get(f'{base}/api/companies/routes/', headers=headers)
routes = get_results(resp.json()) if resp.ok else []
print(f'\nRoutes: {len(routes)}')
if routes:
    route_id = routes[0]['id']
    print(f'Using route ID: {route_id}')
else:
    route_id = None

# Start journey if all IDs are present
if all([driver_user_id, vehicle_id, branch_id, company_id, route_id]):
    print('\n--- Starting Journey ---')
    journey_data = {
        "driver": driver_user_id,
        "vehicle": vehicle_id,
        "branch": branch_id,
        "night_allowance_rate": 150,
        "company": company_id,
        "route": route_id,
        "trailer": None,
        "advance": 0
    }
    resp = requests.post(f'{base}/api/journeys/start/', json=journey_data, headers=headers)
    print(f'Response: {resp.status_code}')
    print(resp.text[:2000])
else:
    print('\nMissing required IDs. Cannot start journey.')
