#!/usr/bin/env python
"""مساعد تشغيل سريع للنسخ الاحتياطي والتفريغ"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

if len(sys.argv) > 1 and sys.argv[1] == 'backup':
    os.system(f'"{sys.executable}" backup_database.py')
elif len(sys.argv) > 1 and sys.argv[1] == 'reset':
    os.system(f'"{sys.executable}" reset_database.py')
else:
    print('الاستخدام:')
    print('  python manage_backup.py backup')
    print('  python manage_backup.py reset')
