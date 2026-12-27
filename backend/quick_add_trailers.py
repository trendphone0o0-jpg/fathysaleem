#!/usr/bin/env python
"""اختبار سريع لإضافة مقطورة"""

import os
import django
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.vehicles.models import Trailer
from apps.branches.models import Branch
from apps.authentication.models import User

print("\n" + "="*60)
print("🚗 إضافة 3 مقاطير تجريبية")
print("="*60 + "\n")

branch = Branch.objects.first()
user = User.objects.first()

if not branch or not user:
    print("❌ لا توجد فروع أو مستخدمين!")
    exit(1)

trailers_data = [
    {
        'plate_number': '111111',
        'vin_number': 'WVW111111111XYZ99',
        'trailer_type': 'flatbed',
        'color': 'أحمر',
        'manufacture_year': 2020,
        'capacity_tons': 20.0,
    },
    {
        'plate_number': '222222',
        'vin_number': 'JTHB5C1C5A1111111',
        'trailer_type': 'container',
        'color': 'أزرق',
        'manufacture_year': 2021,
        'capacity_tons': 30.0,
    },
    {
        'plate_number': '333333',
        'vin_number': 'ZFAUJ11ABC1234567',
        'trailer_type': 'tanker',
        'color': 'أخضر',
        'manufacture_year': 2022,
        'capacity_tons': 25.0,
    }
]

for i, data in enumerate(trailers_data, 1):
    # تجنب التكرار إذا كانت موجودة بالفعل
    if Trailer.objects.filter(plate_number=data['plate_number']).exists():
        print(f"⚠️ {i}. المقطورة {data['plate_number']} موجودة بالفعل")
        continue
    
    # إضافة البيانات الإضافية
    data.update({
        'tare_weight': 5.0,
        'gross_weight': 25.0,
        'number_of_tyres': 8,
        'tyre_condition': 'good',
        'status': 'available',
        'condition_status': 'good',
        'insurance_expiry': (datetime.now().date() + timedelta(days=365)),
        'license_expiry': (datetime.now().date() + timedelta(days=365)),
        'branch': branch,
        'responsible_person': user,
        'notes': 'مقطورة تجريبية'
    })
    
    try:
        trailer = Trailer.objects.create(**data)
        print(f"✅ {i}. تم إضافة المقطورة:")
        print(f"      رقم اللوحة: {trailer.plate_number}")
        print(f"      VIN: {trailer.vin_number}")
        print(f"      النوع: {trailer.get_trailer_type_display()}")
    except Exception as e:
        print(f"❌ {i}. خطأ: {e}")

print("\n" + "="*60)
total = Trailer.objects.count()
print(f"✅ الإجمالي: {total} مقطورة")
print("="*60 + "\n")
