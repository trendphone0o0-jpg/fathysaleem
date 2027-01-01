from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator
from django.db.models import Sum
from django.utils import timezone
import calendar
from decimal import Decimal
from datetime import datetime

class User(AbstractUser):
    ROLE_CHOICES = [
        ('manager', 'مدير'),
        ('staff', 'موظف'),
        ('driver', 'سائق'),
        ('worker', 'عامل'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='staff')
    phone = models.CharField(max_length=11, blank=True, null=True, verbose_name='الهاتف الأساسي')
    national_id = models.CharField(max_length=14, blank=True, null=True, unique=True, verbose_name='الرقم القومي')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Override email to be optional
    email = models.EmailField(blank=True, null=True)

    class Meta:
        verbose_name = 'المستخدم'
        verbose_name_plural = 'المستخدمون'

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
    
    def add_phone_number(self, phone_number, phone_type='personal'):
        """Add a phone number for this user"""
        return PhoneNumber.objects.create(
            user=self,
            phone_number=phone_number,
            phone_type=phone_type
        )
    
    def get_all_phones(self):
        """Get all phone numbers for this user"""
        return self.phone_numbers.filter(is_active=True)


class PhoneNumber(models.Model):
    PHONE_TYPE_CHOICES = [
        ('personal', 'شخصي'),
        ('work', 'عمل'),
        ('emergency', 'حالات الطوارئ'),
        ('other', 'أخرى'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='phone_numbers', verbose_name='المستخدم')
    phone_number = models.CharField(
        max_length=11, 
        verbose_name='رقم الهاتف',
        validators=[RegexValidator(
            regex=r'^[0-9]{11}$',
            message='يجب أن يكون الهاتف 11 رقم'
        )]
    )
    phone_type = models.CharField(max_length=20, choices=PHONE_TYPE_CHOICES, default='personal', verbose_name='نوع الهاتف')
    is_primary = models.BooleanField(default=False, verbose_name='الرقم الأساسي')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'رقم هاتف'
        verbose_name_plural = 'أرقام الهاتف'
        unique_together = ['user', 'phone_number']
        ordering = ['-is_primary', '-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.phone_number} ({self.get_phone_type_display()})"
    
    def save(self, *args, **kwargs):
        """If set as primary, unset other primary numbers"""
        if self.is_primary:
            PhoneNumber.objects.filter(user=self.user, is_primary=True).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)

class DriverProfile(models.Model):
    STATUS_CHOICES = [
        ('available', 'متاح'),
        ('on_journey', 'في مشوار'),
        ('leave', 'إجازة'),
        ('sick_leave', 'إجازة مرضية'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='driver_profile', verbose_name='حساب السواق')
    image = models.ImageField(upload_to='drivers/', blank=True, null=True, verbose_name='صورة السواق')
    license_image = models.ImageField(upload_to='drivers/licenses/', blank=True, null=True, verbose_name='صورة رخصة السواق')
    national_id_image = models.ImageField(upload_to='drivers/identity/', blank=True, null=True, verbose_name='صورة البطاقة')
    license_number = models.CharField(max_length=50, verbose_name='رقم رخصة السواق')
    license_expiry = models.DateField(verbose_name='انتهاء رخصة السواق')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available', verbose_name='حالة السواق')
    hire_date = models.DateField(verbose_name='تاريخ تعيين السواق')
    base_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='أجر السواق الأساسي')

    class Meta:
        verbose_name = 'سواق'
        verbose_name_plural = 'السواقين'
    
    def __str__(self):
        return f"{self.user.username} - {self.get_status_display()}"

    @property
    def is_available(self):
        return self.status == 'available'


class DriverAccounting(models.Model):
    """Monthly accounting record for each driver"""
    driver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accounting_records')
    year = models.IntegerField()
    month = models.IntegerField()  # 1-12
    
    # Calculated totals from journeys
    total_journeys = models.IntegerField(default=0)
    total_distance = models.IntegerField(default=0)
    total_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_night_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_nollon = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='إجمالي النولون')
    custody_refund = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='فرق العهدة المسترد للسائق')
    total_expenses = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_fuel_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_fuel_paid_from_custody = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    opening_custody_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='الرصيد الافتتاحي من العهدة')
    opening_carry_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='رصيد الترحيل الافتتاحي',
    )
    carry_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='رصيد الترحيل المرحل',
    )
    total_advance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_advances_given = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Additional deductions
    additional_deductions = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deduction_reason = models.TextField(blank=True)
    correction_delta = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='فرق تصحيح تسوية',
    )
    correction_reason = models.TextField(blank=True, verbose_name='سبب التصحيح')
    
    # Final calculation
    final_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Payment tracking
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='paid_accounting')
    payment_notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['driver', 'year', 'month']
        ordering = ['-year', '-month']
        verbose_name = 'محاسبة السائق الشهرية'
        verbose_name_plural = 'محاسبات السائقين الشهرية'
    
    def __str__(self):
        return f"{self.driver.username} - {self.year}/{self.month:02d}"
    
    @property
    def total_available_custody(self):
        """إجمالي العهدة المتاحة في بداية الشهر مع ترحيل الرصيد القديم."""
        return self.opening_custody_balance + self.total_advance

    @property
    def remaining_custody(self):
        """باقي العهدة بعد خصم مصروفات الشهر من جميع عهد الرحلات والترحيل."""
        total_spent = self.total_expenses + self.total_fuel_paid_from_custody
        return max(0, self.total_available_custody - total_spent)

    @property
    def traffic_deductions(self):
        """حصص المخالفات المفتوحة حتى نهاية شهر المحاسبة، وترحل للشهور التالية حتى التسوية."""
        from apps.traffic.models import DriverLedgerEntry
        month_end = datetime(
            self.year,
            self.month,
            calendar.monthrange(self.year, self.month)[1],
        ).date()
        return DriverLedgerEntry.objects.filter(
            driver__user=self.driver,
            status='open',
            violation__violation_date__lte=month_end,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

    @property
    def total_due(self):
        """إجمالي المستحق: باقي العهدة + السلف + المخالفات + الخصومات الإضافية."""
        correction = getattr(self, 'correction_delta', Decimal('0'))
        positive_correction = correction if correction > 0 else Decimal('0')
        negative_correction = abs(correction) if correction < 0 else Decimal('0')
        effective_additional_deductions = (
            Decimal('0') if positive_correction > 0 else self.additional_deductions
        )
        base_due = (
            self.remaining_custody
            + self.total_advances_given
            + self.traffic_deductions
            + effective_additional_deductions
            + positive_correction
        )
        return max(Decimal('0'), base_due - negative_correction)

    @property
    def custody_carry_amount(self):
        return abs(self.carry_balance)

    @property
    def custody_carry_direction(self):
        if self.carry_balance > 0:
            return 'له'
        if self.carry_balance < 0:
            return 'عليه'
        return 'لا يوجد ترحيل'

    @property
    def signed_carry_balance(self):
        incomes = (
            self.total_salary
            + self.total_night_allowance
            + self.total_nollon
            + self.custody_refund
        )
        if self.opening_carry_balance > 0:
            incomes += self.opening_carry_balance
        deductions = self.total_due
        if self.opening_carry_balance < 0:
            deductions += abs(self.opening_carry_balance)
        return incomes - deductions

    def calculate_final_salary(self):
        """
        الحساب النهائي للسائق:
        راتب الرحلات الأساسية والفرعية + قيمة الليالي - (باقي العهدة بعد خصم المصروفات) - السلفة.

        - إذا كانت هناك سلفة للسائق، تُخصم من الراتب.
        - إذا لم تكن هناك سلفة، يُخصم فقط باقي العهدة بعد المصروفات.
        - تكلفة الوقود لا تُخصم من راتب السائق؛ يتم احتسابها ضمن عهدة الفرع.
        - الرصيد الافتتاحي من العهدة يضيف إلى إجمالي العهدة المتاحة هذا الشهر.
        """
        incomes = (
            self.total_salary
            + self.total_night_allowance
            + self.total_nollon
            + self.custody_refund
        )
        if self.opening_carry_balance > 0:
            incomes += self.opening_carry_balance
        correction = getattr(self, 'correction_delta', Decimal('0'))
        if correction < 0:
            incomes += abs(correction)
        deductions = self.total_due
        if self.opening_carry_balance < 0:
            deductions += abs(self.opening_carry_balance)
        self.final_salary = max(0, incomes - deductions)
        return self.final_salary


class WorkerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='worker_profile')
    skills = models.TextField(blank=True, verbose_name='المهارات')
    certifications = models.TextField(blank=True, verbose_name='الشهادات')
    hire_date = models.DateField(null=True, blank=True, verbose_name='تاريخ التعيين')
    is_active = models.BooleanField(default=True, verbose_name='نشط')

    class Meta:
        verbose_name = 'بروفايل عامل'
        verbose_name_plural = 'بروفايلات العمال'

    def __str__(self):
        return f"{self.user.username} - عامل"


class EmployeeProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='employee_profile')
    position = models.CharField(max_length=100, blank=True, verbose_name='المنصب')
    salary_grade = models.CharField(max_length=50, blank=True, verbose_name='درجة الراتب')
    hire_date = models.DateField(null=True, blank=True, verbose_name='تاريخ التعيين')

    class Meta:
        verbose_name = 'بروفايل موظف'
        verbose_name_plural = 'بروفايلات الموظفين'

    def __str__(self):
        return f"{self.user.username} - {self.position or 'موظف'}"


class BranchManagerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='branch_manager_profile')
    managed_branch = models.ForeignKey('branches.Branch', on_delete=models.SET_NULL, null=True, blank=True, related_name='managers', verbose_name='الفرع المُدار')

    class Meta:
        verbose_name = 'بروفايل مدير فرع'
        verbose_name_plural = 'بروفايلات مديري الفروع'

    def __str__(self):
        branch = self.managed_branch.name if self.managed_branch else 'بدون فرع'
        return f"{self.user.username} - مدير {branch}"


class UserStatusHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='status_history')
    previous_status = models.CharField(max_length=50, blank=True)
    new_status = models.CharField(max_length=50)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='status_changes_made')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سجل حالة المستخدم'
        verbose_name_plural = 'سجلات حالات المستخدمين'

    def __str__(self):
        return f"{self.user.username}: {self.previous_status} → {self.new_status} @ {self.created_at.strftime('%Y-%m-%d %H:%M') }"
