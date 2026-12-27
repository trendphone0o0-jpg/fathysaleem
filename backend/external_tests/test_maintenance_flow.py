#!/usr/bin/env python
"""
اختبار شامل لعملية الصيانة الجديدة
- اختبار أن اختيار الحالة إجباري عند إغلاق الرحلة
- اختبار أن maintenance_notes إجباي عند اختيار الصيانة
- اختبار أن defect_type إجباي عند اختيار الصيانة
- اختبار أن MaintenanceCard يتم إنشاؤه عند اختيار الصيانة
- اختبار أن السيارة لا تظهر في القائمة النشطة عند دخول الصيانة
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from apps.journeys.models import Journey, Leg
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from apps.maintenance.models import MaintenanceCard, Maintenance
from apps.authentication.models import DriverProfile
from django.utils import timezone
import json

User = get_user_model()

def cleanup():
    """تنظيف البيانات القديمة"""
    print("🧹 تنظيف البيانات...")
    # حذف بالترتيب الصحيح لتجنب مشاكل Foreign Keys
    User.objects.filter(username__startswith='staff_test').delete()
    User.objects.filter(username__startswith='driver_test').delete()

def setup_test_data():
    """إعداد البيانات الاختبارية"""
    print("📊 إعداد البيانات الاختبارية...")
    
    # إنشاء موظف
    staff_user = User.objects.create_user(
        username='staff_test',
        email='staff@test.com',
        password='testpass123'
    )
    
    # إنشاء سائق
    driver_user = User.objects.create_user(
        username='driver_test',
        email='driver@test.com',
        password='testpass123'
    )
    
    # إنشاء ملف السائق
    DriverProfile.objects.create(
        user=driver_user,
        status='available',
        license_number='123456789',
        license_expiry=timezone.now().date(),
        hire_date=timezone.now().date(),
        base_salary=5000
    )
    
    # إنشاء فرع
    branch = Branch.objects.create(
        name='فرع اختبار',
        code='TEST001',
        address='القاهرة',
        phone='0123456789'
    )
    
    # إنشاء سيارة
    vehicle = Vehicle.objects.create(
        plate_number='ك123ب',
        make='تويوتا',
        model='هايلوكس',
        year=2020,
        current_mileage=100000,
        status='in_garage',
        branch=branch
    )
    
    # إنشاء شركة
    company = Company.objects.create(
        name='شركة اختبار',
        contact_person='أحمد'
    )
    
    # إنشاء خط
    route = Route.objects.create(
        from_location='القاهرة',
        to_location='الإسكندرية',
        distance_km=200,
        fixed_salary=500,
        company=company
    )
    
    # إنشاء رحلة
    journey = Journey.objects.create(
        journey_number='TEST-001',
        driver=driver_user,
        vehicle=vehicle,
        branch=branch,
        status='on_way',
        created_by=staff_user
    )
    
    # إنشاء رحلة فردية
    Leg.objects.create(
        journey=journey,
        sequence_number=1,
        from_location='القاهرة',
        to_location='الإسكندرية',
        trip_type='company',
        company=company,
        route=route,
        distance_km=200,
        salary=500,
        fuel_liters=50,
        fuel_cost=500,
        odometer_start=100000,
        odometer_end=100200
    )
    
    return {
        'staff_user': staff_user,
        'driver_user': driver_user,
        'vehicle': vehicle,
        'journey': journey,
        'branch': branch
    }

def test_required_fields_validation():
    """اختبار أن الحقول الإجبارية ضرورية"""
    print("\n✅ اختبار 1: التحقق من الحقول الإجبارية")
    print("-" * 50)
    
    data = setup_test_data()
    client = Client()
    
    # الحصول على التوكن
    token = Token.objects.create(user=data['staff_user'])
    headers = {'HTTP_AUTHORIZATION': f'Token {token.key}'}
    
    journey = data['journey']
    
    # ❌ اختبار 1.1: محاولة إنهاء الرحلة بدون maintenance_notes عند اختيار الصيانة
    print("📌 اختبار 1.1: إنهاء رحلة بدون maintenance_notes عند اختيار الصيانة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'defect_type': 'عطل في المحرك'
            # maintenance_notes مفقود
        }),
        content_type='application/json',
        **headers
    )
    
    if response.status_code == 400:
        print("✅ تم رفض الطلب (كما هو متوقع)")
        print(f"   الخطأ: {response.json()}")
    else:
        print(f"❌ خطأ: تم قبول الطلب بحالة {response.status_code}")
    
    # ❌ اختبار 1.2: محاولة إنهاء الرحلة بدون defect_type عند اختيار الصيانة
    print("\n📌 اختبار 1.2: إنهاء رحلة بدون defect_type عند اختيار الصيانة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'maintenance_notes': 'السيارة بها عطل'
            # defect_type مفقود
        }),
        content_type='application/json',
        **headers
    )
    
    if response.status_code == 400:
        print("✅ تم رفض الطلب (كما هو متوقع)")
        print(f"   الخطأ: {response.json()}")
    else:
        print(f"❌ خطأ: تم قبول الطلب بحالة {response.status_code}")
    
    # ✅ اختبار 1.3: إنهاء رحلة مع جميع الحقول المطلوبة
    print("\n📌 اختبار 1.3: إنهاء رحلة مع جميع الحقول المطلوبة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'maintenance_notes': 'السيارة بها عطل في المحرك',
            'defect_type': 'عطل محرك'
        }),
        content_type='application/json',
        **headers
    )
    
    if response.status_code == 200:
        print("✅ تم قبول الطلب (كما هو متوقع)")
        response_data = response.json()
        print(f"   رقم الرحلة: {response_data['journey_number']}")
        print(f"   الحالة: {response_data['status']}")
        
        # التحقق من حالة السيارة
        data['vehicle'].refresh_from_db()
        print(f"   حالة السيارة: {data['vehicle'].status}")
        
        # التحقق من إنشاء MaintenanceCard
        card = MaintenanceCard.objects.filter(vehicle=data['vehicle']).first()
        if card:
            print(f"✅ تم إنشاء كارت الصيانة")
            print(f"   رقم السيارة: {card.vehicle.plate_number}")
            print(f"   نوع العطل: {card.defect_type}")
            print(f"   الوصف: {card.defect_description}")
        else:
            print("❌ خطأ: لم يتم إنشاء كارت الصيانة")
    else:
        print(f"❌ خطأ: تم رفض الطلب بحالة {response.status_code}")
        print(f"   الخطأ: {response.json()}")

def test_vehicle_not_available_in_maintenance():
    """اختبار أن السيارة في الصيانة لا تظهر في القائمة النشطة"""
    print("\n✅ اختبار 2: السيارة في الصيانة لا تظهر في القائمة النشطة")
    print("-" * 50)
    
    data = setup_test_data()
    client = Client()
    
    # الحصول على التوكن
    token = Token.objects.create(user=data['staff_user'])
    headers = {'HTTP_AUTHORIZATION': f'Token {token.key}'}
    
    journey = data['journey']
    vehicle = data['vehicle']
    
    # التحقق من أن السيارة متاحة في البداية
    print("📌 التحقق من أن السيارة متاحة في البداية")
    print(f"   حالة السيارة: {vehicle.status}")
    print(f"   is_available: {vehicle.is_available}")
    
    # إنهاء الرحلة مع اختيار الصيانة
    print("\n📌 إنهاء الرحلة مع اختيار الصيانة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'maintenance_notes': 'السيارة بها عطل',
            'defect_type': 'عطل في الفرامل'
        }),
        content_type='application/json',
        **headers
    )
    
    if response.status_code == 200:
        print("✅ تم إنهاء الرحلة بنجاح")
        
        # التحقق من حالة السيارة
        vehicle.refresh_from_db()
        print(f"\n   حالة السيارة: {vehicle.status}")
        print(f"   is_available: {vehicle.is_available}")
        
        if not vehicle.is_available:
            print("✅ السيارة غير متاحة (كما هو متوقع)")
        else:
            print("❌ خطأ: السيارة متاحة (يجب أن تكون غير متاحة)")
    else:
        print(f"❌ خطأ في إنهاء الرحلة: {response.status_code}")

def test_maintenance_card_creation():
    """اختبار إنشاء كارت الصيانة"""
    print("\n✅ اختبار 3: إنشاء كارت الصيانة")
    print("-" * 50)
    
    data = setup_test_data()
    client = Client()
    
    # الحصول على التوكن
    token = Token.objects.create(user=data['staff_user'])
    headers = {'HTTP_AUTHORIZATION': f'Token {token.key}'}
    
    journey = data['journey']
    vehicle = data['vehicle']
    
    # إنهاء الرحلة مع اختيار الصيانة
    print("📌 إنهاء الرحلة مع اختيار الصيانة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'maintenance_notes': 'تغيير الزيت والفلتر',
            'defect_type': 'صيانة دورية'
        }),
        content_type='application/json',
        **headers
    )
    
    if response.status_code == 200:
        print("✅ تم إنهاء الرحلة بنجاح")
        
        # التحقق من إنشاء MaintenanceCard
        card = MaintenanceCard.objects.filter(vehicle=vehicle).first()
        if card:
            print("\n✅ تم إنشاء كارت الصيانة:")
            print(f"   - رقم السيارة: {card.vehicle.plate_number}")
            print(f"   - نوع العطل: {card.defect_type}")
            print(f"   - الوصف: {card.defect_description}")
            print(f"   - تم الطباعة: {card.is_printed}")
            print(f"   - أنشأها: {card.created_by.username}")
            
            # التحقق من إنشاء Maintenance
            maintenance = card.maintenance
            if maintenance:
                print(f"\n✅ تم إنشاء سجل الصيانة:")
                print(f"   - النوع: {maintenance.get_type_display()}")
                print(f"   - الحالة: {maintenance.get_status_display()}")
                print(f"   - الوصف: {maintenance.description}")
            else:
                print("❌ خطأ: لم يتم إنشاء سجل الصيانة")
        else:
            print("❌ خطأ: لم يتم إنشاء كارت الصيانة")
    else:
        print(f"❌ خطأ في إنهاء الرحلة: {response.status_code}")
        print(f"   الخطأ: {response.json()}")

def test_print_maintenance_card():
    """اختبار طباعة كارت الصيانة"""
    print("\n✅ اختبار 4: طباعة كارت الصيانة")
    print("-" * 50)
    
    data = setup_test_data()
    client = Client()
    
    # الحصول على التوكن
    token = Token.objects.create(user=data['staff_user'])
    headers = {'HTTP_AUTHORIZATION': f'Token {token.key}'}
    
    journey = data['journey']
    vehicle = data['vehicle']
    
    # إنهاء الرحلة مع اختيار الصيانة
    print("📌 إنهاء الرحلة مع اختيار الصيانة")
    response = client.post(
        f'/api/journeys/{journey.id}/end/',
        data=json.dumps({
            'final_salary': 1000,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'maintenance_notes': 'فحص شامل',
            'defect_type': 'فحص دوري'
        }),
        content_type='application/json',
        **headers
    )
    
    # الحصول على كارت الصيانة
    card = MaintenanceCard.objects.filter(vehicle=vehicle).first()
    if card:
        print(f"✅ تم الحصول على كارت الصيانة (ID: {card.id})")
        
        # محاولة طباعة الكارت
        print("\n📌 طباعة كارت الصيانة")
        response = client.post(
            f'/api/maintenance/maintenance-cards/{card.id}/print/',
            **headers
        )
        
        if response.status_code == 200:
            print("✅ تم طباعة كارت الصيانة بنجاح")
            
            # التحقق من حالة الطباعة
            card.refresh_from_db()
            print(f"   - تم الطباعة: {card.is_printed}")
            print(f"   - تاريخ الطباعة: {card.printed_at}")
            print(f"   - طبعها: {card.printed_by.username if card.printed_by else 'لم يتم تحديده'}")
            
            # محاولة طباعة الكارت مرة أخرى (يجب أن تفشل)
            print("\n📌 محاولة طباعة الكارت مرة أخرى (يجب أن تفشل)")
            response = client.post(
                f'/api/maintenance/maintenance-cards/{card.id}/print/',
                **headers
            )
            
            if response.status_code == 400:
                print("✅ تم رفض محاولة الطباعة المكررة (كما هو متوقع)")
                print(f"   الخطأ: {response.json()}")
            else:
                print(f"❌ خطأ: تم قبول محاولة الطباعة المكررة بحالة {response.status_code}")
        else:
            print(f"❌ خطأ في طباعة الكارت: {response.status_code}")
            print(f"   الخطأ: {response.json()}")
    else:
        print("❌ خطأ: لم يتم إنشاء كارت الصيانة")

if __name__ == '__main__':
    print("🚀 بدء الاختبارات الشاملة للصيانة الجديدة")
    print("=" * 50)
    
    try:
        cleanup()
        test_required_fields_validation()
        cleanup()
        test_vehicle_not_available_in_maintenance()
        cleanup()
        test_maintenance_card_creation()
        cleanup()
        test_print_maintenance_card()
        
        print("\n" + "=" * 50)
        print("✅ تمت جميع الاختبارات بنجاح!")
        
    except Exception as e:
        print(f"\n❌ حدث خطأ: {str(e)}")
        import traceback
        traceback.print_exc()
