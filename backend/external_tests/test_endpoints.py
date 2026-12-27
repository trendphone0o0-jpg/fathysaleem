#!/usr/bin/env python
import requests
import json

def test_endpoints():
    base_url = "http://127.0.0.1:8000/api"
    
    print("Testing API endpoints...")
    
    # Test login
    print("\n1. Testing login endpoint...")
    login_data = {
        'username': 'admin',
        'password': 'admin'
    }
    
    try:
        response = requests.post(f"{base_url}/auth/login/", 
                              json=login_data,
                              headers={'Content-Type': 'application/json'})
        print(f"Login status: {response.status_code}")
        print(f"Login response: {response.text[:200]}...")
        
        if response.status_code == 200:
            token = response.json().get('token')
            print(f"Token received: {token[:20]}..." if token else "No token")
            
            headers = {'Authorization': f'Token {token}'}
            
            # Test drivers endpoint
            print("\n2. Testing drivers endpoint...")
            response = requests.get(f"{base_url}/auth/drivers/", headers=headers)
            print(f"Drivers endpoint status: {response.status_code}")
            if response.status_code == 200:
                drivers = response.json()
                print(f"Number of drivers: {len(drivers)}")
                print(f"Drivers response: {str(drivers)[:200]}...")
            
            # Test vehicles endpoint
            print("\n3. Testing vehicles endpoint...")
            response = requests.get(f"{base_url}/vehicles/", headers=headers)
            print(f"Vehicles endpoint status: {response.status_code}")
            if response.status_code == 200:
                vehicles = response.json()
                print(f"Number of vehicles: {len(vehicles)}")
                print(f"Vehicles response: {str(vehicles)[:200]}...")
            
            # Test companies endpoint
            print("\n4. Testing companies endpoint...")
            response = requests.get(f"{base_url}/companies/", headers=headers)
            print(f"Companies endpoint status: {response.status_code}")
            if response.status_code == 200:
                companies = response.json()
                print(f"Number of companies: {len(companies)}")
                print(f"Companies response: {str(companies)[:200]}...")
            
            # Test dashboard stats endpoint
            print("\n5. Testing dashboard stats endpoint...")
            response = requests.get(f"{base_url}/reports/dashboard/", headers=headers)
            print(f"Dashboard stats status: {response.status_code}")
            if response.status_code == 200:
                stats = response.json()
                print(f"Dashboard stats: {stats}")
        else:
            print(f"Login failed: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")

if __name__ == '__main__':
    test_endpoints()
