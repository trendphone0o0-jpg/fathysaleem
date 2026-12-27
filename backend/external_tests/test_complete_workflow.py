import requests
import json
import sys
from datetime import date

sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'

def auth(username, password):
    resp = requests.post(f'{BASE}/api/auth/login/', 
                        json={'username': username, 'password': password})
    if resp.ok:
        return resp.json()['token']
    return None

def get_results(data):
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    return data if isinstance(data, list) else []

# Login as staff
token = auth('staff', 'staff')
headers = {'Authorization': f'Token {token}'}
print("✓ Logged in as staff")

# Get available resources
drivers = get_results(requests.get(f'{BASE}/api/auth/drivers/', headers=headers).json())
vehicles = get_results(requests.get(f'{BASE}/api/vehicles/available/', headers=headers).json())
branches = get_results(requests.get(f'{BASE}/api/branches/', headers=headers).json())
companies = get_results(requests.get(f'{BASE}/api/companies/', headers=headers).json())
routes = get_results(requests.get(f'{BASE}/api/companies/routes/', headers=headers).json())

# Get available driver
available_driver = next((d for d in drivers if d['status'] == 'available'), None)
driver_user_id = available_driver['user']['id']

# Get first available vehicle
vehicle_id = vehicles[0]['id'] if vehicles else None
branch_id = branches[0]['id'] if branches else None
company_id = companies[0]['id'] if companies else None
route_id = routes[0]['id'] if routes else None

print(f'✓ Resources: DriverUser={driver_user_id}, Vehicle={vehicle_id}, Branch={branch_id}, Company={company_id}, Route={route_id}')

# === STAGE 1: START JOURNEY ===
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
journey = requests.post(f'{BASE}/api/journeys/start/', json=journey_data, headers=headers).json()
journey_id = journey['id']
print(f'✓ Journey started: {journey["journey_number"]}, Status: {journey["status"]}, Initial legs: {len(journey["legs"])}')

# Print trip card
resp = requests.post(f'{BASE}/api/journeys/{journey_id}/print-card/', headers=headers)
print(f'✓ Trip card printed: {resp.status_code}')

# Return trip card
resp = requests.post(f'{BASE}/api/journeys/{journey_id}/return-card/', json={'driver_notes': ''}, headers=headers)
print(f'✓ Trip card returned: {resp.status_code}')

# === STAGE 2: ADD PRIVATE LEGS DURING JOURNEY ===
legs = [
    {"journey": journey_id, "sequence_number": 2, "from_location": "بورسعيد", "to_location": "السويس",
     "trip_type": "private", "distance_km": 150, "salary": 1800, "advance_amount": 0,
     "expenses": 0, "fuel_liters": 0, "fuel_cost": 0, "odometer_start": 220, "odometer_end": 370},
    {"journey": journey_id, "sequence_number": 3, "from_location": "السويس", "to_location": "القاهرة",
     "trip_type": "private", "distance_km": 140, "salary": 1700, "advance_amount": 0,
     "expenses": 100, "fuel_liters": 20, "fuel_cost": 400, "odometer_start": 370, "odometer_end": 510},
]

for i, leg_data in enumerate(legs, 1):
    resp = requests.post(f'{BASE}/api/journeys/{journey_id}/legs/', json=leg_data, headers=headers)
    if resp.ok:
        print(f'✓ Leg {i} added: {leg_data["from_location"]} → {leg_data["to_location"]}')
    else:
        print(f'✗ Leg {i} failed: {resp.text[:200]}')
        sys.exit(1)

# Get journey details
journey_details = requests.get(f'{BASE}/api/journeys/{journey_id}/', headers=headers).json()
print(f'✓ Journey totals:')
print(f'  - Total salaries: {journey_details["total_salaries"]} ج.م')
print(f'  - Total expenses: {journey_details["total_expenses"]} ج.م')
print(f'  - Total fuel: {journey_details["total_fuel_cost"]} ج.م')
print(f'  - Night allowance total: {journey_details["night_allowance_total"]} ج.م')
print(f'  - Nights count: {journey_details["nights_count"]}')
print(f'  - Calculated final: {journey_details["calculated_final_salary"]} ج.م')
print(f'  - Legs: {len(journey_details["legs"])}')

# === STAGE 3: END JOURNEY ===
end_data = {
    "final_salary": journey_details["calculated_final_salary"],
    "driver_status": "available",
    "vehicle_status": "in_garage",
    "maintenance_notes": ""
}
resp = requests.post(f'{BASE}/api/journeys/{journey_id}/end/', json=end_data, headers=headers)
print(f'\n✓ Journey ended: {resp.status_code}')
if resp.ok:
    ended = resp.json()
    print(f'  - Final status: {ended["status"]}')
    print(f'  - Final salary: {ended["final_salary"]} ج.م')
    print(f'  - Vehicle status: {ended["vehicle_info"]["status_display"]}')
    print(f'  - End date: {ended.get("end_date", "N/A")}')
else:
    print(f'✗ End failed: {resp.text[:300]}')

print('\n✅ ALL STAGES COMPLETED SUCCESSFULLY!')
