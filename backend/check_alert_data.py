import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.settings.models import SystemSettings, OilType, VehicleOilLevel
from apps.vehicles.models import Vehicle

# تحقق من الإعدادات
settings = SystemSettings.get_settings()
print(f"✅ Settings: night_allowance={settings.night_allowance_rate}, max_advance={settings.max_advance}")

# تحقق من أنواع الزيوت
oils = OilType.objects.filter(is_active=True)
print(f"\n✅ Oil Types: {oils.count()}")
for oil in oils:
    print(f"  - {oil.emoji} {oil.name}: min={oil.min_required_liters}L, warn={oil.warning_threshold_liters}L")

# تحقق من السيارات
vehicles = Vehicle.objects.all()
print(f"\n✅ Vehicles: {vehicles.count()}")
if vehicles.count() == 0:
    print("  ⚠️  لا توجد سيارات. دعني أنشئ سيارة تجريبية...")
    if not Vehicle.objects.filter(plate_number='TEST-001').exists():
        vehicle = Vehicle.objects.create(
            plate_number='TEST-001',
            model='تويوتا',
            capacity_liters=50,
            status='available'
        )
        print(f"  ✅ تم إنشاء سيارة: {vehicle.plate_number}")
        vehicles = Vehicle.objects.all()

# تحقق من مستويات الزيوت
levels = VehicleOilLevel.objects.all()
print(f"\n✅ Vehicle Oil Levels: {levels.count()}")

if levels.count() == 0 and oils.count() > 0 and vehicles.count() > 0:
    print("  ⚠️  لا توجد مستويات زيوت. دعني أنشئ بيانات تجريبية...")
    for vehicle in vehicles:
        for oil in oils[:2]:  # إنشاء مستويين فقط لكل سيارة
            level, created = VehicleOilLevel.objects.get_or_create(
                vehicle=vehicle,
                oil_type=oil,
                defaults={'current_liters': oil.min_required_liters / 2}  # أقل من الحد الأدنى
            )
            if created:
                print(f"  ✅ تم إنشاء مستوى زيت: {vehicle.plate_number} - {oil.name}")
    levels = VehicleOilLevel.objects.all()
    print(f"  الآن: {levels.count()} مستويات")

for level in levels[:10]:
    status = "🔴 حرج" if level.is_critical else ("🟠 تحذير" if level.is_below_warning else "🟢 طبيعي")
    print(f"  {status} {level.vehicle.plate_number}: {level.oil_type.name} = {level.current_liters}L ({level.percentage}%)")

print("\n✅ جميع البيانات جاهزة!")
