#!/usr/bin/env python
"""اختبار إضافة مقطورة جديدة"""

import os
import django
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.vehicles.models import Trailer
from apps.branches.models import Branch
from apps.authentication.models import User

print("\n" + "="*60)
print("🚗 اختبار إضافة مقطورة")
print("="*60 + "\n")

# 1. التحقق من الفرع
print("1️⃣ البحث عن فرع...")
try:
    branch = Branch.objects.first()
    if not branch:
        print("❌ لا توجد فروع!")
        exit(1)
    print(f"✅ الفرع: {branch.name}")
except Exception as e:
    print(f"❌ خطأ: {e}")
    exit(1)

# 2. التحقق من المستخدم
print("\n2️⃣ البحث عن مستخدم...")
try:
    user = User.objects.first()
    if not user:
        print("❌ لا يوجد مستخدمين!")
        exit(1)
    print(f"✅ المستخدم: {user.username}")
except Exception as e:
    print(f"❌ خطأ: {e}")
    exit(1)

# 3. محاولة إضافة مقطورة
print("\n3️⃣ إضافة مقطورة جديدة...")
try:
    tomorrow = datetime.now().date() + timedelta(days=1)
    
    trailer_data = {
        'plate_number': '123456',
        'vin_number': 'ABCDEFGH12345XYZ',
        'trailer_type': 'flatbed',
        'color': 'أحمر',
        'manufacture_year': 2020,
        'capacity_tons': 20.0,
        'tare_weight': 5.0,
        'gross_weight': 25.0,
        'number_of_tyres': 8,
        'tyre_condition': 'good',
        'status': 'available',
        'condition_status': 'good',
        'insurance_expiry': tomorrow,
        'license_expiry': tomorrow,
        'branch': branch,
        'responsible_person': user,
        'notes': 'مقطورة اختبار'
    }
    
    print(f"  البيانات المُرسلة:")
    for key, value in trailer_data.items():
        if key not in ['branch', 'responsible_person']:
            print(f"    - {key}: {value}")
    
    trailer = Trailer.objects.create(**trailer_data)
    print(f"✅ تم إنشاء المقطورة: {trailer}")
    print(f"   ID: {trailer.id}")
    print(f"   رقم اللوحة: {trailer.plate_number}")
    print(f"   VIN: {trailer.vin_number}")
    
except Exception as e:
    print(f"❌ خطأ في الإضافة:")
    print(f"   {type(e).__name__}: {str(e)}")
    import traceback
    traceback.print_exc()
    exit(1)

# 4. التحقق من البيانات المحفوظة
print("\n4️⃣ التحقق من البيانات المحفوظة...")
try:
    saved_trailer = Trailer.objects.get(id=trailer.id)
    print(f"✅ المقطورة موجودة في قاعدة البيانات:")
    print(f"   رقم اللوحة: {saved_trailer.plate_number}")
    print(f"   الحالة: {saved_trailer.get_status_display()}")
    print(f"   الفرع: {saved_trailer.branch.name}")
    print(f"   النوع: {saved_trailer.get_trailer_type_display()}")
except Exception as e:
    print(f"❌ خطأ: {e}")
    exit(1)

# 5. عدد المقاطير
print("\n5️⃣ إحصائيات المقاطير:")
try:
    total = Trailer.objects.count()
    available = Trailer.objects.filter(status='available').count()
    print(f"   الإجمالي: {total}")
    print(f"   المتاحة: {available}")
except Exception as e:
    print(f"❌ خطأ: {e}")

print("\n" + "="*60)
print("✅ اختبار النجاح!")
print("="*60 + "\n")
