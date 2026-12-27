#!/usr/bin/env python
import os
import sys
import django
import requests
import json

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth import get_user_model
from apps.journeys.models import Journey, Leg
from apps.authentication.models import DriverProfile
from apps.vehicles.models import Vehicle

User = get_user_model()

def test_journey_close():
    """Test journey closing process"""
    print("🧪 اختبار عملية إغلاق الرحلة")
    print("=" * 50)
    
    # Get current active journeys
    active_journeys = Journey.objects.filter(status='on_way')
    print(f"\n📊 الجولات النشطة: {active_journeys.count()}")
    
    if active_journeys.count() == 0:
        print("❌ لا توجد جولات نشطة للاختبار")
        return
    
    # Get first active journey
    journey = active_journeys.first()
    print(f"\n🚛 اختبار إغلاق الجولة: {journey.journey_number}")
    
    # Show current state
    print(f"\n📋 الحالة الحالية:")
    print(f"   - حالة الجولة: {journey.status}")
    print(f"   - السائق: {journey.driver}")
    print(f"   - المركبة: {journey.vehicle}")
    print(f"   - عدد الرحلات الفرعية: {journey.legs.count()}")
    
    # Test closing the journey
    print(f"\n🔄 جاري إغلاق الجولة نهائياً...")
    
    try:
        # 1. Calculate final salary (simulate calculation)
        total_legs_salary = journey.legs.aggregate(
            models.Sum('salary')
        )['salary__sum'] or 0
        
        total_advances = journey.advances.aggregate(
            models.Sum('amount')
        )['amount__sum'] or 0
        
        total_expenses = journey.legs.aggregate(
            models.Sum('expenses')
        )['expenses__sum'] or 0
        
        # Example calculation (you can adjust this based on your business logic)
        base_salary = 1000  # This should come from route or company
        final_salary = base_salary + total_legs_salary - total_advances - total_expenses
        
        print(f"   - إجمالي رواتب الرحلات الفرعية: {total_legs_salary} ج.م")
        print(f"   - إجمالي العهدات: {total_advances} ج.م")
        print(f"   - إجمالي المصروفات: {total_expenses} ج.م")
        print(f"   - الراتب النهائي المحسوب: {final_salary} ج.م")
        
        # 2. Update journey status
        journey.status = 'completed'
        journey.end_date = django.utils.timezone.now()
        journey.calculated_final_salary = final_salary
        journey.save()
        
        print(f"   ✅ تم تحديث حالة الجولة إلى: {journey.status}")
        
        # 3. Update driver status
        if journey.driver:
            driver_profile = DriverProfile.objects.get(user=journey.driver)
            driver_profile.status = 'available'
            driver_profile.save()
            print(f"   ✅ تم تحديث حالة السائق إلى: {driver_profile.status}")
        
        # 4. Update vehicle status
        if journey.vehicle:
            journey.vehicle.status = 'in_garage'
            journey.vehicle.save()
            print(f"   ✅ تم تحديث حالة المركبة إلى: {journey.vehicle.status}")
        
        print(f"\n🎉 تم إغلاق الجولة {journey.journey_number} بنجاح!")
        
        # Show final database state
        print(f"\n📊 الحالة النهائية:")
        print(f"   - حالة الجولة: {journey.status}")
        print(f"   - حالة السائق: {driver_profile.status}")
        print(f"   - حالة المركبة: {journey.vehicle.status}")
        print(f"   - تاريخ الإغلاق: {journey.end_date}")
        print(f"   - الراتب النهائي: {final_salary} ج.م")
        
    except Exception as e:
        print(f"❌ خطأ في إغلاق الجولة: {str(e)}")

def test_add_leg():
    """Test adding a branch journey to an active journey"""
    print("\n\n🧪 اختبار إضافة رحلة فرعية")
    print("=" * 50)
    
    # Get active journey
    active_journeys = Journey.objects.filter(status='on_way')
    
    if active_journeys.count() == 0:
        print("❌ لا توجد جولات نشطة لإضافة رحلات فرعية")
        return
    
    journey = active_journeys.first()
    print(f"\n🚛 الجولة المستهدفة: {journey.journey_number}")
    
    # Test adding a leg
    print(f"\n➕ جاري إضافة رحلة فرعية جديدة...")
    
    try:
        # Create a new leg
        new_leg = Leg.objects.create(
            journey=journey,
            sequence_number=journey.legs.count() + 1,
            trip_type='company',
            distance_km=50,
            salary=200,
            from_location='القاهرة',
            to_location='الجيزة',
            odometer_start=50000,
            odometer_end=50050,
            fuel_liters=10,
            fuel_cost=100,
            advance_amount=50,
            expenses=20
        )
        
        print(f"   ✅ تمت إضافة الرحلة الفرعية رقم: {new_leg.sequence_number}")
        print(f"   - من: {new_leg.from_location}")
        print(f"   - إلى: {new_leg.to_location}")
        print(f"   - المسافة: {new_leg.distance_km} كم")
        print(f"   - الراتب: {new_leg.salary} ج.م")
        
        # Update journey totals
        total_distance = journey.legs.aggregate(
            models.Sum('distance_km')
        )['distance_km__sum'] or 0
        
        journey.total_distance = total_distance
        journey.save()
        
        print(f"\n📊 إجمالي مسافة الجولة الآن: {total_distance} كم")
        print(f"   - عدد الرحلات الفرعية: {journey.legs.count()}")
        
    except Exception as e:
        print(f"❌ خطأ في إضافة الرحلة الفرعية: {str(e)}")

def explain_process():
    """Explain the complete process"""
    print("\n\n📖 شرح عملية تغيير حالة الجولة:")
    print("=" * 50)
    
    print("\n1. 🔄 تغيير حالة الجولة إلى 'نشطة' (on_way):")
    print("   - يتم عند بدء الجولة الرئيسية")
    print("   - يغير حالة الجولة في قاعدة البيانات")
    print("   - يغير حالة السائق إلى 'في الطريق'")
    print("   - يغير حالة المركبة إلى 'في الطريق'")
    
    print("\n2. ➕ زر 'إضافة رحلة فرعية':")
    print("   - يظهر فقط عندما تكون حالة الجولة 'on_way'")
    print("   - يفتح نموذج لإضافة رحلة جديدة")
    print("   - ينشئ سجل جديد في جدول 'Leg'")
    print("   - يربطه بالجولة الرئيسية")
    print("   - يحسب المسافات والتكاليف الإجمالية")
    
    print("\n3. 🔒 إغلاق الجولة نهائياً:")
    print("   - يغير حالة الجولة إلى 'مكتملة'")
    print("   - يسجل تاريخ الإغلاق")
    print("   - يحسب الراتب النهائي:")
    print("     الراتب الأساسي + رواتب الرحلات - العهدات - المصروفات")
    print("   - يغير حالة السائق إلى 'متاح'")
    print("   - يغير حالة المركبة إلى 'في الجراج'")
    
    print("\n4. 📊 التأثير على قاعدة البيانات:")
    print("   - جميع الجداول مرتبطة بشكل صحيح")
    print("   - Journey.status: 'completed'")
    print("   - DriverProfile.status: 'available'")
    print("   - Vehicle.status: 'in_garage'")
    print("   - Leg.journey_id: يربط الرحلات الفرعية بالجولة الرئيسية")

if __name__ == '__main__':
    # Test closing a journey
    test_journey_close()
    
    # Test adding a leg
    test_add_leg()
    
    # Explain the process
    explain_process()
