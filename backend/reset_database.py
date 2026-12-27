#!/usr/bin/env python
"""
سكريبت لإعادة تهيئة قاعدة البيانات محلياً مع أخذ نسخة احتياطية آمنة أولاً
"""

import os
import shutil
from datetime import datetime
from pathlib import Path

import django
from django.conf import settings
from django.core.management import call_command

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

print("=" * 60)
print("🔄 بدء إعادة تهيئة قاعدة البيانات")
print("=" * 60)


def create_backup(db_path: Path) -> Path | None:
    if not db_path.exists():
        print("ℹ️ لا يوجد ملف قاعدة بيانات سابق لنسخه احتياطياً")
        return None

    backup_dir = Path(settings.BASE_DIR) / 'backups'
    backup_dir.mkdir(exist_ok=True)

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = backup_dir / f'{db_path.stem}_{stamp}{db_path.suffix}'
    shutil.copy2(db_path, backup_path)
    print(f"✅ تم إنشاء نسخة احتياطية: {backup_path}")
    return backup_path


try:
    db_engine = settings.DATABASES['default']['ENGINE']
    db_name = settings.DATABASES['default']['NAME']

    if 'sqlite' in db_engine and db_name and db_name != ':memory:':
        db_path = Path(db_name)
        if db_path.exists():
            backup_path = create_backup(db_path)
            if backup_path:
                print(f"📦 النسخة الاحتياطية محفوظة في: {backup_path.parent}")
            db_path.unlink(missing_ok=True)
        else:
            print("ℹ️ ملف قاعدة البيانات غير موجود، سيتم إنشاء قاعدة بيانات جديدة")
    else:
        print("ℹ️ لا يتم استخدام SQLite، سيتم الاعتماد على أوامر التهيئة الحالية")

    print("\n1️⃣ تشغيل المهاجرات...")
    call_command('migrate', verbosity=0, interactive=False)
    print("✅ تم تطبيق المهاجرات")

    print("\n2️⃣ إنشاء حساب مسؤول افتراضي...")
    from apps.authentication.models import User

    User.objects.filter(username='admin').delete()
    User.objects.create_superuser(
        username='admin',
        email='admin@localhost.local',
        password='Admin@123456',
        role='manager',
        phone='01000000000',
        national_id='00000000000000',
    )
    print("✅ تم إنشاء المستخدم admin")

    print("\n3️⃣ إدخال بيانات أساسية...")
    from apps.branches.models import Branch
    from apps.companies.models import Company

    if not Branch.objects.exists():
        Branch.objects.create(name='الفرع الرئيسي', code='MAIN', phone='01001234567', address='القاهرة - مصر', is_headquarters=True)
        Branch.objects.create(name='فرع الجيزة', code='GZ', phone='01001234568', address='الجيزة - مصر', is_headquarters=False)
        Branch.objects.create(name='فرع الإسكندرية', code='ALX', phone='01001234569', address='الإسكندرية - مصر', is_headquarters=False)

    if not Company.objects.exists():
        Company.objects.create(name='شركة فتحي سليم', contact_person='فتحي سليم', phone='01001234567', address='القاهرة - مصر')

    print("✅ تم إدخال البيانات الأساسية")

    print("\n4️⃣ التحقق النهائي من النظام...")
    call_command('check', verbosity=0)
    print("✅ النظام جاهز للاستخدام")
except Exception as exc:
    print(f"❌ فشل إعادة التهيئة: {exc}")
    raise

print("\n" + "=" * 60)
print("✅ تم الانتهاء من إعادة تهيئة قاعدة البيانات")
print("=" * 60)
print("\n📋 بيانات الدخول")
print("   اسم المستخدم: admin")
print("   كلمة المرور: Admin@123456")
print("\n⚠️ يرجى تغيير كلمة المرور بعد أول تسجيل دخول")
