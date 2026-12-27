from django.db import models
from django.utils import timezone
from apps.vehicles.models import Vehicle
from apps.authentication.models import User, DriverProfile

class TrafficViolation(models.Model):
    """المخالفات المرورية"""
    VIOLATION_TYPE_CHOICES = [
        ('speeding', 'تجاوز السرعة'),
        ('parking', 'وقوف غير قانوني'),
        ('traffic_light', 'تجاوز الإشارة'),
        ('seatbelt', 'عدم الحزام'),
        ('phone', 'استخدام الهاتف'),
        ('documents', 'عدم توفر الوثائق'),
        ('insurance', 'تأمين غير صحيح'),
        ('other', 'أخرى'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'معلقة'),
        ('paid', 'مدفوعة'),
        ('appealed', 'مستأنفة'),
        ('cancelled', 'ملغاة'),
    ]
    
    RESPONSIBILITY_CHOICES = [
        ('driver', 'السائق'),
        ('garage', 'الجراج'),
        ('shared', 'مشتركة'),
        ('other', 'أخرى'),
    ]
    
    violation_number = models.CharField(max_length=50, unique=True, verbose_name='رقم المخالفة')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='violations', verbose_name='المركبة')
    driver = models.ForeignKey(DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='violations', verbose_name='السائق')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.SET_NULL, null=True, blank=True, related_name='violations', verbose_name='المقطورة')
    journey = models.ForeignKey('journeys.Journey', on_delete=models.SET_NULL, null=True, blank=True, related_name='traffic_violations', verbose_name='الجولة')
    
    violation_type = models.CharField(max_length=20, choices=VIOLATION_TYPE_CHOICES, verbose_name='نوع المخالفة')
    violation_date = models.DateField(verbose_name='تاريخ المخالفة')
    location = models.CharField(max_length=200, verbose_name='مكان المخالفة')
    
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='المبلغ المستحق')
    responsibility = models.CharField(max_length=20, choices=RESPONSIBILITY_CHOICES, default='driver', verbose_name='من يتحمل الرسوم')
    driver_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='حصة السائق')
    garage_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='حصة الجراج')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    payment_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الدفع')
    payment_method = models.CharField(max_length=100, blank=True, verbose_name='طريقة الدفع')
    
    description = models.TextField(blank=True, verbose_name='تفاصيل المخالفة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='من أدخلها')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مخالفة مرورية'
        verbose_name_plural = 'المخالفات المرورية'
        ordering = ['-violation_date']

    def __str__(self):
        return f"{self.violation_number} - {self.vehicle.plate_number} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if self.responsibility == 'driver':
            self.driver_amount, self.garage_amount = self.amount, 0
        elif self.responsibility == 'garage':
            self.driver_amount, self.garage_amount = 0, self.amount
        super().save(*args, **kwargs)


class DriverLedgerEntry(models.Model):
    """قيد مالي قابل للتتبع على حساب السائق، ولا يُحذف عند التسوية."""
    STATUS_CHOICES = [
        ('open', 'مفتوح'),
        ('settled', 'تمت التسوية'),
        ('reversed', 'معكوس'),
    ]

    driver = models.ForeignKey(DriverProfile, on_delete=models.PROTECT, related_name='ledger_entries')
    violation = models.ForeignKey(TrafficViolation, on_delete=models.PROTECT, related_name='ledger_entries')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='driver_ledger_entries_created')
    settled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.driver} - {self.amount} - {self.get_status_display()}"


class InsurancePolicy(models.Model):
    POLICY_TYPES = [('third_party', 'إجباري'), ('comprehensive', 'شامل'), ('other', 'أخرى')]
    STATUS_CHOICES = [('active', 'سارية'), ('expired', 'منتهية'), ('cancelled', 'ملغاة')]

    policy_number = models.CharField(max_length=80, unique=True)
    insurer = models.CharField(max_length=150)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name='insurance_policies')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.PROTECT, null=True, blank=True, related_name='insurance_policies')
    policy_type = models.CharField(max_length=30, choices=POLICY_TYPES, default='comprehensive')
    start_date = models.DateField()
    end_date = models.DateField()
    premium = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    attachment = models.FileField(upload_to='insurance_policies/', blank=True, null=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='insurance_policies_created')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['end_date']

    def __str__(self):
        return f"{self.policy_number} - {self.insurer}"


class Accident(models.Model):
    STATUS_CHOICES = [('open', 'مفتوح'), ('under_review', 'قيد التحقيق'), ('closed', 'مغلق')]

    accident_number = models.CharField(max_length=60, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='accidents')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.PROTECT, null=True, blank=True, related_name='accidents')
    driver = models.ForeignKey(DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='accidents')
    journey = models.ForeignKey('journeys.Journey', on_delete=models.SET_NULL, null=True, blank=True, related_name='accidents')
    insurance_policy = models.ForeignKey(InsurancePolicy, on_delete=models.SET_NULL, null=True, blank=True, related_name='accidents')
    maintenance_order = models.ForeignKey('maintenance.MaintenanceOrder', on_delete=models.SET_NULL, null=True, blank=True, related_name='accidents')
    accident_date = models.DateTimeField()
    location = models.CharField(max_length=200)
    description = models.TextField()
    estimated_damage = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    attachment = models.FileField(upload_to='accidents/', blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='accidents_created')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-accident_date']


class InsuranceClaim(models.Model):
    STATUS_CHOICES = [('draft', 'مسودة'), ('submitted', 'مقدمة'), ('approved', 'معتمدة'), ('rejected', 'مرفوضة'), ('settled', 'مسواة')]

    claim_number = models.CharField(max_length=60, unique=True)
    accident = models.OneToOneField(Accident, on_delete=models.PROTECT, related_name='claim')
    insurance_policy = models.ForeignKey(InsurancePolicy, on_delete=models.PROTECT, related_name='claims')
    claimed_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    approved_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    submitted_at = models.DateTimeField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='insurance_claims_created')
    created_at = models.DateTimeField(auto_now_add=True)


class TrafficDocument(models.Model):
    """أوراق المرور والرخص والتأمين والفحص"""
    DOCUMENT_TYPE_CHOICES = [
        ('license', 'رخصة القيادة'),
        ('vehicle_license', 'رخصة المركبة'),
        ('insurance', 'التأمين'),
        ('inspection', 'فحص الملاءمة'),
        ('registration', 'تسجيل المركبة'),
        ('pollution', 'شهادة الانبعاثات'),
        ('other', 'أخرى'),
    ]
    
    STATUS_CHOICES = [
        ('valid', 'صحيح'),
        ('expiring_soon', 'ينتهي قريباً'),
        ('expired', 'منتهي الصلاحية'),
    ]
    
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPE_CHOICES, verbose_name='نوع الوثيقة')
    document_number = models.CharField(max_length=100, verbose_name='رقم الوثيقة')
    
    # الربط
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, null=True, blank=True, related_name='traffic_documents', verbose_name='المركبة')
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='traffic_documents', verbose_name='السائق')
    
    issue_date = models.DateField(verbose_name='تاريخ الإصدار')
    expiry_date = models.DateField(verbose_name='تاريخ انتهاء الصلاحية')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='valid', verbose_name='الحالة')
    
    issuing_authority = models.CharField(max_length=100, verbose_name='جهة الإصدار')
    location = models.CharField(max_length=200, blank=True, verbose_name='الموقع')
    
    attachment = models.FileField(upload_to='traffic_documents/', blank=True, null=True, verbose_name='الملف المرفق')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'وثيقة مرور'
        verbose_name_plural = 'وثائق المرور'
        ordering = ['expiry_date']

    def __str__(self):
        obj_name = f"(صيانة: {self.vehicle.plate_number})" if self.vehicle else f"(سائق: {self.driver.user.first_name})"
        return f"{self.get_document_type_display()} - {obj_name}"
    
    def days_until_expiry(self):
        """حساب الأيام المتبقية إلى انتهاء الصلاحية"""
        today = timezone.now().date()
        delta = self.expiry_date - today
        return delta.days
    
    def update_status(self):
        """تحديث حالة الوثيقة تلقائياً"""
        days_left = self.days_until_expiry()
        if days_left < 0:
            self.status = 'expired'
        elif days_left <= 30:  # التنبيه في الشهر الأخير
            self.status = 'expiring_soon'
        else:
            self.status = 'valid'
        return self.status
    
    def save(self, *args, **kwargs):
        self.update_status()
        super().save(*args, **kwargs)
