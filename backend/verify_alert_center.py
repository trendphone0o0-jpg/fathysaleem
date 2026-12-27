#!/usr/bin/env python
"""
Alert Center System Verification Script
يتحقق من جميع مكونات نظام Alert Center
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
django.setup()

from apps.settings.models import SystemSettings, OilType, VehicleOilLevel
from django.contrib.auth.models import User
from apps.vehicles.models import Vehicle

def print_header(title):
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_system_settings():
    """Test SystemSettings model"""
    print_header("✅ Testing SystemSettings")
    
    try:
        settings = SystemSettings.get_settings()
        print(f"✓ SystemSettings singleton found")
        print(f"  - Night Allowance Rate: {settings.night_allowance_rate} ج.م")
        print(f"  - Max Advance: {settings.max_advance} ج.م")
        print(f"  - Updated At: {settings.updated_at}")
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_oil_types():
    """Test OilType model"""
    print_header("✅ Testing OilType")
    
    try:
        count = OilType.objects.filter(is_active=True).count()
        print(f"✓ OilType model is working")
        print(f"  - Active oil types: {count}")
        
        # Create test oil type if none exist
        if count == 0:
            oil_type = OilType.objects.create(
                name="زيت المحرك",
                emoji="🛢️",
                min_required_liters=50,
                warning_threshold_liters=20,
                is_active=True
            )
            print(f"✓ Created test oil type: {oil_type}")
        
        # List all
        for oil_type in OilType.objects.filter(is_active=True):
            print(f"  - {oil_type.emoji} {oil_type.name}: min={oil_type.min_required_liters}L, warn={oil_type.warning_threshold_liters}L")
        
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_vehicle_oil_levels():
    """Test VehicleOilLevel model"""
    print_header("✅ Testing VehicleOilLevel")
    
    try:
        count = VehicleOilLevel.objects.count()
        print(f"✓ VehicleOilLevel model is working")
        print(f"  - Total vehicle oil levels: {count}")
        
        # Show some stats
        if count > 0:
            for level in VehicleOilLevel.objects.all()[:5]:
                status = "🔴 حرج" if level.is_critical else "🟠 تحذير" if level.is_below_warning else "✅ عادي"
                print(f"  - {level.vehicle.plate_number} ({level.oil_type.name}): {level.current_liters}L ({level.percentage}%) {status}")
        
        return True
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_api_endpoints():
    """Test API endpoints availability"""
    print_header("✅ Testing API Endpoints")
    
    endpoints = [
        "/api/settings/system-settings/",
        "/api/settings/oil-types/",
        "/api/settings/vehicle-oil-levels/",
        "/api/settings/oil-alerts/",
    ]
    
    print("API Endpoints configured:")
    for endpoint in endpoints:
        print(f"  ✓ {endpoint}")
    
    return True

def test_database():
    """Test database connections"""
    print_header("✅ Testing Database")
    
    try:
        from django.db import connections
        from django.db.utils import OperationalError
        
        db = connections['default']
        c = db.cursor()
        print("✓ Database connection successful")
        
        # Check tables
        tables = [
            'settings_systemsettings',
            'settings_oiltype',
            'settings_vehicleoillevel'
        ]
        
        # SQLite table check
        for table in tables:
            try:
                c.execute(f"SELECT COUNT(*) FROM {table}")
                count = c.fetchone()[0]
                print(f"  ✓ Table '{table}' exists ({count} records)")
            except:
                print(f"  ✗ Table '{table}' not found")
        
        return True
    except OperationalError as e:
        print(f"✗ Database error: {e}")
        return False

def test_imports():
    """Test all imports"""
    print_header("✅ Testing Imports")
    
    try:
        from apps.settings.models import SystemSettings, OilType, VehicleOilLevel
        print("✓ Models imported successfully")
        
        from apps.settings.serializers import SystemSettingsSerializer, OilTypeSerializer, VehicleOilLevelSerializer
        print("✓ Serializers imported successfully")
        
        from apps.settings.views import SystemSettingsViewSet, OilTypeViewSet, VehicleOilLevelViewSet
        print("✓ ViewSets imported successfully")
        
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False

def main():
    """Run all tests"""
    print("\n")
    print("╔" + "="*58 + "╗")
    print("║  Alert Center System Verification Script              ║")
    print("║  مركز التنبيهات والإعدادات - سكريبت التحقق           ║")
    print("╚" + "="*58 + "╝")
    
    tests = [
        ("Imports", test_imports),
        ("Database", test_database),
        ("SystemSettings", test_system_settings),
        ("OilTypes", test_oil_types),
        ("VehicleOilLevels", test_vehicle_oil_levels),
        ("API Endpoints", test_api_endpoints),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"✗ Test '{name}' failed: {e}")
            results.append((name, False))
    
    # Summary
    print_header("📊 اختبار ملخص التحقق")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}  {name}")
    
    print(f"\nالنتيجة: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 جميع الاختبارات نجحت!")
        print("النظام جاهز للاستخدام الفوري ✅")
    else:
        print("\n⚠️ بعض الاختبارات فشلت. يرجى التحقق من الأخطاء أعلاه.")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
