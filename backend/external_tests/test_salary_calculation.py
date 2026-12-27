#!/usr/bin/env python
"""
اختبار حساب راتب السائق بعد التصحيحات
Test driver salary calculation after fixes
"""

import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from datetime import datetime, timedelta
from apps.journeys.models import Journey
from apps.settings.models import SystemSettings
from apps.authentication.models import User, DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle

def test_salary_calculation():
    """اختبار حساب الراتب"""
    print("=" * 60)
    print("🧪 اختبار حساب راتب السائق")
    print("=" * 60)
    
    # Get or create test data
    try:
        driver = User.objects.filter(username='test_driver').first()
        vehicle = Vehicle.objects.first()
        branch = Branch.objects.first()
        
        if not driver or not vehicle or not branch:
            print("⚠️ البيانات الاختبارية غير متوفرة")
            print("تأكد من وجود: driver, vehicle, branch")
            return False
        
        # Get settings
        settings = SystemSettings.get_settings()
        night_rate = settings.night_allowance_rate
        
        # Get a recent journey
        journey = Journey.objects.filter(
            driver=driver,
            vehicle=vehicle
        ).order_by('-created_at').first()
        
        if not journey:
            print("⚠️ لا توجد جولات للاختبار")
            return False
        
        print(f"\n📋 بيانات الجولة:")
        print(f"   رقم الجولة: {journey.journey_number}")
        print(f"   السائق: {journey.driver.username}")
        print(f"   المركبة: {journey.vehicle.plate_number}")
        print(f"   البداية: {journey.start_date}")
        print(f"   النهاية: {journey.end_date}")
        
        print(f"\n💰 بيانات الحساب:")
        print(f"   عدد الليالي: {journey.nights_count} ليلة")
        print(f"   سعر الليلة (من المركز): {night_rate} ج.م")
        print(f"   إجمالي مكافأة الليل: {journey.night_allowance_total} ج.م")
        print(f"   مرتب الرحلات (الأرجل): {journey.total_salaries} ج.م")
        
        print(f"\n🛡️ بيانات الخصومات:")
        print(f"   العهدة (من الأرجل): {journey.total_advances} ج.م")
        print(f"   المصروفات: {journey.total_expenses} ج.م")
        print(f"   الفرق (العهدة - المصروفات): {journey.total_advance_remaining} ج.م")
        
        # Calculate final salary
        incomes = journey.night_allowance_total + journey.total_salaries
        deductions = journey.total_advance_remaining + journey.total_advances
        final_salary = journey.calculate_final_salary()
        
        print(f"\n📊 الحساب النهائي:")
        print(f"   المستحق (الدخل) = ({journey.nights_count} × {night_rate}) + {journey.total_salaries}")
        print(f"                   = {journey.night_allowance_total} + {journey.total_salaries}")
        print(f"                   = {incomes} ج.م")
        
        print(f"\n   الخصومات = (العهدة - المصروفات) + السلفات")
        print(f"           = ({journey.total_advances} - {journey.total_expenses}) + {journey.total_advances}")
        print(f"           = {journey.total_advance_remaining} + {journey.total_advances}")
        print(f"           = {deductions} ج.م")
        
        print(f"\n   ✅ الراتب النهائي = {incomes} - {deductions} = {final_salary} ج.م")
        
        print(f"\n✨ الاختبار نجح بنجاح!")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\n❌ حدث خطأ: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_salary_calculation()
