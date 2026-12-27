from decimal import Decimal

from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.core.validators import RegexValidator

class Branch(models.Model):
    name = models.CharField(max_length=100, verbose_name='اسم الفرع')
    image = models.ImageField(upload_to='branches/', blank=True, null=True, verbose_name='صورة الفرع')
    code = models.CharField(max_length=10, unique=True, verbose_name='كود الفرع')
    address = models.TextField(verbose_name='العنوان')
    phone = models.CharField(max_length=11, blank=True, null=True, verbose_name='هاتف الفرع الأساسي')
    is_headquarters = models.BooleanField(default=False, verbose_name='المقر الرئيسي')
    total_custody = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='العهدة الإجمالية')
    custody_alert_threshold = models.IntegerField(default=20, verbose_name='حد التنبيه (%)')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'فرع'
        verbose_name_plural = 'الفروع'

    def __str__(self):
        return f"{self.name} ({self.code})"

    @classmethod
    def get_headquarters(cls):
        return cls.objects.get(is_headquarters=True)
    
    @property
    def funded_custody(self):
        """إجمالي العهدة الأصلية مضافاً إليها كل عمليات التمويل."""
        additions = self.custody_transactions.filter(
            transaction_type='add'
        ).aggregate(total=Sum('amount'))['total'] or 0
        return self.total_custody + additions

    @property
    def remaining_custody(self):
        """حساب الرصيد المتبقي بعد تطبيق جميع حركات العهدة."""
        movement = self.custody_transactions.aggregate(
            total=Sum('signed_amount')
        )['total'] or 0
        return float(self.total_custody + movement)
    
    @property
    def usage_percentage(self):
        """حساب نسبة الاستخدام"""
        funded_custody = self.funded_custody
        if funded_custody == 0:
            return 0
        movement = self.custody_transactions.aggregate(
            total=Sum('signed_amount')
        )['total'] or 0
        remaining_custody = Decimal(str(self.remaining_custody))
        used = max(Decimal('0'), funded_custody - remaining_custody)
        return (used / funded_custody) * 100
    
    def check_custody_alert(self):
        """التحقق من التنبيهات وإنشاء تنبيهات جديدة إن لزم الأمر"""
        remaining = self.remaining_custody
        usage_percentage = int(self.usage_percentage)
        
        # تحديد نوع التنبيه
        alert_type = None
        if remaining <= 0:
            alert_type = 'zero'
        elif usage_percentage >= 90:
            alert_type = 'critical'
        elif usage_percentage >= self.custody_alert_threshold:
            alert_type = 'low_balance'
        
        # إنشاء التنبيه إذا كان هناك نوع تنبيه
        if alert_type:
            # التحقق من عدم وجود تنبيه غير مؤكد من نفس النوع
            existing_alert = self.custody_alerts.filter(
                alert_type=alert_type,
                is_acknowledged=False
            ).exists()
            
            if not existing_alert:
                return CustodyAlert.objects.create(
                    branch=self,
                    alert_type=alert_type,
                    remaining_custody=remaining,
                    percentage_used=usage_percentage
                )
        
        return None
    
    def add_custody_transaction(
        self,
        amount,
        journey_number,
        transaction_type='deduct',
        notes='',
        actor=None,
        subject=None,
        source='branch.custody',
    ):
        """إضافة عملية عهدة والتحقق من التنبيهات"""
        transaction = CustodyTransaction.objects.create(
            branch=self,
            amount=amount,
            journey_number=journey_number,
            transaction_type=transaction_type,
            notes=notes,
            created_by=actor.username if actor else '',
            signed_amount=(
                -abs(amount) if transaction_type == 'deduct' else abs(amount)
            ),
            created_at=timezone.now()
        )

        if actor:
            from django.contrib.contenttypes.models import ContentType
            from apps.reports.models import EntityTimelineEvent

            event_types = {
                'add': 'custody.issued',
                'deduct': 'custody.expense_recorded',
                'refund': 'custody.refunded',
            }
            timeline_subject = subject or self
            EntityTimelineEvent.objects.create(
                event_type=event_types.get(transaction_type, 'custody.recorded'),
                title=f'Custody transaction for journey {journey_number}',
                description=notes,
                content_type=ContentType.objects.get_for_model(timeline_subject),
                object_id=timeline_subject.pk,
                occurred_at=transaction.created_at,
                actor=actor,
                metadata={
                    'event_id': f'custody-transaction-{transaction.pk}',
                    'source': source,
                    'branch_id': self.pk,
                    'journey_number': journey_number,
                    'transaction_id': transaction.pk,
                    'transaction_type': transaction_type,
                    'amount': str(amount),
                },
            )
        
        # التحقق من التنبيهات بعد العملية
        self.check_custody_alert()
        
        return transaction
    
    def add_phone_number(self, phone_number, phone_type='primary'):
        """Add a phone number for this branch"""
        return BranchPhoneNumber.objects.create(
            branch=self,
            phone_number=phone_number,
            phone_type=phone_type
        )
    
    def get_all_phones(self):
        """Get all phone numbers for this branch"""
        return self.phone_numbers.filter(is_active=True)


class BranchPhoneNumber(models.Model):
    PHONE_TYPE_CHOICES = [
        ('primary', 'الرقم الأساسي'),
        ('secondary', 'رقم ثاني'),
        ('fax', 'الفاكس'),
        ('other', 'أخرى'),
    ]
    
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='phone_numbers', verbose_name='الفرع')
    phone_number = models.CharField(
        max_length=11, 
        verbose_name='رقم الهاتف',
        validators=[RegexValidator(
            regex=r'^[0-9]{11}$',
            message='يجب أن يكون الهاتف 11 رقم'
        )]
    )
    phone_type = models.CharField(max_length=20, choices=PHONE_TYPE_CHOICES, default='primary', verbose_name='نوع الهاتف')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'رقم هاتف الفرع'
        verbose_name_plural = 'أرقام هواتف الفروع'
        unique_together = ['branch', 'phone_number']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.branch.name} - {self.phone_number} ({self.get_phone_type_display()})"


class BranchContact(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='contacts')
    name = models.CharField(max_length=100)
    job_title = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.name} - {self.branch.name}'


class BranchBankAccount(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='bank_accounts')
    bank_name = models.CharField(max_length=100, blank=True)
    account_number = models.CharField(max_length=100)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.account_number



class CustodyTransaction(models.Model):
    TRANSACTION_TYPE_CHOICES = [
        ('deduct', 'خصم عهدة'),
        ('refund', 'استرجاع عهدة'),
        ('add', 'إضافة عهدة'),
    ]
    
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='custody_transactions', verbose_name='الفرع')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='المبلغ')
    journey_number = models.CharField(max_length=20, verbose_name='رقم الجولة')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES, default='deduct', verbose_name='نوع العملية')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='التاريخ')
    created_by = models.CharField(max_length=100, blank=True, verbose_name='أضافها')
    signed_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='الأثر المالي')
    source_key = models.CharField(max_length=150, blank=True, null=True, unique=True, verbose_name='مفتاح المصدر')
    reversal_of = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='reversals')
    journey = models.ForeignKey('journeys.Journey', on_delete=models.PROTECT, null=True, blank=True, related_name='custody_postings')
    driver = models.ForeignKey('authentication.User', on_delete=models.PROTECT, null=True, blank=True, related_name='custody_postings')

    class Meta:
        verbose_name = 'عملية عهدة'
        verbose_name_plural = 'عمليات العهدة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.branch.name} - {self.journey_number} ({self.get_transaction_type_display()})"


class CustodyAlert(models.Model):
    ALERT_TYPE_CHOICES = [
        ('low_balance', 'رصيد منخفض'),
        ('critical', 'حالة حرجة'),
        ('zero', 'رصيد صفري'),
    ]
    
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='custody_alerts', verbose_name='الفرع')
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPE_CHOICES, verbose_name='نوع التنبيه')
    remaining_custody = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='الرصيد عند التنبيه')
    percentage_used = models.IntegerField(verbose_name='نسبة الاستخدام (%)')
    is_acknowledged = models.BooleanField(default=False, verbose_name='تم تأكيده')
    acknowledged_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ التأكيد')
    acknowledged_by = models.CharField(max_length=100, blank=True, verbose_name='تأكيده')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='التاريخ')

    class Meta:
        verbose_name = 'تنبيه عهدة'
        verbose_name_plural = 'تنبيهات العهدة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.branch.name} - {self.get_alert_type_display()} ({self.percentage_used}%)"
    
    def acknowledge(self, user=None):
        """تأكيد التنبيه"""
        from datetime import datetime
        self.is_acknowledged = True
        self.acknowledged_at = datetime.now()
        if user:
            self.acknowledged_by = user.username if hasattr(user, 'username') else str(user)
        self.save()
        return self
