#!/usr/bin/env python
import os
import sys
import django
import requests
import json

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.journeys.models import Journey, Leg
from apps.authentication.models import DriverProfile
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route

User = get_user_model()

def test_complete_workflow():
    """Test complete journey workflow: Start → Add Legs → Close"""
    print("🧪 اختبار سير عمل الجولة الكامل")
    print("=" * 60)
    
    # Get available resources
    available_drivers = DriverProfile.objects.filter(status='available')
    available_vehicles = Vehicle.objects.filter(status='in_garage')
    branches = Branch.objects.all()
    companies = Company.objects.all()
    
    print(f"\n📊 الموارد المتاحة:")
    print(f"   - سائقين متاحين: {available_drivers.count()}")
    print(f"   - مركبات متاحة: {available_vehicles.count()}")
    print(f"   - فروع: {branches.count()}")
    print(f"   - شركات: {companies.count()}")
    
    if not all([available_drivers.exists(), available_vehicles.exists(), branches.exists(), companies.exists()]):
        print("❌ لا توجد موارد كافية للاختبار")
        return
    
    # Step 1: Start a new journey
    print(f"\n🚀 الخطوة 1: بدء جولة جديدة...")
    
    try:
        # Create a new journey
        journey = Journey.objects.create(
            journey_number=f"J{Journey.objects.count() + 1:03d}-2026",
            driver=available_drivers.first().user,
            vehicle=available_vehicles.first(),
            branch=branches.first(),
            company=companies.first(),
            route=companies.first().routes.first(),
            night_allowance_rate=150,
            advance=0,
            status='on_way'
        )
        
        print(f"   ✅ تم بدء الجولة: {journey.journey_number}")
        print(f"   - السائق: {journey.driver.username}")
        print(f"   - المركبة: {journey.vehicle.plate_number}")
        print(f"   - الحالة: {journey.status}")
        
        # Step 2: Add branch journeys
        print(f"\n🛣️ الخطوة 2: إضافة رحلات فرعية...")
        
        # Add 3 branch journeys
        for i in range(3):
            Leg.objects.create(
                journey=journey,
                sequence_number=i + 1,
                trip_type='company' if i < 2 else 'private',
                distance_km=50 + (i * 10),
                salary=150 + (i * 20),
                from_location=f'نقطة {i+1}',
                to_location=f'وجهة {i+1}',
                odometer_start=50000 + (i * 1000),
                odometer_end=50500 + (i * 1000),
                fuel_liters=10 + (i * 2),
                fuel_cost=50 + (i * 10),
                advance_amount=50 + (i * 20),
                expenses=20 + (i * 5)
            )
        
        print(f"   ✅ تم إضافة 3 رحلات فرعية")
        print(f"   - إجمالي المسافة: {journey.legs.aggregate(models.Sum('distance_km'))['distance_km__sum']} كم")
        print(f"   - إجمالي رواتب الرحلات: {journey.legs.aggregate(models.Sum('salary'))['salary__sum']} ج.م")
        
        # Step 3: Show current state
        print(f"\n📊 حالة الجولة بعد إضافة الرحلات الفرعية:")
        print(f"   - حالة الجولة: {journey.status}")
        print(f"   - عدد الرحلات الفرعية: {journey.legs.count()}")
        print(f"   - زر 'إضافة رحلة فرعية': ✅ نشط (لأن الجولة نشطة)")
        
        # Step 4: Close the journey
        print(f"\n🔒 الخطوة 3: إغلاق الجولة نهائياً...")
        
        # Calculate totals
        total_legs_salary = journey.legs.aggregate(models.Sum('salary'))['salary__sum'] or 0
        total_advances = journey.advances.aggregate(models.Sum('amount'))['amount__sum'] or 0
        total_expenses = journey.legs.aggregate(models.Sum('expenses'))['expenses__sum'] or 0
        
        # Final salary calculation
        base_salary = 1000  # From route/company
        final_salary = base_salary + total_legs_salary - total_advances - total_expenses
        
        # Update journey
        journey.status = 'completed'
        journey.end_date = django.utils.timezone.now()
        journey.calculated_final_salary = final_salary
        journey.save()
        
        # Update driver and vehicle
        journey.driver.driverprofile.status = 'available'
        journey.driver.driverprofile.save()
        
        journey.vehicle.status = 'in_garage'
        journey.vehicle.save()
        
        print(f"   ✅ تم إغلاق الجولة: {journey.journey_number}")
        print(f"   - الراتب النهائي المحسوب: {final_salary} ج.م")
        print(f"   - تاريخ الإغلاق: {journey.end_date}")
        
        # Step 5: Show final state
        print(f"\n📊 الحالة النهائية:")
        print(f"   - حالة الجولة: {journey.status}")
        print(f"   - حالة السائق: {journey.driver.driverprofile.status}")
        print(f"   - حالة المركبة: {journey.vehicle.status}")
        print(f"   - زر 'إضافة رحلة فرعية': ❌ غير نشط (لأن الجولة مكتملة)")
        
        print(f"\n🎯 ملخص العملية:")
        print(f"   - تم بدء جولة جديدة")
        print(f"   - تم إضافة 3 رحلات فرعية")
        print(f"   - تم إغلاق الجولة نهائياً")
        print(f"   - تم تحديث حالات السائق والمركبة")
        
    except Exception as e:
        print(f"❌ خطأ في سير العملية: {str(e)}")

def test_api_workflow():
    """Test the same workflow through API"""
    print("\n\n🌐 اختبار سير العمل عبر API")
    print("=" * 60)
    
    base_url = "http://127.0.0.1:8000/api"
    
    try:
        # Login
        login_response = requests.post(f"{base_url}/auth/login/", json={
            'username': 'admin',
            'password': 'admin'
        })
        
        if login_response.status_code != 200:
            print("❌ فشل تسجيل الدخول")
            return
        
        token = login_response.json().get('token')
        headers = {'Authorization': f'Token {token}'}
        
        print("   ✅ تم تسجيل الدخول بنجاح")
        
        # Get available resources
        drivers_res = requests.get(f"{base_url}/auth/drivers/", headers=headers)
        vehicles_res = requests.get(f"{base_url}/vehicles/available/", headers=headers)
        
        if drivers_res.status_code == 200 and vehicles_res.status_code == 200:
            drivers = drivers_res.json()['results']
            vehicles = vehicles_res.json()
            
            if not drivers or not vehicles:
                print("❌ لا توجد موارد متاحة")
                return
            
            # Start journey
            start_data = {
                'driver': drivers[0]['user']['id'],
                'vehicle': vehicles[0]['id'],
                'branch': 1,  # Assuming first branch
                'company': 1,  # Assuming first company
                'route': 1,  # Assuming first route
                'night_allowance_rate': 150,
                'advance': 0
            }
            
            start_response = requests.post(f"{base_url}/journeys/start/", json=start_data, headers=headers)
            
            if start_response.status_code == 201:
                journey = start_response.json()
                print(f"   ✅ تم بدء الجولة: {journey['journey_number']}")
                
                # Add a leg
                leg_data = {
                    'distance_km': 50,
                    'salary': 200,
                    'from_location': 'القاهرة',
                    'to_location': 'الجيزة',
                    'trip_type': 'company',
                    'odometer_start': 50000,
                    'odometer_end': 50050,
                    'fuel_liters': 10,
                    'fuel_cost': 50,
                    'advance_amount': 50,
                    'expenses': 20
                }
                
                leg_response = requests.post(f"{base_url}/journeys/{journey['id']}/legs/", json=leg_data, headers=headers)
                
                if leg_response.status_code == 201:
                    print("   ✅ تم إضافة رحلة فرعية")
                    
                    # Close journey
                    close_data = {
                        'final_salary': 1200,
                        'driver_status': 'available',
                        'vehicle_status': 'in_garage'
                    }
                    
                    close_response = requests.post(f"{base_url}/journeys/{journey['id']}/end/", json=close_data, headers=headers)
                    
                    if close_response.status_code == 200:
                        print("   ✅ تم إغلاق الجولة نهائياً")
                        print("\n🎉 تم اختبار سير عمل الجولة بنجاح عبر API!")
                    else:
                        print(f"   ❌ فشل إغلاق الجولة: {close_response.status_code}")
                else:
                    print(f"   ❌ فشل إضافة الرحلة الفرعية: {leg_response.status_code}")
            else:
                print(f"   ❌ فشل بدء الجولة: {start_response.status_code}")
        else:
            print("❌ فشل جلب الموارد المتاحة")
            
    except Exception as e:
        print(f"❌ خطأ في اختبار API: {str(e)}")

if __name__ == '__main__':
    # Test database workflow
    test_complete_workflow()
    
    # Test API workflow
    test_api_workflow()
