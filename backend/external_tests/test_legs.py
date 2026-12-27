import requests
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

base = 'http://127.0.0.1:8000'

# Login as staff
resp = requests.post(f'{base}/api/auth/login/', json={'username':'staff','password':'staff'})
token = resp.json().get('token')
headers = {'Authorization': f'Token {token}'}

def get_results(data):
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    return data if isinstance(data, list) else []

# Get fresh available driver
drivers = get_results(requests.get(f'{base}/api/auth/drivers/', headers=headers).json())
driver_user_id = None
for d in drivers:
    if d.get('status') == 'available':
        driver_user_id = d['user']['id']
        break

vehicles = get_results(requests.get(f'{base}/api/vehicles/available/', headers=headers).json())
vehicle_id = vehicles[0]['id'] if vehicles else None

branches = get_results(requests.get(f'{base}/api/branches/', headers=headers).json())
branch_id = branches[0]['id'] if branches else None

companies = get_results(requests.get(f'{base}/api/companies/', headers=headers).json())
company_id = companies[0]['id'] if companies else None

routes = get_results(requests.get(f'{base}/api/companies/routes/', headers=headers).json())
route_id = routes[0]['id'] if routes else None

if not all([driver_user_id, vehicle_id, branch_id, company_id, route_id]):
    print('Missing resources')
    sys.exit(1)

# Start journey
journey_data = {"driver": driver_user_id, "vehicle": vehicle_id, "branch": branch_id,
                "night_allowance_rate": 150, "company": company_id, "route": route_id,
                "trailer": None, "advance": 0}
journey = requests.post(f'{base}/api/journeys/start/', json=journey_data, headers=headers).json()
journey_id = journey['id']
print(f'Journey: {journey["journey_number"]}, Status: {journey["status"]}')
print(f'Initial legs: {len(journey["legs"])}')
print(f'Initial salary: {journey["calculated_final_salary"]}')

# Print and return card
requests.post(f'{base}/api/journeys/{journey_id}/print-card/', headers=headers)
requests.post(f'{base}/api/journeys/{journey_id}/return-card/', json={'driver_notes':''}, headers=headers)

# Add multiple legs to test
legs_to_add = [
    {"from_location": "القاهرة", "to_location": "الإسكندرية", "trip_type": "company", "distance_km": 220, "salary": 2500, "advance_amount": 0, "expenses": 0, "fuel_liters": 0, "fuel_cost": 0, "odometer_start": 0, "odometer_end": 220},
    {"from_location": "بورسعيد", "to_location": "السويس", "trip_type": "private", "distance_km": 150, "salary": 1800, "advance_amount": 0, "expenses": 0, "fuel_liters": 0, "fuel_cost": 0, "odometer_start": 220, "odometer_end": 370},
    {"from_location": "السويس", "to_location": "القاهرة", "trip_type": "private", "distance_km": 140, "salary": 1700, "advance_amount": 0, "expenses": 100, "fuel_liters": 20, "fuel_cost": 400, "odometer_start": 370, "odometer_end": 510},
]

for i, leg_data in enumerate(legs_to_add, 1):
    leg_data['journey'] = journey_id
    leg_data['sequence_number'] = i
    resp = requests.post(f'{base}/api/journeys/{journey_id}/legs/', json=leg_data, headers=headers)
    if resp.ok:
        leg = resp.json()
        print(f'Leg {i} added: {leg["from_location"]} → {leg["to_location"]}, salary: {leg["salary"]}')
    else:
        print(f'Leg {i} failed: {resp.text[:200]}')

# Get final journey state
journey_final = requests.get(f'{base}/api/journeys/{journey_id}/', headers=headers).json()
print(f'\nFinal journey:')
print(f'  Legs count: {len(journey_final["legs"])}')
print(f'  Total salaries: {journey_final["total_salaries"]}')
print(f'  Total expenses: {journey_final["total_expenses"]}')
print(f'  Total fuel cost: {journey_final["total_fuel_cost"]}')
print(f'  Calculated final: {journey_final["calculated_final_salary"]}')
print(f'  Nights count: {journey_final["nights_count"]}')
print(f'  Night allowance total: {journey_final["night_allowance_total"]}')

# End journey
end_data = {"final_salary": journey_final["calculated_final_salary"],
            "driver_status": "available", "vehicle_status": "in_garage",
            "maintenance_notes": ""}
resp = requests.post(f'{base}/api/journeys/{journey_id}/end/', json=end_data, headers=headers)
print(f'\nEnd journey: {resp.status_code}')
if resp.ok:
    ended = resp.json()
    print(f'Completed! Final salary: {ended["final_salary"]}')
else:
    print(resp.text[:300])
