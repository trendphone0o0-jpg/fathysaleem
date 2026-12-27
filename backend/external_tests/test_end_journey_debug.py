#!/usr/bin/env python
"""
اختبار API إنهاء الجولة
Test end journey API and debug errors
"""

import os
import django
import requests
import json
from datetime import datetime, timedelta

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.journeys.models import Journey
from apps.authentication.models import User, DriverProfile

def test_end_journey_api():
    """اختبار API إنهاء الجولة"""
    print("=" * 60)
    print("🧪 اختبار API إنهاء الجولة")
    print("=" * 60)
    
    try:
        # الحصول على جولة نشطة
        journey = Journey.objects.filter(status__in=['on_way', 'created']).first()
        
        if not journey:
            print("⚠️ لا توجد جولات نشطة للاختبار")
            # إنشاء جولة تجريبية
            driver = User.objects.filter(driver_profile__isnull=False).first()
            vehicle_id = 1
            branch_id = 1
            
            if not driver:
                print("❌ لا يوجد سائق للاختبار")
                return False
            
            print(f"\n📝 إنشاء جولة تجريبية للسائق: {driver.username}")
            journey = Journey.objects.create(
                journey_number=f"TEST-{datetime.now().timestamp()}",
                driver=driver,
                vehicle_id=vehicle_id,
                branch_id=branch_id,
                status='on_way',
                created_by=driver
            )
            print(f"✅ تم إنشاء الجولة: {journey.journey_number}")
        
        print(f"\n📋 بيانات الجولة:")
        print(f"   ID: {journey.id}")
        print(f"   الرقم: {journey.journey_number}")
        print(f"   الحالة: {journey.status}")
        print(f"   السائق: {journey.driver.username}")
        
        # البيانات المراد إرسالها
        end_data = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'maintenance_notes': '',
            'defect_type': '',
            'leave_end_date': None
        }
        
        print(f"\n📤 البيانات المرسلة:")
        print(json.dumps(end_data, indent=2, ensure_ascii=False))
        
        # اختبار API محليّاً
        from apps.journeys.serializers import EndJourneySerializer
        serializer = EndJourneySerializer(data=end_data)
        
        if serializer.is_valid():
            print(f"\n✅ البيانات صحيحة!")
            print(f"   Validated data: {serializer.validated_data}")
        else:
            print(f"\n❌ خطأ في البيانات:")
            print(json.dumps(serializer.errors, indent=2, ensure_ascii=False))
            return False
        
        # محاولة إنهاء الجولة
        print(f"\n🔄 محاولة إنهاء الجولة...")
        from apps.journeys.views import end_journey
        from rest_framework.test import APIRequestFactory
        from rest_framework.request import Request
        
        factory = APIRequestFactory()
        django_request = factory.post(
            f'/journeys/{journey.id}/end/',
            end_data,
            format='json'
        )
        
        # Add user to request
        admin_user = User.objects.filter(is_staff=True).first()
        if not admin_user:
            admin_user = User.objects.first()
        
        django_request.user = admin_user
        drf_request = Request(django_request)
        
        response = end_journey(drf_request, journey_id=journey.id)
        
        print(f"\n📊 Response Status: {response.status_code}")
        print(f"   Response Data: {response.data}")
        
        if response.status_code == 200:
            print(f"\n✅ تم إنهاء الجولة بنجاح!")
            return True
        else:
            print(f"\n❌ فشل إنهاء الجولة!")
            return False
            
    except Exception as e:
        print(f"\n❌ حدث خطأ: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_end_journey_api()
