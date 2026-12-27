#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
اختبار شامل لإنهاء الجولة مع Authentication
"""

import os
import sys
import django
import requests
import json

# Fix encoding for Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.journeys.models import Journey
from apps.authentication.models import User
from rest_framework.authtoken.models import Token

def test_with_token():
    """اختبار مع token صحيح"""
    print("=" * 60)
    print("TEST: اختبار إنهاء الجولة مع Authentication")
    print("=" * 60)
    
    try:
        # الحصول على جولة نشطة
        journey = Journey.objects.filter(status__in=['on_way', 'created']).first()
        
        if not journey:
            print("WARNING: لا توجد جولات نشطة")
            return
        
        # الحصول على user وtoken
        user = journey.driver
        token, created = Token.objects.get_or_create(user=user)
        
        print(f"\nUSER: {user.username}")
        print(f"   User ID: {user.id}")
        print(f"   Token: {token.key[:20]}...")
        print(f"   Token Created: {created}")
        
        print(f"\nJOURNEY:")
        print(f"   ID: {journey.id}")
        print(f"   Number: {journey.journey_number}")
        print(f"   Status: {journey.status}")
        
        # البيانات
        end_data = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'maintenance_notes': '',
            'defect_type': '',
            'leave_end_date': None
        }
        
        print(f"\nDATA:")
        print(json.dumps(end_data, indent=2, ensure_ascii=False))
        
        # الطلب مع Token
        url = f'http://127.0.0.1:8000/api/journeys/{journey.id}/end/'
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Token {token.key}'
        }
        
        print(f"\nREQUEST:")
        print(f"   URL: POST {url}")
        print(f"   Auth: Token {token.key[:20]}...")
        
        try:
            response = requests.post(url, json=end_data, headers=headers, timeout=10)
            
            print(f"\nRESPONSE:")
            print(f"   Status: {response.status_code}")
            
            # محاولة print الـ response
            try:
                resp_json = response.json()
                print(f"   Body:")
                print(json.dumps(resp_json, indent=2, ensure_ascii=False))
            except:
                print(f"   Text: {response.text}")
            
            if response.status_code == 200:
                print(f"\nSUCCESS: تم إنهاء الجولة بنجاح!")
            else:
                print(f"\nERROR: فشل إنهاء الجولة")
                print(f"   Status code: {response.status_code}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"CONNECTION ERROR: {e}")
            print("تأكد من أن Backend يعمل على http://127.0.0.1:8000")
            
    except Exception as e:
        print(f"\nEXCEPTION: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_with_token()
