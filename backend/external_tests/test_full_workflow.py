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

# Fetch all resources
def get_first_available_driver():
    drivers = get_results(requests.get(f'{base}/api/auth/drivers/', headers=headers).json())
    for d in drivers:
        if d.get('status') == 'available':
            return d['user']['id'], d['id']
    return None, None

def get_first_available_vehicle():
    vehicles = get_results(requests.get(f'{base}/api/vehicles/available/', headers=headers).json())
    if vehicles:
        return vehicles[0]['id']
    return None

branches = get_results(requests.get(f'{base}/api/branches/', headers=headers).json())
companies = get_results(requests.get(f'{base}/api/companies/', headers=headers).json())
routes = get_results(requests.get(f'{base}/api/companies/routes/', headers=headers).json())

driver_user_id, driver_profile_id = get_first_available_driver()
vehicle_id = get_first_available_vehicle()
branch_id = branches[0]['id'] if branches else None
company_id = companies[0]['id'] if companies else None
route_id = routes[0]['id'] if routes else None

if not all([driver_user_id, vehicle_id, branch_id, company_id, route_id]):
    print('Missing resources!')
    print(f'Driver: {driver_user_id}, Vehicle: {vehicle_id}, Branch: {branch_id}, Company: {company_id}, Route: {route_id}')
    sys.exit(1)

print(f'Using: Driver User ID={driver_user_id}, Vehicle ID={vehicle_id}, Branch ID={branch_id}, Company ID={company_id}, Route ID={route_id}')

# Start journey
journey_data = {"driver": driver_user_id, "vehicle": vehicle_id, "branch": branch_id,
                "night_allowance_rate": 150, "company": company_id, "route": route_id,
                "trailer": None, "advance": 0}
resp = requests.post(f'{base}/api/journeys/start/', json=journey_data, headers=headers)
print(f'\nStart journey: {resp.status_code}')
if not resp.ok:
    print(f'Error: {resp.text}')
    sys.exit(1)

journey = resp.json()
journey_id = journey['id']
print(f'Journey: {journey["journey_number"]}, Driver: {journey["driver_name"]}, Vehicle: {journey["vehicle_info"]["plate_number"]}')
print(f'Status: {journey["status"]}, Legs: {len(journey["legs"])}')

# Print trip card
resp = requests.post(f'{base}/api/journeys/{journey_id}/print-card/', headers=headers)
print(f'\nPrint trip card: {resp.status_code}')
if resp.ok:
    print(f'Printed at: {resp.json()["printed_at"]}')
else:
    print(resp.text)

# Add a private leg
leg_data = {"journey": journey_id, "sequence_number": 2,
            "from_location": "بورسعيد", "to_location": "السويس",
            "trip_type": "private", "distance_km": 150, "salary": 1800,
            "advance_amount": 0, "expenses": 0, "fuel_liters": 0, "fuel_cost": 0,
            "odometer_start": 220, "odometer_end": 370}
resp = requests.post(f'{base}/api/journeys/{journey_id}/legs/', json=leg_data, headers=headers)
print(f'\nAdd private leg: {resp.status_code}')
if not resp.ok:
    print(resp.text)

# Get updated journey to calculate final salary
journey_details = requests.get(f'{base}/api/journeys/{journey_id}/', headers=headers).json()
print(f'\nAfter adding leg:')
print(f'  Total salaries: {journey_details["total_salaries"]}')
print(f'  Calculated final: {journey_details["calculated_final_salary"]}')

# Return trip card
resp = requests.post(f'{base}/api/journeys/{journey_id}/return-card/', 
                     json={'driver_notes': 'تم الإنتهاء من جميع الرحلات'}, headers=headers)
print(f'\nReturn trip card: {resp.status_code}')

# End journey
end_data = {"final_salary": journey_details["calculated_final_salary"],
            "driver_status": "available", "vehicle_status": "in_garage",
            "maintenance_notes": ""}
resp = requests.post(f'{base}/api/journeys/{journey_id}/end/', json=end_data, headers=headers)
print(f'\nEnd journey: {resp.status_code}')
if resp.ok:
    ended = resp.json()
    print(f'Status: {ended["status"]}, Final salary: {ended["final_salary"]}')
    print(f'Driver status: {ended.get("driver_name", "N/A")}')
    print(f'Vehicle status: {ended["vehicle_info"]["status_display"]}')
else:
    print(resp.text[:500])
