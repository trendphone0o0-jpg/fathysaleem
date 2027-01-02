from django.db import models
from django.utils import timezone
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from apps.branches.models import Branch

class Trailer(models.Model):
    STATUS_CHOICES = [
        ('available', 'متاحة'),
        ('in_journey', 'في رحلة'),
        ('in_maintenance', 'في الصيانة'),
        ('broken', 'معطلة'),
    ]
    
    TRAILER_TYPE_CHOICES = [
        ('flatbed', 'منصة مسطحة'),
        ('container', 'حاوية'),
        ('tanker', 'صهريج'),
        ('refrigerated', 'مبردة'),
        ('platform', 'رافعة منصة'),
        ('tipper', 'قالبة'),
        ('enclosed', 'مغلقة'),
        ('livestock', 'نقل حيوانات'),
        ('other', 'أخرى'),
    ]
    
    CONDITION_CHOICES = [
        ('excellent', 'ممتازة'),
        ('good', 'جيدة'),
        ('fair', 'متوسطة'),
        ('poor', 'سيئة'),
    ]
    
    # المعلومات الأساسية
    plate_number = models.CharField(
        max_length=20, 
        unique=True, 
        verbose_name='رقم لوحة المقطورة',
        validators=[RegexValidator(
            r'^[\u0600-\u06FFa-zA-Z0-9]+(?:[ -][\u0600-\u06FFa-zA-Z0-9]+)*$',
            'يجب أن يتكون رقم لوحة المقطورة من حروف وأرقام فقط',
        )]
    )
    image = models.ImageField(upload_to='trailers/', blank=True, null=True, verbose_name='صورة المقطورة')
    trailer_type = models.CharField(
        max_length=20, 
        choices=TRAILER_TYPE_CHOICES, 
        default='flatbed',
        verbose_name='نوع المقطورة'
    )
    color = models.CharField(max_length=30, blank=True, verbose_name='اللون')
    manufacture_year = models.IntegerField(
        validators=[MinValueValidator(1980), MaxValueValidator(2050)],
        verbose_name='سنة التصنيع'
    )
    
    # معلومات الحمولة
    capacity_tons = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='السعة (طن)'
    )
    tare_weight = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='وزن الجسم الفارغ (طن)'
    )
    gross_weight = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='الوزن الإجمالي الأقصى (طن)'
    )
    number_of_tyres = models.IntegerField(
        default=8,
        validators=[MinValueValidator(2), MaxValueValidator(20)],
        verbose_name='عدد الإطارات'
    )
    tyre_condition = models.CharField(
        max_length=20,
        choices=CONDITION_CHOICES,
        default='good',
        verbose_name='حالة الإطارات'
    )
    
    # معلومات الحالة والصيانة
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='available', 
        verbose_name='الحالة'
    )
    condition_status = models.CharField(
        max_length=20,
        choices=CONDITION_CHOICES,
        default='good',
        verbose_name='حالة المقطورة'
    )
    last_maintenance_date = models.DateField(
        blank=True, 
        null=True, 
        verbose_name='آخر تاريخ صيانة'
    )
    next_maintenance_date = models.DateField(
        blank=True, 
        null=True, 
        verbose_name='موعد الصيانة التالية'
    )
    last_inspection_date = models.DateField(
        blank=True, 
        null=True, 
        verbose_name='آخر تاريخ فحص'
    )
    
    # التأمين والترخيص
    insurance_number = models.CharField(
        max_length=50, 
        blank=True, 
        verbose_name='رقم بوليصة التأمين'
    )
    insurance_expiry = models.DateField(
        blank=True, 
        null=True, 
        verbose_name='انتهاء التأمين'
    )
    license_expiry = models.DateField(
        blank=True, 
        null=True, 
        verbose_name='انتهاء الترخيص'
    )
    
    # معلومات التنظيم
    branch = models.ForeignKey(
        Branch, 
        on_delete=models.PROTECT, 
        verbose_name='الفرع',
        related_name='trailers'
    )
    responsible_person = models.ForeignKey(
        'authentication.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managed_trailers',
        verbose_name='المسؤول'
    )
    
    # ملاحظات
    notes = models.TextField(blank=True, null=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مقطورة'
        verbose_name_plural = 'المقاطير'
        ordering = ['plate_number']
        indexes = [
            models.Index(fields=['plate_number']),
            models.Index(fields=['status']),
            models.Index(fields=['branch']),
        ]

    def __str__(self):
        return f"{self.plate_number} ({self.get_trailer_type_display()})"

    @property
    def is_available(self):
        return self.status == 'available'
    
    @property
    def needs_maintenance(self):
        """تحديد ما إذا كانت المقطورة بحاجة إلى صيانة"""
        from datetime import date
        if self.next_maintenance_date:
            return self.next_maintenance_date <= date.today()
        return False
    
    @property
    def insurance_is_valid(self):
        """التحقق من صلاحية التأمين"""
        from datetime import date
        if self.insurance_expiry:
            return self.insurance_expiry >= date.today()
        return False
    
    @property
    def license_is_valid(self):
        """التحقق من صلاحية الترخيص"""
        from datetime import date
        if self.license_expiry:
            return self.license_expiry >= date.today()
        return False


class TrailerPhoneNumber(models.Model):
    """نموذج أرقام الهاتف للمقطورة (للتواصل مع الفريق المسؤول)"""
    PHONE_TYPE_CHOICES = [
        ('primary', 'أساسي'),
        ('secondary', 'ثانوي'),
        ('emergency', 'طوارئ'),
        ('other', 'أخرى'),
    ]
    
    trailer = models.ForeignKey(
        Trailer,
        on_delete=models.CASCADE,
        related_name='phone_numbers',
        verbose_name='المقطورة'
    )
    phone_number = models.CharField(
        max_length=11,
        validators=[RegexValidator(r'^[0-9]{11}$', 'يجب أن يكون الرقم 11 رقم')],
        verbose_name='رقم الهاتف'
    )
    phone_type = models.CharField(
        max_length=20,
        choices=PHONE_TYPE_CHOICES,
        default='primary',
        verbose_name='نوع الهاتف'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'هاتف المقطورة'
        verbose_name_plural = 'هواتف المقاطير'
        unique_together = ['trailer', 'phone_number']

    def __str__(self):
        return f"{self.trailer.plate_number} - {self.phone_number}"


class TrailerMaintenanceLog(models.Model):
    """سجل صيانة المقطورة"""
    MAINTENANCE_TYPE_CHOICES = [
        ('routine', 'صيانة دورية'),
        ('repair', 'إصلاح'),
        ('inspection', 'فحص'),
        ('tire_change', 'تغيير إطارات'),
        ('other', 'أخرى'),
    ]
    
    trailer = models.ForeignKey(
        Trailer,
        on_delete=models.CASCADE,
        related_name='maintenance_logs',
        verbose_name='المقطورة'
    )
    maintenance_type = models.CharField(
        max_length=20,
        choices=MAINTENANCE_TYPE_CHOICES,
        verbose_name='نوع الصيانة'
    )
    maintenance_date = models.DateField(verbose_name='تاريخ الصيانة')
    description = models.TextField(verbose_name='وصف الصيانة')
    cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name='التكلفة'
    )
    technician_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='اسم الفني'
    )
    next_maintenance_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='موعد الصيانة التالية'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        'authentication.User',
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='تم بواسطة'
    )

    class Meta:
        verbose_name = 'سجل صيانة المقطورة'
        verbose_name_plural = 'سجلات صيانة المقاطير'
        ordering = ['-maintenance_date']

    def __str__(self):
        return f"{self.trailer.plate_number} - {self.get_maintenance_type_display()} - {self.maintenance_date}"

class Vehicle(models.Model):
    STATUS_CHOICES = [
        ('maintenance', 'في الصيانة'),
        ('pending_license', 'مستنية الترخيص'),
        ('ready', 'جاهزة للشغل'),
        ('active', 'شغالة'),
        ('in_journey', 'في مشوار'),
        ('in_garage', 'في الجراج'),
        ('retired', 'خارجة من الخدمة'),
    ]
    
    FUEL_TYPE_CHOICES = [
        ('diesel', 'ديزل'),
        ('petrol', 'بنزين'),
        ('gas', 'غاز'),
        ('electric', 'كهربائي'),
        ('hybrid', 'هجين'),
    ]
    
    CONDITION_CHOICES = [
        ('excellent', 'ممتازة'),
        ('good', 'جيدة'),
        ('fair', 'متوسطة'),
        ('poor', 'سيئة'),
    ]
    
    # المعلومات الأساسية
    plate_number = models.CharField(max_length=20, unique=True, verbose_name='رقم اللوحة')
    image = models.ImageField(upload_to='vehicles/', blank=True, null=True, verbose_name='صورة العربية')
    chassis_number = models.CharField(max_length=50, blank=True, verbose_name='رقم الشاسيه')
    engine_number = models.CharField(max_length=50, blank=True, verbose_name='رقم الموتور')
    make = models.CharField(max_length=50, verbose_name='الماركة')
    model = models.CharField(max_length=50, verbose_name='الموديل')
    year = models.IntegerField(verbose_name='سنة الصنع')
    vehicle_type = models.CharField(max_length=50, default='شاحنة نقل', verbose_name='نوع العربية')
    
    # معلومات المحرك والوقود
    fuel_type = models.CharField(max_length=20, choices=FUEL_TYPE_CHOICES, default='diesel', verbose_name='نوع الوقود')
    fuel_tank_capacity = models.DecimalField(max_digits=8, decimal_places=2, default=100, verbose_name='سعة خزان الوقود (لتر)')
    engine_type = models.CharField(max_length=100, blank=True, verbose_name='نوع المحرك')
    engine_power = models.IntegerField(blank=True, null=True, verbose_name='قوة المحرك (حصان)')
    
    # معلومات الحمولة والقدرة
    load_capacity = models.DecimalField(max_digits=8, decimal_places=2, default=5, verbose_name='سعة الحمولة (طن)')
    number_of_axles = models.IntegerField(default=2, verbose_name='عدد المحاور')
    max_speed = models.IntegerField(blank=True, null=True, verbose_name='السرعة القصوى (كم/س)')
    
    # معلومات الصيانة والحالة
    current_mileage = models.IntegerField(default=0, verbose_name='عداد العربية (كم)')
    condition_status = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='good', verbose_name='حالة العربية')
    
    # التواريخ المهمة
    purchase_date = models.DateField(blank=True, null=True, verbose_name='تاريخ الشراء')
    license_expiry = models.DateField(blank=True, null=True, verbose_name='انتهاء الترخيص')
    insurance_expiry = models.DateField(blank=True, null=True, verbose_name='انتهاء التأمين')
    
    # الحالة والعلاقات
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_garage', verbose_name='حالة العربية التشغيلية')
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, verbose_name='الفرع')
    trailer = models.ForeignKey(Trailer, on_delete=models.SET_NULL, null=True, blank=True, related_name='vehicles', verbose_name='المقطورة')
    oil_type = models.ForeignKey('settings.OilType', on_delete=models.SET_NULL, null=True, blank=True, related_name='default_vehicles', verbose_name='نوع الزيت')
    responsible_person = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='managed_vehicles', verbose_name='المسؤول')
    notes = models.TextField(blank=True, null=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عربية'
        verbose_name_plural = 'العربيات'

    def __str__(self):
        return f"{self.make} {self.model} ({self.plate_number})"

    @property
    def is_available(self):
        # المركبة متاحة إذا لم تكن في الحالات المحظورة
        return self.status not in ['in_journey', 'maintenance', 'retired']

class VehicleLifecycleTimeline(models.Model):
    """Track vehicle status changes through lifecycle"""
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='lifecycle_timeline')
    from_status = models.CharField(max_length=50, verbose_name='من الحالة')
    to_status = models.CharField(max_length=50, verbose_name='إلى الحالة')
    changed_at = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, verbose_name='تم بواسطة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')

    class Meta:
        verbose_name = 'تحرك دورة حياة المركبة'
        verbose_name_plural = 'تحركات دورة حياة المركبات'
        ordering = ['-changed_at']

    def __str__(self):
        return f"{self.vehicle.plate_number}: {self.from_status} → {self.to_status}"


class TrailerAssignment(models.Model):
    """تاريخ ربط المقطورة بالسيارة مع الاحتفاظ بكل الفترات السابقة."""
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='trailer_assignments')
    trailer = models.ForeignKey(Trailer, on_delete=models.PROTECT, related_name='assignment_history')
    assigned_at = models.DateTimeField(default=timezone.now)
    released_at = models.DateTimeField(null=True, blank=True)
    assigned_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='trailer_assignments_created')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-assigned_at']
        constraints = [
            models.UniqueConstraint(
                fields=['vehicle'], condition=models.Q(released_at__isnull=True),
                name='unique_active_trailer_per_vehicle',
            ),
            models.UniqueConstraint(
                fields=['trailer'], condition=models.Q(released_at__isnull=True),
                name='unique_active_vehicle_per_trailer',
            ),
        ]
        indexes = [
            models.Index(fields=['vehicle', '-assigned_at']),
            models.Index(fields=['trailer', '-assigned_at']),
        ]

    @property
    def is_active(self):
        return self.released_at is None

    def __str__(self):
        return f"{self.vehicle.plate_number} ← {self.trailer.plate_number}"

class VehicleStatusHistory(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='status_history')
    status = models.CharField(max_length=20, choices=Vehicle.STATUS_CHOICES)
    changed_at = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = 'سجل حالة المركبة'
        verbose_name_plural = 'سجلات حالات المركبات'
        ordering = ['-changed_at']
