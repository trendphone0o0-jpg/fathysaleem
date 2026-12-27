#!/usr/bin/env python
import os
import sys
import django
import json

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token

User = get_user_model()

def test_api_endpoints():
    print("Testing API endpoints...")
    client = Client()
    
    # Test login
    print("\n1. Testing login endpoint...")
    login_data = {
        'username': 'admin',
        'password': 'admin'
    }
    response = client.post('/api/auth/login/', 
                          data=json.dumps(login_data),
                          content_type='application/json')
    print(f"Login status: {response.status_code}")
    if response.status_code == 200:
        token = response.json().get('token')
        print(f"Token received: {token[:20]}..." if token else "No token")
        
        # Test authenticated endpoints
        headers = {'HTTP_AUTHORIZATION': f'Token {token}'}
        
        print("\n2. Testing drivers endpoint...")
        response = client.get('/api/auth/drivers/', **headers)
        print(f"Drivers endpoint status: {response.status_code}")
        if response.status_code == 200:
            drivers = response.json()
            print(f"Number of drivers: {len(drivers)}")
        
        print("\n3. Testing vehicles endpoint...")
        response = client.get('/api/vehicles/', **headers)
        print(f"Vehicles endpoint status: {response.status_code}")
        if response.status_code == 200:
            vehicles = response.json()
            print(f"Number of vehicles: {len(vehicles)}")
        
        print("\n4. Testing companies endpoint...")
        response = client.get('/api/companies/', **headers)
        print(f"Companies endpoint status: {response.status_code}")
        if response.status_code == 200:
            companies = response.json()
            print(f"Number of companies: {len(companies)}")
        
        print("\n5. Testing dashboard stats endpoint...")
        response = client.get('/api/reports/dashboard/', **headers)
        print(f"Dashboard stats status: {response.status_code}")
        if response.status_code == 200:
            stats = response.json()
            print(f"Dashboard stats: {stats}")
    else:
        print(f"Login failed: {response.content}")

if __name__ == '__main__':
    test_api_endpoints()
