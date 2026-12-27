#!/usr/bin/env python
"""أداة لتوليد VIN أرقام صحيحة وإضافة مقاطير جديدة"""

import os
import django
import random
import string
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.vehicles.models import Trailer
from apps.branches.models import Branch
from apps.authentication.models import User

# الأحرف المسموحة في VIN (بدون I, O, Q)
VALID_VIN_CHARS = 'ABCDEFGHJKLMNPRSTUVWXYZ0123456789'

def generate_vin():
    """توليد VIN رقم صحيح (17 حرف)"""
    return ''.join(random.choices(VALID_VIN_CHARS, k=17))

def generate_plate():
    """توليد رقم لوحة (6 أرقام)"""
    return str(random.randint(100000, 999999))

TRAILER_TYPES = [
    'flatbed', 'container', 'tanker', 'refrigerated',
    'platform', 'tipper', 'enclosed', 'livestock'
]

COLORS = [
    'أحمر', 'أزرق', 'أبيض', 'أسود', 'أخضر',
    'أصفر', 'برتقالي', 'رمادي', 'بنفسجي', 'وردي'
]

def create_trailer(data=None):
    """إنشاء مقطورة جديدة"""
    
    if data is None:
        data = {}
    
    # الحصول على الفرع والمستخدم
    branch = Branch.objects.first()
    user = User.objects.first()
    
    if not branch or not user:
        print("❌ لا توجد فروع أو مستخدمين!")
        return False
    
    # البيانات الافتراضية
    trailer_defaults = {
        'plate_number': generate_plate(),
        'vin_number': generate_vin(),
        'trailer_type': random.choice(TRAILER_TYPES),
        'color': random.choice(COLORS),
        'manufacture_year': random.randint(2010, 2023),
        'capacity_tons': round(random.uniform(10, 40), 2),
        'tare_weight': round(random.uniform(4, 8), 2),
        'gross_weight': round(random.uniform(25, 50), 2),
        'number_of_tyres': random.choice([8, 10, 12, 16]),
        'tyre_condition': random.choice(['excellent', 'good', 'fair']),
        'status': 'available',
        'condition_status': random.choice(['excellent', 'good', 'fair']),
        'insurance_expiry': (datetime.now().date() + timedelta(days=365)),
        'license_expiry': (datetime.now().date() + timedelta(days=365)),
        'branch': branch,
        'responsible_person': user,
        'notes': 'مقطورة تم إنشاؤها تلقائياً'
    }
    
    # دمج البيانات المخصصة
    trailer_defaults.update(data)
    
    try:
        trailer = Trailer.objects.create(**trailer_defaults)
        return trailer
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return False

def main():
    print("\n" + "="*60)
    print("🚗 أداة إضافة المقاطير")
    print("="*60 + "\n")
    
    print("القائمة:")
    print("1 - إضافة مقطورة واحدة (عشوائية)")
    print("2 - إضافة عدة مقاطير")
    print("3 - إضافة مقطورة مخصصة")
    print("4 - عرض قائمة المقاطير")
    print("5 - الخروج")
    print()
    
    choice = input("اختر (1-5): ").strip()
    
    if choice == '1':
        print("\n⏳ جاري إضافة مقطورة...")
        trailer = create_trailer()
        if trailer:
            print(f"✅ تم الإنشاء بنجاح!")
            print(f"   رقم اللوحة: {trailer.plate_number}")
            print(f"   VIN: {trailer.vin_number}")
            print(f"   النوع: {trailer.get_trailer_type_display()}")
        else:
            print("❌ فشل الإنشاء!")
    
    elif choice == '2':
        try:
            count = int(input("كم عدد المقاطير المراد إضافتها؟ "))
            if count <= 0:
                print("❌ الرقم يجب أن يكون أكبر من 0")
                return
            
            print(f"\n⏳ جاري إضافة {count} مقطورة...")
            created = 0
            
            for i in range(count):
                trailer = create_trailer()
                if trailer:
                    created += 1
                    print(f"✅ {i+1}. {trailer.plate_number} ({trailer.get_trailer_type_display()})")
                else:
                    print(f"❌ {i+1}. فشل الإنشاء")
            
            print(f"\n✅ تم إنشاء {created}/{count} مقطورة")
        except ValueError:
            print("❌ يجب إدخال رقم صحيح!")
    
    elif choice == '3':
        print("\n📝 إدخال بيانات مقطورة مخصصة:\n")
        
        data = {}
        
        # رقم اللوحة
        while True:
            plate = input("رقم اللوحة (أرقام فقط، مثال 654321): ").strip()
            if plate.isdigit() and len(plate) > 0:
                # التحقق من عدم التكرار
                if not Trailer.objects.filter(plate_number=plate).exists():
                    data['plate_number'] = plate
                    break
                else:
                    print("⚠️ رقم اللوحة موجود بالفعل!")
            else:
                print("❌ يجب إدخال أرقام فقط!")
        
        # VIN
        while True:
            vin = input("VIN (17 حرف، مثال WVW111111111XYZ99): ").strip().upper()
            if len(vin) == 17 and all(c in VALID_VIN_CHARS for c in vin):
                if not Trailer.objects.filter(vin_number=vin).exists():
                    data['vin_number'] = vin
                    break
                else:
                    print("⚠️ VIN موجود بالفعل!")
            else:
                print(f"❌ VIN يجب أن يكون 17 حرف من: {VALID_VIN_CHARS}")
        
        # نوع المقطورة
        print("\nأنواع المقاطير:")
        for i, t in enumerate(TRAILER_TYPES, 1):
            print(f"  {i} - {t}")
        type_choice = int(input("اختر نوع المقطورة (1-8): ")) - 1
        data['trailer_type'] = TRAILER_TYPES[type_choice]
        
        # اللون
        data['color'] = input("اللون: ").strip() or random.choice(COLORS)
        
        # سنة التصنيع
        data['manufacture_year'] = int(input("سنة التصنيع (1980-2050): ") or 2020)
        
        # السعة
        data['capacity_tons'] = float(input("السعة (طن): ") or 20.0)
        
        # الأوزان
        data['tare_weight'] = float(input("وزن الجسم الفارغ (طن): ") or 5.0)
        data['gross_weight'] = float(input("الوزن الإجمالي الأقصى (طن): ") or 25.0)
        
        # عدد الإطارات
        data['number_of_tyres'] = int(input("عدد الإطارات (2-20): ") or 8)
        
        print("\n⏳ جاري إضافة المقطورة...")
        trailer = create_trailer(data)
        if trailer:
            print(f"\n✅ تم الإنشاء بنجاح!")
            print(f"   رقم اللوحة: {trailer.plate_number}")
            print(f"   VIN: {trailer.vin_number}")
            print(f"   النوع: {trailer.get_trailer_type_display()}")
        else:
            print("❌ فشل الإنشاء!")
    
    elif choice == '4':
        print("\n📋 قائمة المقاطير:\n")
        trailers = Trailer.objects.all()
        
        if not trailers.exists():
            print("❌ لا توجد مقاطير!")
            return
        
        print(f"{'#':<3} {'رقم اللوحة':<15} {'النوع':<20} {'الحالة':<15} {'الفرع':<15}")
        print("-" * 70)
        
        for i, trailer in enumerate(trailers, 1):
            print(f"{i:<3} {trailer.plate_number:<15} {trailer.get_trailer_type_display():<20} "
                  f"{trailer.get_status_display():<15} {trailer.branch.name:<15}")
        
        print(f"\nالإجمالي: {trailers.count()} مقطورة")
    
    elif choice == '5':
        print("\n👋 وداعاً!")
        return
    
    else:
        print("❌ اختيار غير صحيح!")

if __name__ == '__main__':
    while True:
        try:
            main()
            print()
            if input("هل تريد المتابعة؟ (n للخروج): ").lower() == 'n':
                break
        except Exception as e:
            print(f"❌ خطأ: {e}")
            import traceback
            traceback.print_exc()
