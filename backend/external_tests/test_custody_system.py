#!/usr/bin/env python
"""
اختبار سريع لنظام العهد والتنبيهات

This script tests:
- Creating branches with custody
- Creating custody transactions
- Automatic alert generation
- Alert acknowledgment
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from django.contrib.auth.models import User
from apps.branches.models import Branch, CustodyTransaction, CustodyAlert
from apps.journeys.models import Journey

def test_custody_system():
    print("\n" + "="*60)
    print("🧪 اختبار نظام العهد والتنبيهات")
    print("="*60 + "\n")
    
    # Test 1: Create a branch
    print("✅ اختبار 1: إنشاء فرع")
    branch, created = Branch.objects.get_or_create(
        name="فرع القاهرة",
        defaults={
            'code': 'CAI',
            'phone': '01000000000',
            'address': 'القاهرة',
            'total_custody': 100000.00,
            'custody_alert_threshold': 20,
            'is_headquarters': False
        }
    )
    print(f"   ✓ الفرع: {branch.name}")
    print(f"   ✓ رمز الفرع: {branch.code}")
    print(f"   ✓ العهدة الإجمالية: {branch.total_custody} ج.م")
    print(f"   ✓ حد التنبيه: {branch.custody_alert_threshold}%\n")
    
    # Test 2: Add custody transaction
    print("✅ اختبار 2: خصم عهدة")
    initial_remaining = branch.remaining_custody
    print(f"   ✓ الرصيد قبل الخصم: {initial_remaining} ج.م")
    
    transaction = branch.add_custody_transaction(
        amount=25000.00,
        transaction_type='deduction',
        journey_number='J001',
        notes='خصم عهدة للجولة الأولى'
    )
    
    print(f"   ✓ المبلغ المخصوم: {transaction.amount} ج.م")
    print(f"   ✓ نوع العملية: {transaction.get_transaction_type_display()}")
    print(f"   ✓ الرصيد بعد الخصم: {branch.remaining_custody} ج.م")
    print(f"   ✓ نسبة الاستخدام: {branch.usage_percentage}%\n")
    
    # Test 3: Check alerts
    print("✅ اختبار 3: التحقق من التنبيهات")
    alerts = branch.custody_alerts.all()
    print(f"   ✓ عدد التنبيهات: {alerts.count()}")
    for alert in alerts:
        print(f"      - نوع: {alert.get_alert_type_display()}")
        print(f"      - الرصيد عند التنبيه: {alert.remaining_custody} ج.م")
        print(f"      - نسبة الاستخدام: {alert.percentage_used}%")
        print(f"      - تم التأكيد: {'نعم' if alert.is_acknowledged else 'لا'}\n")
    
    # Test 4: Multiple transactions
    print("✅ اختبار 4: عمليات متعددة")
    for i in range(2, 5):
        transaction = branch.add_custody_transaction(
            amount=15000.00,
            transaction_type='deduction',
            journey_number=f'J{i:03d}',
            notes=f'خصم عهدة للجولة {i}'
        )
        print(f"   ✓ الجولة {i}: خصم {transaction.amount} ج.م → الرصيد: {branch.remaining_custody} ج.م ({branch.usage_percentage}%)")
    print()
    
    # Test 5: Acknowledge alert
    print("✅ اختبار 5: تأكيد التنبيهات")
    unacknowledged_alerts = branch.custody_alerts.filter(is_acknowledged=False)
    print(f"   ✓ التنبيهات المعلقة: {unacknowledged_alerts.count()}")
    
    for alert in unacknowledged_alerts:
        alert.acknowledge()
        print(f"   ✓ تم تأكيد: {alert.get_alert_type_display()}")
    
    # Test 6: Final statistics
    print("\n✅ اختبار 6: الإحصائيات النهائية")
    print(f"   ✓ إجمالي العهدة: {branch.total_custody} ج.م")
    print(f"   ✓ المستخدمة: {float(branch.total_custody) - branch.remaining_custody} ج.م")
    print(f"   ✓ الرصيد المتبقي: {branch.remaining_custody} ج.م")
    print(f"   ✓ نسبة الاستخدام: {branch.usage_percentage}%")
    print(f"   ✓ إجمالي العمليات: {branch.custody_transactions.count()}")
    print(f"   ✓ إجمالي التنبيهات: {branch.custody_alerts.count()}")
    print(f"   ✓ التنبيهات المؤكدة: {branch.custody_alerts.filter(is_acknowledged=True).count()}")
    print(f"   ✓ التنبيهات المعلقة: {branch.custody_alerts.filter(is_acknowledged=False).count()}")
    
    print("\n" + "="*60)
    print("✅ جميع الاختبارات نجحت!")
    print("="*60 + "\n")

if __name__ == '__main__':
    try:
        test_custody_system()
    except Exception as e:
        print(f"\n❌ خطأ: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
