import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.spare_parts.models import (
    SparePartCategory, Warehouse, Supplier, SparePart, WarehouseStock
)
from apps.branches.models import Branch

# حذف البيانات الموجودة
SparePartCategory.objects.all().delete()
Supplier.objects.all().delete()
SparePart.objects.all().delete()
WarehouseStock.objects.all().delete()

print("البيانات القديمة محذوفة...")

# إنشاء تصنيفات قطع الغيار
categories = [
    SparePartCategory.objects.create(
        name="محرك",
        description="قطع محرك السيارة"
    ),
    SparePartCategory.objects.create(
        name="إطارات",
        description="إطارات السيارة"
    ),
    SparePartCategory.objects.create(
        name="كهربائيات",
        description="القطع الكهربائية"
    ),
    SparePartCategory.objects.create(
        name="هيدروليك",
        description="أنظمة الهيدروليك والفرامل"
    ),
    SparePartCategory.objects.create(
        name="تشحيم وزيوت",
        description="الزيوت والشحوم والسوائل"
    ),
]

print(f"✓ تم إنشاء {len(categories)} تصنيفات")

# إنشاء موردين معتمدين
suppliers = [
    Supplier.objects.create(
        name="شركة الجزيرة للقطع",
        contact_person="أحمد محمود",
        phone="01011223344",
        email="contact@gezira.com",
        address="القاهرة - مدينة نصر"
    ),
    Supplier.objects.create(
        name="مصر للسيارات",
        contact_person="محمد علي",
        phone="01022334455",
        email="sales@masr-cars.com",
        address="الجيزة - حي الهرم"
    ),
    Supplier.objects.create(
        name="النيل للمحركات",
        contact_person="فاطمة حسن",
        phone="01033445566",
        email="info@nile-motors.com",
        address="الإسكندرية - محطة الرمل"
    ),
]

print(f"✓ تم إنشاء {len(suppliers)} موردين")

# إنشاء قطع غيار
spare_parts = [
    SparePart.objects.create(
        code="ENG-001",
        name="فلتر الهواء",
        description="فلتر هواء محرك",
        category=categories[0],
        supplier=suppliers[0],
        unit_price=150,
        min_stock_level=5
    ),
    SparePart.objects.create(
        code="ENG-002",
        name="زيت محرك 10W40",
        description="زيت محرك عالي الجودة",
        category=categories[4],
        supplier=suppliers[0],
        unit_price=50,
        min_stock_level=10
    ),
    SparePart.objects.create(
        code="TYR-001",
        name="إطار 225/65/17",
        description="إطار أمامي",
        category=categories[1],
        supplier=suppliers[1],
        unit_price=800,
        min_stock_level=2
    ),
    SparePart.objects.create(
        code="ELE-001",
        name="مولد كهرباء",
        description="مولد كهربائي للسيارة",
        category=categories[2],
        supplier=suppliers[1],
        unit_price=2500,
        min_stock_level=1
    ),
    SparePart.objects.create(
        code="BRK-001",
        name="حشوات الفرامل",
        description="حشوات فرامل أمامية",
        category=categories[3],
        supplier=suppliers[2],
        unit_price=300,
        min_stock_level=3
    ),
    SparePart.objects.create(
        code="BRK-002",
        name="سائل الفرامل",
        description="سائل فرامل DOT 4",
        category=categories[4],
        supplier=suppliers[2],
        unit_price=80,
        min_stock_level=5
    ),
    SparePart.objects.create(
        code="ELE-002",
        name="بطارية 12V 60Ah",
        description="بطارية سيارة",
        category=categories[2],
        supplier=suppliers[0],
        unit_price=1200,
        min_stock_level=2
    ),
    SparePart.objects.create(
        code="ENG-003",
        name="شمعات الإشعال",
        description="مجموعة 8 شمعات",
        category=categories[0],
        supplier=suppliers[1],
        unit_price=400,
        min_stock_level=2
    ),
]

print(f"✓ تم إنشاء {len(spare_parts)} قطع غيار")

# إنشاء المخازن
branches = Branch.objects.all()
warehouses = []

# الفرع الأول (ديروط) - الفرع الرئيسي - 3 مخازن
main_branch = branches.first()
if main_branch:
    for i in range(1, 4):
        warehouse = Warehouse.objects.create(
            name=f"مخزن قطع الغيار {i}",
            branch=main_branch,
            location=f"المستودع {i} - الفرع الرئيسي",
            capacity=1000
        )
        warehouses.append(warehouse)

# فرع بورسعيد - مخزن واحد
borsaid_branch = Branch.objects.filter(name="بورسعيد").first()
if borsaid_branch:
    warehouse = Warehouse.objects.create(
        name="مخزن قطع الغيار",
        branch=borsaid_branch,
        location="المستودع الرئيسي - فرع بورسعيد",
        capacity=500
    )
    warehouses.append(warehouse)

print(f"✓ تم إنشاء {len(warehouses)} مخزن")

# إنشاء جرد أولي للمخازن
for warehouse in warehouses:
    for spare_part in spare_parts[:3]:  # إضافة أول 3 قطع لكل مخزن
        WarehouseStock.objects.create(
            warehouse=warehouse,
            spare_part=spare_part,
            quantity=50  # كمية ابتدائية
        )

print(f"✓ تم إنشاء جرد المخازن")

print("\n✅ تم تحميل جميع البيانات الأولية بنجاح!")
print(f"  - التصنيفات: {SparePartCategory.objects.count()}")
print(f"  - الموردين: {Supplier.objects.count()}")
print(f"  - قطع الغيار: {SparePart.objects.count()}")
print(f"  - المخازن: {Warehouse.objects.count()}")
print(f"  - جرد المخازن: {WarehouseStock.objects.count()}")
