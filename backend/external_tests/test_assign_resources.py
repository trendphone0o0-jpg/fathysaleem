import requests
import sys
import os
import json

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Login as staff
resp = requests.post(f'{base}/api/auth/login/', json={'username': 'staff', 'password': 'staff'})
print('Login:', resp.status_code)
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}


def get_results(data):
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    return data if isinstance(data, list) else []


# Get resource data
resp = requests.get(f'{base}/api/auth/drivers/', headers=headers)
drivers = get_results(resp.json()) if resp.ok else []
available_drivers = [d for d in drivers if d.get('status') == 'available']
print(f'Available drivers: {len(available_drivers)}')

resp = requests.get(f'{base}/api/vehicles/available/', headers=headers)
vehicles = get_results(resp.json()) if resp.ok else []
print(f'Available vehicles: {len(vehicles)}')

resp = requests.get(f'{base}/api/branches/', headers=headers)
branches = get_results(resp.json()) if resp.ok else []
print(f'Branches: {len(branches)}')

resp = requests.get(f'{base}/api/companies/routes/', headers=headers)
routes = get_results(resp.json()) if resp.ok else []
print(f'Routes: {len(routes)}')

resp = requests.get(f'{base}/api/vehicles/trailers/available/', headers=headers)
trailers = get_results(resp.json()) if resp.ok else []
print(f'Available trailers: {len(trailers)}')


if len(available_drivers) < 2 or len(vehicles) < 1 or len(branches) < 1 or len(routes) < 1:
    print('Not enough data to run test: need at least 2 available drivers, 1 vehicle, 1 branch, 1 route')
    sys.exit(1)


driver_user_id = available_drivers[0]['user']['id']
assistant_user_id = available_drivers[1]['user']['id'] if len(available_drivers) > 1 else None
vehicle_id = vehicles[0]['id']
branch_id = branches[0]['id']
route_id = routes[0]['id']

print(f'Using driver {driver_user_id}, assistant {assistant_user_id}, vehicle {vehicle_id}, branch {branch_id}, route {route_id}')

# Start journey
journey_payload = {
    'driver': driver_user_id,
    'vehicle': vehicle_id,
    'branch': branch_id,
    'company': routes[0].get('company_id') or branches[0]['id'],
    'route': route_id,
    'trailer': None,
    'advance': 0,
    'trip_type': 'company',
    'nollon': 0,
    'fuel_cost': 0,
    'from_location': routes[0].get('from_location'),
    'to_location': routes[0].get('to_location'),
    'distance_km': routes[0].get('distance_km'),
    'salary': routes[0].get('fixed_salary')
}

resp = requests.post(f'{base}/api/journeys/start/', json=journey_payload, headers=headers)
print('Start journey:', resp.status_code, resp.text[:1000])

if resp.status_code != 201:
    sys.exit(1)

journey = resp.json()
journey_id = journey['id']
print(f'Journey created: {journey_id}')

# Assign assistant driver and trailer
assign_payload = {
    'driver': driver_user_id,
    'assistant_driver': assistant_user_id,
    'trailer': trailers[0]['id'] if trailers else None
}

resp = requests.post(f'{base}/api/journeys/{journey_id}/assign/', json=assign_payload, headers=headers)
print('Assign resources:', resp.status_code, resp.text[:1000])

if resp.status_code != 200:
    sys.exit(1)

assigned = resp.json()
print('Assigned journey:', assigned)

# Unassign trailer
unassign_payload = {
    'trailer': None
}
resp = requests.post(f'{base}/api/journeys/{journey_id}/assign/', json=unassign_payload, headers=headers)
print('Unassign trailer:', resp.status_code, resp.text[:1000])

if resp.status_code != 200:
    sys.exit(1)

# End journey with maintenance
end_payload = {
    'driver_status': 'available',
    'vehicle_status': 'in_maintenance',
    'maintenance_notes': 'اختبار صيانة بعد الرحلة',
    'defect_type': 'engine'
}
resp = requests.post(f'{base}/api/journeys/{journey_id}/end/', json=end_payload, headers=headers)
print('End journey:', resp.status_code, resp.text[:1000])

if resp.status_code != 200:
    sys.exit(1)

print('Journey ended successfully')
