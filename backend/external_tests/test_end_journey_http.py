#!/usr/bin/env python
"""
اختبار HTTP API إنهاء الجولة
Test end journey HTTP API
"""

import requests
import json
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.journeys.models import Journey
from apps.authentication.models import User

def test_end_journey_http():
    """اختبار HTTP API إنهاء الجولة"""
    print("=" * 60)
    print("🧪 اختبار HTTP API إنهاء الجولة")
    print("=" * 60)
    
    try:
        # الحصول على جولة نشطة
        journey = Journey.objects.filter(status__in=['on_way', 'created']).first()
        
        if not journey:
            print("⚠️ لا توجد جولات نشطة")
            return False
        
        # الحصول على token (إذا كان موجوداً)
        user = User.objects.first()
        
        print(f"\n📋 بيانات الجولة:")
        print(f"   ID: {journey.id}")
        print(f"   الرقم: {journey.journey_number}")
        print(f"   الحالة: {journey.status}")
        
        # البيانات
        end_data = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'maintenance_notes': '',
            'defect_type': '',
            'leave_end_date': None
        }
        
        print(f"\n📤 البيانات المرسلة:")
        print(json.dumps(end_data, indent=2, ensure_ascii=False))
        
        # إرسال الطلب
        url = f'http://127.0.0.1:8000/api/journeys/{journey.id}/end/'
        headers = {'Content-Type': 'application/json'}
        
        print(f"\n🌐 الطلب: POST {url}")
        
        try:
            response = requests.post(url, json=end_data, headers=headers, timeout=10)
            
            print(f"\n📊 Response Status: {response.status_code}")
            print(f"   Response Headers: {dict(response.headers)}")
            
            # محاولة print الـ response
            try:
                resp_json = response.json()
                print(f"   Response Body:")
                print(json.dumps(resp_json, indent=2, ensure_ascii=False))
            except:
                print(f"   Response Text: {response.text}")
            
            if response.status_code == 200:
                print(f"\n✅ تم إنهاء الجولة بنجاح!")
                return True
            else:
                print(f"\n❌ فشل إنهاء الجولة!")
                return False
                
        except requests.exceptions.ConnectionError as e:
            print(f"❌ فشل الاتصال: {e}")
            print("تأكد من أن Backend يعمل على http://127.0.0.1:8000")
            return False
            
    except Exception as e:
        print(f"\n❌ حدث خطأ: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_end_journey_http()
