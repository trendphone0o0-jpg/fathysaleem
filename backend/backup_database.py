#!/usr/bin/env python
"""
سكريبت نسخ احتياطي محلي لقاعدة البيانات
يعمل بدون إنترنت ويُنشئ نسخة من ملف قاعدة البيانات في مجلد backups/
"""
import os
import shutil
from datetime import datetime
from pathlib import Path

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.conf import settings


def create_backup():
    db_path = settings.DATABASES['default']['NAME']
    if not db_path:
        print('❌ لم يتم العثور على مسار قاعدة البيانات')
        return

    source = Path(db_path)
    if not source.exists():
        print(f'❌ ملف قاعدة البيانات غير موجود: {source}')
        return

    backup_dir = Path(settings.BASE_DIR) / 'backups'
    backup_dir.mkdir(exist_ok=True)

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = backup_dir / f'{source.stem}_{stamp}{source.suffix}'
    shutil.copy2(source, backup_path)

    print('✅ تم إنشاء نسخة احتياطية بنجاح')
    print(f'📁 الملف: {backup_path}')


if __name__ == '__main__':
    create_backup()
