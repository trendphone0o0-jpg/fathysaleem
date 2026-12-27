#!/usr/bin/env python
"""
اختبار شامل لتشخيص مشاكل API للسائقين والفروع وقطع الغيار
"""

import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from apps.authentication.models import DriverProfile
from django.utils import timezone

User = get_user_model()

def test_api_endpoints():
    """اختبار جميع endpoints المهمة"""
    
    print("\n" + "="*60)
    print("🔍 اختبار شامل لـ API Endpoints")
    print("="*60 + "\n")
    
    # إنشاء مستخدم اختبار
    print("📝 إعداد بيانات الاختبار...")
    user, created = User.objects.get_or_create(
        username='test_user',
        defaults={
            'email': 'test@example.com',
            'role': 'staff'
        }
    )
    
    # إنشاء token
    token, _ = Token.objects.get_or_create(user=user)
    
    # إنشاء driver
    driver_user, created = User.objects.get_or_create(
        username='test_driver',
        defaults={
            'email': 'driver@example.com',
            'role': 'driver'
        }
    )
    
    if created:
        try:
            DriverProfile.objects.create(
                user=driver_user,
                license_number='123456789',
                license_expiry=timezone.now().date(),
                hire_date=timezone.now().date(),
                base_salary=5000
            )
        except:
            pass
    
    print(f"✅ مستخدم الاختبار: {user.username}")
    print(f"✅ Token: {token.key[:20]}...")
    print(f"✅ السائق: {driver_user.username}\n")
    
    # إنشاء API client
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    
    # اختبار Endpoints
    endpoints = {
        '🔐 Authentication - Get Drivers': {
            'method': 'GET',
            'endpoint': '/api/auth/drivers/',
            'expected': 200
        },
        '🏢 Branches - Get Branches': {
            'method': 'GET',
            'endpoint': '/api/branches/',
            'expected': 200
        },
        '🚗 Vehicles - Get Vehicles': {
            'method': 'GET',
            'endpoint': '/api/vehicles/',
            'expected': 200
        },
        '🛠️ Spare Parts - Get Categories': {
            'method': 'GET',
            'endpoint': '/api/spare-parts/categories/',
            'expected': 200
        },
        '🛠️ Spare Parts - Get Suppliers': {
            'method': 'GET',
            'endpoint': '/api/spare-parts/suppliers/',
            'expected': 200
        },
        '🛠️ Spare Parts - Get Spare Parts': {
            'method': 'GET',
            'endpoint': '/api/spare-parts/spare-parts/',
            'expected': 200
        },
        '🛠️ Maintenance - Get Maintenance': {
            'method': 'GET',
            'endpoint': '/api/maintenance/maintenance/',
            'expected': 200
        },
    }
    
    print("\n" + "="*60)
    print("🌐 اختبار API Endpoints")
    print("="*60 + "\n")
    
    results = {}
    for name, config in endpoints.items():
        try:
            if config['method'] == 'GET':
                response = client.get(config['endpoint'])
            elif config['method'] == 'POST':
                response = client.post(config['endpoint'], {})
            
            status_code = response.status_code
            success = status_code == config['expected']
            status_icon = "✅" if success else "❌"
            
            results[name] = {
                'status': status_code,
                'expected': config['expected'],
                'success': success
            }
            
            print(f"{status_icon} {name}")
            print(f"   Status: {status_code} (Expected: {config['expected']})")
            
            if success:
                try:
                    data = response.json()
                    count = len(data) if isinstance(data, list) else data.get('results', len(data))
                    print(f"   ✅ البيانات المرجعة: صحيحة")
                except:
                    print(f"   ✅ الرد: صحيح")
            else:
                try:
                    error_data = response.json()
                    print(f"   ❌ الخطأ: {error_data}")
                except:
                    print(f"   ❌ الخطأ: {response.text[:200]}")
            print()
            
        except Exception as e:
            results[name] = {
                'status': 'ERROR',
                'expected': config['expected'],
                'success': False,
                'error': str(e)
            }
            print(f"❌ {name}")
            print(f"   خطأ: {str(e)}\n")
    
    # الملخص
    print("\n" + "="*60)
    print("📊 الملخص")
    print("="*60 + "\n")
    
    passed = sum(1 for r in results.values() if r.get('success'))
    total = len(results)
    
    print(f"✅ نجح: {passed}/{total}")
    print(f"❌ فشل: {total - passed}/{total}\n")
    
    # التوصيات
    print("="*60)
    print("💡 التوصيات")
    print("="*60 + "\n")
    
    failed_endpoints = [k for k, v in results.items() if not v.get('success')]
    
    if not failed_endpoints:
        print("✅ جميع الـ endpoints تعمل بشكل صحيح!")
        print("\n✨ يمكنك الآن استخدام التطبيق بدون مشاكل!")
    else:
        print("❌ هناك مشاكل في الـ endpoints التالية:\n")
        for endpoint in failed_endpoints:
            print(f"  • {endpoint}")
        
        print("\n📝 الخطوات الموصى بها:")
        print("  1. تأكد من أن Django server يعمل")
        print("  2. تحقق من CORS settings في settings.py")
        print("  3. تأكد من أن Token authentication مفعل")
        print("  4. تحقق من logs في Django server")
        print("  5. جرب: python manage.py migrate")
        print("  6. جرب: python manage.py collectstatic --noinput\n")
    
    print("="*60)
    print("\n")
    
    return passed == total

if __name__ == '__main__':
    success = test_api_endpoints()
    sys.exit(0 if success else 1)
