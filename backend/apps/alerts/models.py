from django.db import models
from django.utils import timezone
from apps.vehicles.models import Vehicle
from apps.authentication.models import DriverProfile

class Alert(models.Model):
    """نظام التنبيهات المركزي"""
    ALERT_TYPE_CHOICES = [
        ('license_expiring', 'رخصة القيادة تنتهي'),
        ('license_expired', 'رخصة القيادة منتهية'),
        ('insurance_expiring', 'التأمين ينتهي'),
        ('insurance_expired', 'التأمين منتهي'),
        ('inspection_expiring', 'الفحص ينتهي'),
        ('inspection_expired', 'الفحص منتهي'),
        ('monthly_inspection_due', 'الفحص الشهري مستحق'),
        ('violation_pending', 'مخالفة معلقة'),
        ('violation_overdue', 'مخالفة متأخرة الدفع'),
        ('maintenance_due', 'صيانة مستحقة'),
        ('vehicle_in_maintenance', 'المركبة قيد الصيانة'),
        ('rental_payment_due', 'دفعة إيجار مستحقة'),
        ('rental_payment_overdue', 'دفعة إيجار متأخرة'),
        ('rental_contract_expiring', 'عقد الإيجار ينتهي'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'منخفضة'),
        ('medium', 'متوسطة'),
        ('high', 'عالية'),
        ('urgent', 'عاجلة'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'نشط'),
        ('acknowledged', 'مقر به'),
        ('resolved', 'تم حله'),
    ]
    
    alert_type = models.CharField(max_length=50, choices=ALERT_TYPE_CHOICES, verbose_name='نوع التنبيه')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name='الأولوية')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='الحالة')
    
    # الربط بالكيانات
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, null=True, blank=True, related_name='alerts', verbose_name='المركبة')
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='alerts', verbose_name='السائق')
    
    # التفاصيل
    title = models.CharField(max_length=200, verbose_name='العنوان')
    description = models.TextField(verbose_name='الوصف التفصيلي')
    expiry_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الانتهاء')
    days_remaining = models.IntegerField(null=True, blank=True, verbose_name='الأيام المتبقية')
    
    # المرجع
    related_id = models.IntegerField(null=True, blank=True, verbose_name='معرف الكيان المرتبط')
    related_model = models.CharField(max_length=50, null=True, blank=True, verbose_name='نموذج الكيان')  # 'traffic_document', 'violation', etc
    
    # الحالة
    is_read = models.BooleanField(default=False, verbose_name='تم قراءته')
    acknowledged_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الإقرار')
    acknowledged_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='acknowledged_alerts', verbose_name='من أقر به')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'تنبيه'
        verbose_name_plural = 'التنبيهات'
        ordering = ['-priority', '-created_at']
        indexes = [
            models.Index(fields=['status', 'priority']),
            models.Index(fields=['vehicle', 'alert_type']),
            models.Index(fields=['driver', 'alert_type']),
        ]

    def __str__(self):
        if self.vehicle:
            obj = f"المركبة: {self.vehicle.plate_number}"
        elif self.driver:
            obj = f"السائق: {self.driver.user.first_name}"
        else:
            obj = "عام"
        return f"{self.get_alert_type_display()} - {obj}"
    
    @classmethod
    def create_traffic_document_alert(cls, traffic_document, days_before=30):
        """إنشاء تنبيه وثيقة مرور"""
        today = timezone.now().date()
        days_left = (traffic_document.expiry_date - today).days
        
        if days_left <= 0:
            alert_type = 'license_expired' if 'license' in traffic_document.document_type else 'insurance_expired'
            priority = 'urgent'
        elif days_left <= days_before:
            alert_type = 'license_expiring' if 'license' in traffic_document.document_type else 'insurance_expiring'
            priority = 'high'
        else:
            return None  # لا نحتاج تنبيه
        
        # التحقق من عدم وجود تنبيه نشط مماثل
        existing = cls.objects.filter(
            alert_type=alert_type,
            vehicle=traffic_document.vehicle,
            driver=traffic_document.driver,
            status__in=['active', 'acknowledged']
        ).exists()
        
        if existing:
            return None  # تنبيه موجود بالفعل
        
        return cls.objects.create(
            alert_type=alert_type,
            priority=priority,
            vehicle=traffic_document.vehicle,
            driver=traffic_document.driver,
            title=f"{traffic_document.get_document_type_display()} - {traffic_document.document_number}",
            description=f"{traffic_document.get_document_type_display()} ينتهي في {traffic_document.expiry_date}",
            expiry_date=traffic_document.expiry_date,
            days_remaining=days_left,
            related_id=traffic_document.id,
            related_model='traffic_document'
        )
    
    @classmethod
    def create_violation_alert(cls, violation):
        """إنشاء تنبيه مخالفة"""
        return cls.objects.create(
            alert_type='violation_pending',
            priority='medium',
            vehicle=violation.vehicle,
            driver=violation.driver,
            title=f"مخالفة {violation.violation_number}",
            description=f"مخالفة {violation.get_violation_type_display()} - المبلغ: {violation.amount} ج.م",
            days_remaining=None,
            related_id=violation.id,
            related_model='traffic_violation'
        )
    
    @classmethod
    def create_maintenance_alert(cls, maintenance):
        """إنشاء تنبيه صيانة"""
        return cls.objects.create(
            alert_type='vehicle_in_maintenance',
            priority='high',
            vehicle=maintenance.vehicle,
            title=f"صيانة {maintenance.vehicle.plate_number}",
            description=f"صيانة {maintenance.get_type_display()} - {maintenance.description}",
            days_remaining=None,
            related_id=maintenance.id,
            related_model='maintenance'
        )
    
    @classmethod
    def create_rental_alert(cls, rental_contract, alert_type):
        """إنشاء تنبيه إيجار"""
        return cls.objects.create(
            alert_type=alert_type,
            priority='medium' if 'overdue' not in alert_type else 'high',
            title=f"تنبيه إيجار - {rental_contract.rental_shop.name}",
            description=f"المستأجر: {rental_contract.tenant_name} - المبلغ: {rental_contract.rent_amount} ج.م",
            expiry_date=rental_contract.end_date if 'expiring' in alert_type else None,
            days_remaining=rental_contract.days_remaining if 'expiring' in alert_type else None,
            related_id=rental_contract.id,
            related_model='rental_contract'
        )


class AlertLog(models.Model):
    """سجل التنبيهات - للمراجعة التاريخية"""
    alert_type = models.CharField(max_length=50, verbose_name='نوع التنبيه')
    priority = models.CharField(max_length=20, verbose_name='الأولوية')
    
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='المركبة')
    driver = models.ForeignKey(DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='السائق')
    
    title = models.CharField(max_length=200, verbose_name='العنوان')
    description = models.TextField(verbose_name='الوصف')
    
    action_taken = models.TextField(blank=True, verbose_name='الإجراء المتخذ')
    resolved_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='من حله')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الحل')
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سجل تنبيه'
        verbose_name_plural = 'سجلات التنبيهات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.alert_type} - {self.created_at.strftime('%Y-%m-%d')}"
