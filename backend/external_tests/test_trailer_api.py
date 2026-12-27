#!/usr/bin/env python
"""اختبار API لإضافة مقطورة عبر الـ REST API"""

import os
import django
import json
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.test import Client
from rest_framework.authtoken.models import Token
from apps.authentication.models import User
from apps.branches.models import Branch
from apps.vehicles.models import Trailer

print("\n" + "="*60)
print("🔌 اختبار API - إضافة مقطورة")
print("="*60 + "\n")

# 1. الحصول على Token
print("1️⃣ الحصول على Authentication Token...")
try:
    user = User.objects.first()
    token, created = Token.objects.get_or_create(user=user)
    print(f"✅ Token: {token.key[:20]}...")
except Exception as e:
    print(f"❌ خطأ: {e}")
    exit(1)

# 2. إنشاء عميل اختبار
client = Client()
headers = {
    'Authorization': f'Token {token.key}',
    'Content-Type': 'application/json',
}

# 3. الحصول على الفرع
print("\n2️⃣ البحث عن الفرع...")
try:
    branch = Branch.objects.first()
    if not branch:
        print("❌ لا توجد فروع!")
        exit(1)
    print(f"✅ الفرع: {branch.name} (ID: {branch.id})")
except Exception as e:
    print(f"❌ خطأ: {e}")
    exit(1)

# 4. تحضير بيانات المقطورة
print("\n3️⃣ تحضير بيانات المقطورة...")
tomorrow = (datetime.now().date() + timedelta(days=1)).isoformat()
trailer_data = {
    'plate_number': '654321',
    'vin_number': 'WVW111111111XYZ99',  # VIN صحيح: 17 حرف
    'trailer_type': 'container',
    'color': 'أزرق',
    'manufacture_year': 2021,
    'capacity_tons': 30.0,
    'tare_weight': 6.0,
    'gross_weight': 36.0,
    'number_of_tyres': 12,
    'tyre_condition': 'excellent',
    'status': 'available',
    'condition_status': 'excellent',
    'insurance_expiry': tomorrow,
    'license_expiry': tomorrow,
    'branch': branch.id,
    'notes': 'مقطورة حاوية للاختبار'
}

print(f"  البيانات:")
for key, value in trailer_data.items():
    print(f"    - {key}: {value}")

# 5. إرسال POST request
print("\n4️⃣ إرسال POST request...")
try:
    response = client.post(
        '/api/vehicles/trailers/',
        data=json.dumps(trailer_data),
        headers=headers,
        content_type='application/json'
    )
    
    print(f"   Status Code: {response.status_code}")
    
    if response.status_code in [201, 200]:
        result = json.loads(response.content)
        print(f"✅ تم الإنشاء بنجاح!")
        print(f"   ID: {result.get('id')}")
        print(f"   رقم اللوحة: {result.get('plate_number')}")
        print(f"   النوع: {result.get('trailer_type_display')}")
    else:
        print(f"❌ خطأ في الإنشاء!")
        try:
            error = json.loads(response.content)
            print(f"   الخطأ: {json.dumps(error, indent=2, ensure_ascii=False)}")
        except:
            print(f"   الخطأ: {response.content.decode('utf-8')}")
        exit(1)
        
except Exception as e:
    print(f"❌ خطأ في الطلب:")
    print(f"   {type(e).__name__}: {str(e)}")
    import traceback
    traceback.print_exc()
    exit(1)

# 6. التحقق من البيانات المحفوظة
print("\n5️⃣ التحقق من البيانات المحفوظة في قاعدة البيانات...")
try:
    saved_trailer = Trailer.objects.get(plate_number='654321')
    print(f"✅ المقطورة موجودة:")
    print(f"   رقم اللوحة: {saved_trailer.plate_number}")
    print(f"   الحالة: {saved_trailer.get_status_display()}")
    print(f"   الفرع: {saved_trailer.branch.name}")
except Exception as e:
    print(f"⚠️ تحذير: {e}")

# 7. الحصول على قائمة المقاطير
print("\n6️⃣ اختبار GET - الحصول على قائمة المقاطير...")
try:
    response = client.get(
        '/api/vehicles/trailers/',
        headers=headers
    )
    
    if response.status_code == 200:
        trailers = json.loads(response.content)
        print(f"✅ تم جلب {len(trailers)} مقطورة")
        for t in trailers:
            print(f"   - {t['plate_number']} ({t['trailer_type_display']})")
    else:
        print(f"❌ خطأ: {response.status_code}")
        print(f"   {response.content.decode('utf-8')}")
except Exception as e:
    print(f"❌ خطأ: {e}")

print("\n" + "="*60)
print("✅ اختبار API اكتمل!")
print("="*60 + "\n")
