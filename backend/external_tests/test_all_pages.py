#!/usr/bin/env python
import requests
import json
from datetime import datetime

def test_all_pages():
    base_url = "http://127.0.0.1:8000/api"
    
    print("🧪 Testing All Pages Functionality")
    print("=" * 60)
    
    # Test login
    print("\n🔐 Testing Login and Authentication...")
    login_data = {
        'username': 'admin',
        'password': 'admin'
    }
    
    try:
        response = requests.post(f"{base_url}/auth/login/", 
                              json=login_data,
                              headers={'Content-Type': 'application/json'})
        
        if response.status_code == 200:
            token = response.json().get('token')
            user_data = response.json().get('user')
            print(f"✅ Login successful - User: {user_data['username']} ({user_data['role']})")
            
            headers = {'Authorization': f'Token {token}'}
            
            # Test each page functionality
            test_pages(base_url, headers)
            
        else:
            print(f"❌ Login failed: {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Connection error: {e}")

def test_pages(base_url, headers):
    """Test all pages functionality"""
    
    # 1. Dashboard
    print("\n📊 Testing Dashboard...")
    try:
        response = requests.get(f"{base_url}/reports/dashboard/", headers=headers)
        if response.status_code == 200:
            stats = response.json()
            print(f"✅ Dashboard Stats: {list(stats.keys())}")
        else:
            print(f"❌ Dashboard: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Dashboard Error: {str(e)}")
    
    # 2. Drivers Page
    print("\n👥 Testing Drivers Page...")
    try:
        response = requests.get(f"{base_url}/auth/drivers/", headers=headers)
        if response.status_code == 200:
            drivers = response.json()
            print(f"✅ Drivers: {drivers['count']} drivers loaded")
            if drivers['count'] > 0:
                driver = drivers['results'][0]
                print(f"   Sample driver: {driver['user']['username']} ({driver['status']})")
        else:
            print(f"❌ Drivers: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Drivers Error: {str(e)}")
    
    # 3. Vehicles Page
    print("\n🚗 Testing Vehicles Page...")
    try:
        response = requests.get(f"{base_url}/vehicles/", headers=headers)
        if response.status_code == 200:
            vehicles = response.json()
            print(f"✅ Vehicles: {vehicles['count']} vehicles loaded")
            if vehicles['count'] > 0:
                vehicle = vehicles['results'][0]
                print(f"   Sample vehicle: {vehicle['plate_number']} ({vehicle['status']})")
        else:
            print(f"❌ Vehicles: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Vehicles Error: {str(e)}")
    
    # 4. Companies Page
    print("\n🏢 Testing Companies Page...")
    try:
        response = requests.get(f"{base_url}/companies/", headers=headers)
        if response.status_code == 200:
            companies = response.json()
            print(f"✅ Companies: {companies['count']} companies loaded")
            if companies['count'] > 0:
                company = companies['results'][0]
                print(f"   Sample company: {company['name']} ({company['routes_count']} routes)")
        else:
            print(f"❌ Companies: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Companies Error: {str(e)}")
    
    # 5. Journeys Page
    print("\n🚛 Testing Journeys Page...")
    try:
        response = requests.get(f"{base_url}/journeys/", headers=headers)
        if response.status_code == 200:
            journeys = response.json()
            print(f"✅ Journeys: {journeys['count']} journeys loaded")
            if journeys['count'] > 0:
                journey = journeys['results'][0]
                print(f"   Sample journey: {journey['journey_number']} ({journey['status']})")
        else:
            print(f"❌ Journeys: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Journeys Error: {str(e)}")
    
    # 6. Reports Page
    print("\n📈 Testing Reports Page...")
    try:
        response = requests.get(f"{base_url}/reports/dashboard/", headers=headers)
        if response.status_code == 200:
            print("✅ Reports: Dashboard stats accessible")
        else:
            print(f"❌ Reports: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Reports Error: {str(e)}")
    
    # 7. Branches
    print("\n🏭 Testing Branches...")
    try:
        response = requests.get(f"{base_url}/branches/", headers=headers)
        if response.status_code == 200:
            branches = response.json()
            print(f"✅ Branches: {len(branches)} branches loaded")
            if branches:
                hq = next((b for b in branches if b.get('is_headquarters')), None)
                print(f"   Headquarters: {hq['name'] if hq else 'Not found'}")
        else:
            print(f"❌ Branches: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Branches Error: {str(e)}")
    
    # 8. Available Vehicles (specific functionality)
    print("\n🔧 Testing Available Vehicles Function...")
    try:
        response = requests.get(f"{base_url}/vehicles/available/", headers=headers)
        if response.status_code == 200:
            available = response.json()
            print(f"✅ Available Vehicles: {len(available)} vehicles available")
        else:
            print(f"❌ Available Vehicles: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Available Vehicles Error: {str(e)}")
    
    # 9. Headquarters (specific functionality)
    print("\n🏢 Testing Headquarters Function...")
    try:
        response = requests.get(f"{base_url}/branches/headquarters/", headers=headers)
        if response.status_code == 200:
            hq = response.json()
            print(f"✅ Headquarters: {hq.get('name', 'N/A')}")
        else:
            print(f"❌ Headquarters: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Headquarters Error: {str(e)}")
    
    # 10. Routes
    print("\n🛣️ Testing Routes...")
    try:
        response = requests.get(f"{base_url}/companies/routes/", headers=headers)
        if response.status_code == 200:
            routes = response.json()
            print(f"✅ Routes: {len(routes)} routes loaded")
            if routes:
                route = routes[0]
                print(f"   Sample route: {route['from_location']} -> {route['to_location']} ({route['distance_km']}km)")
        else:
            print(f"❌ Routes: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Routes Error: {str(e)}")
    
    # 11. Maintenance
    print("\n🔧 Testing Maintenance...")
    try:
        response = requests.get(f"{base_url}/maintenance/oil-types/", headers=headers)
        if response.status_code == 200:
            oil_types = response.json()
            print(f"✅ Oil Types: {len(oil_types)} types loaded")
        else:
            print(f"❌ Oil Types: Status {response.status_code}")
    except Exception as e:
        print(f"❌ Oil Types Error: {str(e)}")

if __name__ == '__main__':
    test_all_pages()
