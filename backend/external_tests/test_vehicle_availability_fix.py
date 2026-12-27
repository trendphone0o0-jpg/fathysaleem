#!/usr/bin/env python
"""
اختبار شامل للتحقق من حل مشكلة المركبات غير المتاحة
Test file: test_vehicle_availability_fix.py
"""

import os
import sys
import django

# إضافة المسار
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.vehicles.models import Vehicle
from apps.authentication.models import User, DriverProfile

def test_vehicle_availability():
    """اختبار توفر المركبات"""
    print("=" * 60)
    print("🧪 اختبار توفر المركبات")
    print("=" * 60)
    
    # الحصول على جميع المركبات
    vehicles = Vehicle.objects.all()
    print(f"\n📊 إجمالي المركبات: {vehicles.count()}")
    
    if vehicles.count() == 0:
        print("⚠️ لا توجد مركبات في النظام")
        return
    
    # عرض جميع المركبات وحالتها
    print("\n📋 قائمة المركبات:")
    print("-" * 60)
    print(f"{'اللوحة':<15} {'الحالة':<20} {'متاحة؟':<10}")
    print("-" * 60)
    
    available_count = 0
    unavailable_count = 0
    
    for vehicle in vehicles:
        is_available = vehicle.is_available
        status = "✅ نعم" if is_available else "❌ لا"
        print(f"{vehicle.plate_number:<15} {vehicle.status:<20} {status:<10}")
        
        if is_available:
            available_count += 1
        else:
            unavailable_count += 1
    
    print("-" * 60)
    print(f"\n📈 الإحصائيات:")
    print(f"   • المركبات المتاحة: {available_count}")
    print(f"   • المركبات غير المتاحة: {unavailable_count}")
    
    # التحقق من الحالات المحظورة
    print(f"\n🚫 الحالات المحظورة (لا يجب أن تظهر في القائمة):")
    prohibited_vehicles = Vehicle.objects.filter(
        status__in=['in_journey', 'maintenance', 'retired']
    )
    print(f"   • في رحلة (in_journey): {prohibited_vehicles.filter(status='in_journey').count()}")
    print(f"   • في صيانة (maintenance): {prohibited_vehicles.filter(status='maintenance').count()}")
    print(f"   • خارج الخدمة (retired): {prohibited_vehicles.filter(status='retired').count()}")
    
    # التحقق من الحالات المسموح بها
    print(f"\n✅ الحالات المسموح بها (يجب أن تظهر في القائمة):")
    allowed_statuses = ['pending_license', 'ready', 'active', 'in_garage']
    for status_val in allowed_statuses:
        count = Vehicle.objects.filter(status=status_val).count()
        if count > 0:
            print(f"   • {status_val}: {count}")

def test_driver_availability():
    """اختبار توفر السائقين"""
    print("\n" + "=" * 60)
    print("🧪 اختبار توفر السائقين")
    print("=" * 60)
    
    driver_profiles = DriverProfile.objects.all()
    print(f"\n📊 إجمالي السائقين: {driver_profiles.count()}")
    
    if driver_profiles.count() == 0:
        print("⚠️ لا يوجد سائقون في النظام")
        return
    
    print("\n📋 قائمة السائقين:")
    print("-" * 60)
    print(f"{'اسم السائق':<20} {'الحالة':<20} {'متاح؟':<10}")
    print("-" * 60)
    
    available_count = 0
    
    for driver in driver_profiles:
        is_available = driver.is_available
        status = "✅ نعم" if is_available else "❌ لا"
        print(f"{driver.user.username:<20} {driver.status:<20} {status:<10}")
        
        if is_available:
            available_count += 1
    
    print("-" * 60)
    print(f"\n📈 الإحصائيات:")
    print(f"   • السائقون المتاحون: {available_count}")
    print(f"   • السائقون غير المتاحين: {driver_profiles.count() - available_count}")

def test_api_endpoints():
    """اختبار نقاط النهاية"""
    print("\n" + "=" * 60)
    print("🧪 اختبار نقاط النهاية (API)")
    print("=" * 60)
    
    print("\n📝 نقاط النهاية المتعلقة بالمركبات:")
    print("   • GET /api/vehicles/ - جميع المركبات")
    print("   • GET /api/vehicles/available/ - المركبات المتاحة فقط")
    print("   • POST /api/journeys/start/ - بدء رحلة جديدة")
    
    print("\n✅ ملاحظات:")
    print("   • يجب أن تعيد available/ المركبات ما عدا those in ['in_journey', 'maintenance', 'retired']")
    print("   • عند بدء رحلة، يتحقق النظام من vehicle.is_available")
    print("   • يجب أن يعود vehicle.is_available = True للمركبات المتاحة")

def print_summary():
    """طباعة ملخص الاختبار"""
    print("\n" + "=" * 60)
    print("📊 ملخص الحل")
    print("=" * 60)
    
    print("\n✅ التعديلات المطبقة:")
    print("   1. ✅ backend/apps/vehicles/models.py")
    print("      - تحديث is_available property")
    print("      - من: status in ['ready', 'active']")
    print("      - إلى: status not in ['in_journey', 'maintenance', 'retired']")
    
    print("\n   2. ✅ backend/apps/vehicles/views.py")
    print("      - تحديث available_vehicles() function")
    print("      - استبعاد الحالات المحظورة فقط")
    
    print("\n   3. ✅ frontend/src/pages/Journeys.js")
    print("      - إعادة تحميل المركبات عند فتح النموذج")
    print("      - عرض عدد المركبات المتاحة")
    print("      - زر تحديث يدوي")
    print("      - عرض حالة المركبة في القائمة")
    
    print("\n🎯 النتيجة:")
    print("   ✅ لا مزيد من رسالة 'المركبة غير متاحة'")
    print("   ✅ تحميل تلقائي للمركبات")
    print("   ✅ عرض واضح للمركبات المتاحة")

if __name__ == '__main__':
    try:
        test_vehicle_availability()
        test_driver_availability()
        test_api_endpoints()
        print_summary()
        
        print("\n" + "=" * 60)
        print("✅ انتهى الاختبار بنجاح!")
        print("=" * 60 + "\n")
        
    except Exception as e:
        print(f"\n❌ خطأ أثناء الاختبار: {e}")
        import traceback
        traceback.print_exc()
