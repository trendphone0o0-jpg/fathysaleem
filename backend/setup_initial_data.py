import os
import sys
import django
from datetime import datetime, timedelta

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.branches.models import Branch
from apps.authentication.models import DriverProfile
from apps.vehicles.models import Vehicle
from apps.companies.models import Company, Route
from apps.maintenance.models import OilType

User = get_user_model()

def create_initial_data():
    print("Creating initial data...")
    
    # Create branches
    print("Creating branches...")
    hq, created = Branch.objects.get_or_create(
        name='ديروط',
        defaults={
            'code': 'HQ',
            'address': 'ديروط، المنيا',
            'phone': '0100000000',
            'is_headquarters': True
        }
    )
    
    alex, created = Branch.objects.get_or_create(
        name='الإسكندرية',
        defaults={
            'code': 'ALEX',
            'address': 'الإسكندرية، مصر',
            'phone': '0100000001',
            'is_headquarters': False
        }
    )
    
    port, created = Branch.objects.get_or_create(
        name='بورسعيد',
        defaults={
            'code': 'PORT',
            'address': 'بورسعيد، مصر',
            'phone': '0100000002',
            'is_headquarters': False
        }
    )
    
    suez, created = Branch.objects.get_or_create(
        name='السويس',
        defaults={
            'code': 'SUEZ',
            'address': 'السويس، مصر',
            'phone': '0100000003',
            'is_headquarters': False
        }
    )
    
    # Create users
    print("Creating users...")
    
    # Manager
    manager, created = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@garage.com',
            'first_name': 'أحمد',
            'last_name': 'مدير',
            'role': 'manager',
            'phone': '01200000000',
            'is_active': True
        }
    )
    if created:
        manager.set_password('admin')
        manager.save()
    
    # Staff
    staff, created = User.objects.get_or_create(
        username='staff',
        defaults={
            'email': 'staff@garage.com',
            'first_name': 'محمد',
            'last_name': 'موظف',
            'role': 'staff',
            'phone': '01200000001',
            'is_active': True
        }
    )
    if created:
        staff.set_password('staff')
        staff.save()
    
    # Drivers
    drivers_data = [
        {
            'username': 'driver1',
            'email': 'driver1@garage.com',
            'first_name': 'علي',
            'last_name': 'أحمد',
            'phone': '01200000002',
            'license_number': 'DR123456',
            'base_salary': 2500
        },
        {
            'username': 'driver2',
            'email': 'driver2@garage.com',
            'first_name': 'محمود',
            'last_name': 'علي',
            'phone': '01200000003',
            'license_number': 'DR789012',
            'base_salary': 2800
        },
        {
            'username': 'driver3',
            'email': 'driver3@garage.com',
            'first_name': 'خالد',
            'last_name': 'محمد',
            'phone': '01200000004',
            'license_number': 'DR345678',
            'base_salary': 3000
        }
    ]
    
    drivers = []
    for driver_data in drivers_data:
        driver_user, created = User.objects.get_or_create(
            username=driver_data['username'],
            defaults={
                'email': driver_data['email'],
                'first_name': driver_data['first_name'],
                'last_name': driver_data['last_name'],
                'role': 'driver',
                'phone': driver_data['phone'],
                'is_active': True
            }
        )
        if created:
            driver_user.set_password('driver')
            driver_user.save()
        
        driver_profile, created = DriverProfile.objects.get_or_create(
            user=driver_user,
            defaults={
                'license_number': driver_data['license_number'],
                'license_expiry': datetime(2025, 12, 31).date(),
                'status': 'available',
                'hire_date': datetime(2023, 1, 1).date(),
                'base_salary': driver_data['base_salary']
            }
        )
        drivers.append(driver_user)
    
    # Create vehicles
    print("Creating vehicles...")
    vehicles_data = [
        {
            'plate_number': 'ق أ 1234',
            'make': 'تويوتا',
            'model': 'هيلوكس',
            'year': 2020,
            'current_mileage': 45000,
            'branch': hq
        },
        {
            'plate_number': 'ق ب 5678',
            'make': 'نيسان',
            'model': 'نافارا',
            'year': 2021,
            'current_mileage': 32000,
            'branch': alex
        },
        {
            'plate_number': 'ق ج 9012',
            'make': 'فورد',
            'model': 'رنجر',
            'year': 2019,
            'current_mileage': 67000,
            'branch': port
        },
        {
            'plate_number': 'ق د 3456',
            'make': 'ايسوزو',
            'model': 'دي-ماكس',
            'year': 2022,
            'current_mileage': 18000,
            'branch': suez
        }
    ]
    
    vehicles = []
    for vehicle_data in vehicles_data:
        vehicle, created = Vehicle.objects.get_or_create(
            plate_number=vehicle_data['plate_number'],
            defaults=vehicle_data
        )
        vehicles.append(vehicle)
    
    # Create companies
    print("Creating companies...")
    companies_data = [
        {
            'name': 'هنكل',
            'contact_person': 'أحمد محمد',
            'phone': '01000000010',
            'address': 'القاهرة، مصر'
        },
        {
            'name': 'كوكاكولا',
            'contact_person': 'محمود علي',
            'phone': '01000000011',
            'address': 'القاهرة، مصر'
        },
        {
            'name': 'بيبسي',
            'contact_person': 'خالد حسن',
            'phone': '01000000012',
            'address': 'الجيزة، مصر'
        }
    ]
    
    companies = []
    for company_data in companies_data:
        company, created = Company.objects.get_or_create(
            name=company_data['name'],
            defaults=company_data
        )
        companies.append(company)
    
    # Create routes
    print("Creating routes...")
    routes_data = [
        {
            'company': companies[0],  # هنكل
            'from_location': 'القاهرة',
            'to_location': 'الإسكندرية',
            'distance_km': 220,
            'fixed_salary': 2500
        },
        {
            'company': companies[0],  # هنكل
            'from_location': 'القاهرة',
            'to_location': 'بورسعيد',
            'distance_km': 210,
            'fixed_salary': 2400
        },
        {
            'company': companies[1],  # كوكاكولا
            'from_location': 'القاهرة',
            'to_location': 'السويس',
            'distance_km': 140,
            'fixed_salary': 1800
        },
        {
            'company': companies[2],  # بيبسي
            'from_location': 'الإسكندرية',
            'to_location': 'بورسعيد',
            'distance_km': 280,
            'fixed_salary': 3000
        }
    ]
    
    for route_data in routes_data:
        Route.objects.get_or_create(
            company=route_data['company'],
            from_location=route_data['from_location'],
            to_location=route_data['to_location'],
            defaults=route_data
        )
    
    # Create oil types
    print("Creating oil types...")
    oil_types_data = [
        {
            'name': 'زيت 15W40',
            'change_interval_km': 10000,
            'description': 'زيت محرك عالي الجودة للظروف العادية'
        },
        {
            'name': 'زيت 10W30',
            'change_interval_km': 8000,
            'description': 'زيت محرك للظروف الحارة'
        },
        {
            'name': 'زيت 20W50',
            'change_interval_km': 12000,
            'description': 'زيت محرك للظروف القاسية'
        }
    ]
    
    for oil_data in oil_types_data:
        OilType.objects.get_or_create(
            name=oil_data['name'],
            defaults=oil_data
        )
    
    print("Initial data created successfully!")
    print("\nLogin credentials:")
    print("Manager: admin / admin")
    print("Staff: staff / staff")
    print("Drivers: driver1, driver2, driver3 / driver")
    
    print("\nCreated:")
    print(f"- {Branch.objects.count()} branches")
    print(f"- {User.objects.count()} users")
    print(f"- {DriverProfile.objects.count()} drivers")
    print(f"- {Vehicle.objects.count()} vehicles")
    print(f"- {Company.objects.count()} companies")
    print(f"- {Route.objects.count()} routes")
    print(f"- {OilType.objects.count()} oil types")

if __name__ == '__main__':
    create_initial_data()
