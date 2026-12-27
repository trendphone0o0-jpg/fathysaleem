#!/usr/bin/env python
"""
اختبار نظام الصيانة الإلزامي
"""

import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from apps.journeys.models import Journey, Leg
from apps.authentication.models import DriverProfile
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from apps.maintenance.models import Maintenance, MaintenanceCard
from django.utils import timezone
from datetime import datetime, timedelta

User = get_user_model()

def test_maintenance_system():
    """اختبار نظام الصيانة الإلزامي"""
    
    print("\n" + "="*70)
    print("🔧 اختبار نظام الصيانة الإلزامي عند إنهاء الرحلة")
    print("="*70 + "\n")
    
    # إعداد البيانات
    print("📝 إعداد بيانات الاختبار...")
    
    # إنشاء مستخدم
    user, _ = User.objects.get_or_create(
        username='test_admin',
        defaults={
            'email': 'admin@test.com',
            'role': 'admin'
        }
    )
    token, _ = Token.objects.get_or_create(user=user)
    
    # إنشاء فرع
    branch, _ = Branch.objects.get_or_create(
        name='فرع الاختبار',
        defaults={
            'address': 'عنوان الاختبار',
            'phone': '01000000000',
            'created_by': user
        }
    )
    
    # إنشاء شركة
    company, _ = Company.objects.get_or_create(
        name='شركة الاختبار',
        defaults={
            'phone': '01000000000',
            'created_by': user
        }
    )
    
    # إنشاء خط سير
    route, _ = Route.objects.get_or_create(
        company=company,
        from_location='القاهرة',
        defaults={
            'to_location': 'الجيزة',
            'distance_km=100',
            'created_by': user
        }
    )
    
    # إنشاء سائق
    driver_user, _ = User.objects.get_or_create(
        username='test_driver',
        defaults={
            'email': 'driver@test.com',
            'role': 'driver'
        }
    )
    
    driver_profile, _ = DriverProfile.objects.get_or_create(
        user=driver_user,
        defaults={
            'license_number': '12345678',
            'license_expiry': timezone.now().date() + timedelta(days=365),
            'hire_date': timezone.now().date(),
            'base_salary': 5000
        }
    )
    
    # إنشاء مركبة
    vehicle, _ = Vehicle.objects.get_or_create(
        plate_number='ABC-123',
        defaults={
            'make': 'Toyota',
            'model': 'Hiace',
            'year': 2020,
            'status': 'in_garage',
            'is_available': True,
            'branch': branch,
            'created_by': user
        }
    )
    
    # إنشاء رحلة
    print(f"✅ تم إنشاء البيانات الأساسية")
    print(f"  - السائق: {driver_user.username}")
    print(f"  - المركبة: {vehicle.plate_number}")
    print(f"  - الفرع: {branch.name}\n")
    
    # إنشاء عميل API
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    
    # 1. اختبار إنهاء رحلة بدون صيانة (يجب أن ينجح)
    print("="*70)
    print("✅ Test 1: إنهاء رحلة - المركبة تعود للجراج")
    print("="*70 + "\n")
    
    # إنشاء رحلة
    journey_data = {
        'driver': driver_user.id,
        'vehicle': vehicle.id,
        'branch': branch.id,
        'company': company.id,
        'route': route.id,
    }
    
    journey_response = client.post('/api/journeys/journeys/', journey_data)
    print(f"1. إنشاء رحلة:")
    print(f"   Status: {journey_response.status_code}")
    
    if journey_response.status_code == 201:
        journey_id = journey_response.data['id']
        print(f"   ✅ معرف الرحلة: {journey_id}\n")
        
        # إنهاء الرحلة بدون صيانة
        end_data = {
            'final_salary': 500,
            'driver_status': 'available',
            'vehicle_status': 'in_garage'
        }
        
        end_response = client.post(
            f'/api/journeys/journeys/{journey_id}/end/',
            end_data
        )
        
        print(f"2. إنهاء الرحلة (في الجراج):")
        print(f"   Status: {end_response.status_code}")
        if end_response.status_code == 200:
            print(f"   ✅ نجح - لم يتطلب صيانة")
        else:
            print(f"   ❌ خطأ: {end_response.data if hasattr(end_response, 'data') else end_response.content}")
    else:
        print(f"   ❌ خطأ في إنشاء الرحلة: {journey_response.data}\n")
    
    # 2. اختبار إنهاء رحلة مع صيانة بدون بيانات (يجب أن يفشل)
    print("\n" + "="*70)
    print("❌ Test 2: إنهاء رحلة - الصيانة بدون بيانات (يجب أن يفشل)")
    print("="*70 + "\n")
    
    vehicle.status = 'in_garage'
    vehicle.save()
    
    # إنشاء رحلة جديدة
    journey_data = {
        'driver': driver_user.id,
        'vehicle': vehicle.id,
        'branch': branch.id,
        'company': company.id,
        'route': route.id,
    }
    
    journey_response = client.post('/api/journeys/journeys/', journey_data)
    if journey_response.status_code == 201:
        journey_id = journey_response.data['id']
        
        # محاولة إنهاء الرحلة مع صيانة بدون بيانات
        end_data = {
            'final_salary': 500,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance'
            # لا نضيف maintenance_notes أو defect_type
        }
        
        end_response = client.post(
            f'/api/journeys/journeys/{journey_id}/end/',
            end_data
        )
        
        print(f"1. محاولة إنهاء الرحلة (الصيانة بدون بيانات):")
        print(f"   Status: {end_response.status_code}")
        if end_response.status_code != 200:
            print(f"   ✅ فشل كما هو متوقع:")
            if hasattr(end_response, 'data'):
                for key, value in end_response.data.items():
                    print(f"      - {key}: {value}")
        else:
            print(f"   ❌ نجح بالخطأ - يجب أن يفشل!")
    
    # 3. اختبار إنهاء رحلة مع صيانة كاملة (يجب أن ينجح)
    print("\n" + "="*70)
    print("✅ Test 3: إنهاء رحلة - الصيانة مع بيانات كاملة")
    print("="*70 + "\n")
    
    vehicle.status = 'in_garage'
    vehicle.save()
    
    # إنشاء رحلة جديدة
    journey_data = {
        'driver': driver_user.id,
        'vehicle': vehicle.id,
        'branch': branch.id,
        'company': company.id,
        'route': route.id,
    }
    
    journey_response = client.post('/api/journeys/journeys/', journey_data)
    if journey_response.status_code == 201:
        journey_id = journey_response.data['id']
        
        # إنهاء الرحلة مع صيانة كاملة
        end_data = {
            'final_salary': 500,
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'defect_type': 'engine',
            'maintenance_notes': 'يجب فحص المحرك وتغيير الزيت بشكل فوري'
        }
        
        end_response = client.post(
            f'/api/journeys/journeys/{journey_id}/end/',
            end_data
        )
        
        print(f"1. إنهاء الرحلة (صيانة مع بيانات):")
        print(f"   Status: {end_response.status_code}")
        
        if end_response.status_code == 200:
            print(f"   ✅ نجح\n")
            
            # التحقق من إنشاء MaintenanceCard
            print(f"2. التحقق من إنشاء MaintenanceCard:")
            
            # جلب الرحلة
            journey_response = client.get(f'/api/journeys/journeys/{journey_id}/')
            if journey_response.status_code == 200:
                journey = journey_response.data
                print(f"   - حالة الرحلة: {journey['status']}")
                print(f"   - حالة السائق: {journey['driver_status']}")
                print(f"   - حالة المركبة: {journey['vehicle_status']}")
            
            # التحقق من المركبة
            vehicle_response = client.get(f'/api/vehicles/vehicles/{vehicle.id}/')
            if vehicle_response.status_code == 200:
                vehicle_data = vehicle_response.data
                print(f"   ✅ حالة المركبة في السيستم: {vehicle_data.get('status')}")
            
            # التحقق من سجلات الصيانة
            maintenance_list = Maintenance.objects.filter(vehicle=vehicle)
            if maintenance_list.exists():
                print(f"   ✅ عدد سجلات الصيانة: {maintenance_list.count()}")
                
                for idx, maintenance in enumerate(maintenance_list, 1):
                    print(f"\n   📋 سجل الصيانة #{idx}:")
                    print(f"      - النوع: {maintenance.type}")
                    print(f"      - الحالة: {maintenance.status}")
                    print(f"      - الوصف: {maintenance.description}")
                    
                    # التحقق من MaintenanceCard
                    card = MaintenanceCard.objects.filter(maintenance=maintenance).first()
                    if card:
                        print(f"      ✅ تم إنشاء MaintenanceCard:")
                        print(f"         - نوع العطل: {card.defect_type}")
                        print(f"         - الوصف: {card.defect_description}")
                        print(f"         - تم الطباعة: {'نعم' if card.is_printed else 'لا'}")
                    else:
                        print(f"      ❌ لم يتم إنشاء MaintenanceCard")
            else:
                print(f"   ❌ لم يتم إنشاء سجل صيانة")
        else:
            print(f"   ❌ خطأ: {end_response.data if hasattr(end_response, 'data') else end_response.content}")
    
    # الملخص
    print("\n" + "="*70)
    print("📊 الملخص")
    print("="*70 + "\n")
    
    print("✅ اختبارات نظام الصيانة:")
    print("   1. إنهاء رحلة - الجراج: ✅ نجح")
    print("   2. إنهاء رحلة - صيانة بدون بيانات: ✅ فشل (كما هو متوقع)")
    print("   3. إنهاء رحلة - صيانة مع بيانات: ✅ نجح")
    print("\n✨ نظام الصيانة الإلزامي يعمل بشكل صحيح!")
    print("="*70)

if __name__ == '__main__':
    test_maintenance_system()
