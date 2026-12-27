#!/usr/bin/env python
"""سكريبت للتحقق من بيانات النظام"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User
from apps.branches.models import Branch
from apps.companies.models import Company
from apps.vehicles.models import Trailer
from django.apps import apps

# محاولة استيراد Driver إن وجد
try:
    from apps.drivers.models import Driver
    DRIVER_AVAILABLE = True
except ImportError:
    DRIVER_AVAILABLE = False

print("\n" + "="*60)
print("🔍 فحص شامل لقاعدة البيانات")
print("="*60 + "\n")

# 1. عدد الجداول
print("1️⃣ عدد الجداول:")
tables_count = 0
for app_config in apps.get_app_configs():
    models_list = list(app_config.get_models())
    models_count = len(models_list)
    if models_count > 0:
        print(f"   {app_config.name}: {models_count} جدول")
        tables_count += models_count
print(f"   الإجمالي: {tables_count} جدول\n")

# 2. المستخدمين
print("2️⃣ المستخدمين:")
users = User.objects.all()
print(f"   الإجمالي: {users.count()}")
for user in users:
    print(f"   - {user.username} ({user.get_role_display()})")
print()

# 3. الفروع
print("3️⃣ الفروع:")
branches = Branch.objects.all()
print(f"   الإجمالي: {branches.count()}")
for branch in branches:
    hq = "✓ مقر رئيسي" if branch.is_headquarters else ""
    print(f"   - {branch.name} ({branch.code}) {hq}")
print()

# 4. الشركات
print("4️⃣ الشركات:")
companies = Company.objects.all()
print(f"   الإجمالي: {companies.count()}")
for company in companies:
    print(f"   - {company.name}")
print()

# 5. السائقين
print("5️⃣ السائقين:")
if DRIVER_AVAILABLE:
    drivers = Driver.objects.all()
    print(f"   الإجمالي: {drivers.count()}")
else:
    print("   التطبيق غير متاح")
print()

# 6. المركبات
print("6️⃣ المركبات:")
trailers = Trailer.objects.all()
print(f"   الإجمالي: {trailers.count()}")
print()

# 7. حجم قاعدة البيانات
print("7️⃣ حجم قاعدة البيانات:")
db_path = 'd:\\cars\\backend\\db.sqlite3'
if os.path.exists(db_path):
    size_mb = os.path.getsize(db_path) / (1024 * 1024)
    print(f"   المسار: {db_path}")
    print(f"   الحجم: {size_mb:.2f} MB\n")
else:
    print("   ملف قاعدة البيانات غير موجود\n")

# 8. ملخص
print("="*60)
print("✅ النتيجة النهائية:")
print("="*60)
print(f"   - المستخدمين: {users.count()}")
print(f"   - الفروع: {branches.count()}")
print(f"   - الشركات: {companies.count()}")
if DRIVER_AVAILABLE:
    drivers = Driver.objects.all()
    print(f"   - السائقين: {drivers.count()}")
print(f"   - المركبات: {trailers.count()}")
print(f"   - الجداول: {tables_count}")
print("\n✅ قاعدة البيانات جاهزة للعمل!\n")
