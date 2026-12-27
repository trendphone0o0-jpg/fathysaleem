from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator

class RentalShop(models.Model):
    """المحلات المؤجرة - ملك الجراج"""
    STATUS_CHOICES = [
        ('active', 'نشط'),
        ('inactive', 'غير نشط'),
        ('maintenance', 'قيد الصيانة'),
    ]
    
    name = models.CharField(max_length=100, verbose_name='اسم المحل')
    location = models.CharField(max_length=200, verbose_name='الموقع')
    description = models.TextField(blank=True, verbose_name='الوصف')
    
    # معلومات المحل
    area_sqm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='المساحة (متر)')
    shop_number = models.CharField(max_length=20, blank=True, verbose_name='رقم المحل')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='الحالة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'محل مؤجر'
        verbose_name_plural = 'المحلات المؤجرة'
        ordering = ['location', 'name']

    def __str__(self):
        return f"{self.name} - {self.location}"
    
    @property
    def active_contract(self):
        """الحصول على العقد النشط الحالي"""
        today = timezone.now().date()
        return self.contracts.filter(
            start_date__lte=today,
            end_date__gte=today,
            is_active=True
        ).first()


class RentalContract(models.Model):
    """عقود الإيجار"""
    STATUS_CHOICES = [
        ('active', 'نشط'),
        ('expired', 'منتهي'),
        ('cancelled', 'ملغى'),
        ('suspended', 'معلق'),
    ]
    
    RENT_TYPE_CHOICES = [
        ('monthly', 'شهري'),
        ('yearly', 'سنوي'),
        ('custom', 'مخصص'),
    ]
    
    rental_shop = models.ForeignKey(RentalShop, on_delete=models.CASCADE, related_name='contracts', verbose_name='المحل')
    
    # بيانات المستأجر
    tenant_name = models.CharField(max_length=100, verbose_name='اسم المستأجر')
    tenant_phone = models.CharField(max_length=20, verbose_name='هاتف المستأجر')
    tenant_id_number = models.CharField(max_length=50, blank=True, verbose_name='رقم الهوية/الجواز')
    tenant_address = models.TextField(blank=True, verbose_name='عنوان المستأجر')
    
    # تفاصيل العقد
    start_date = models.DateField(verbose_name='تاريخ البدء')
    end_date = models.DateField(verbose_name='تاريخ النهاية')
    rent_amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], verbose_name='مبلغ الإيجار')
    rent_type = models.CharField(max_length=20, choices=RENT_TYPE_CHOICES, default='monthly', verbose_name='نوع الإيجار')
    
    # التفاصيل الإضافية
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='مبلغ الضمان')
    deposit_paid = models.BooleanField(default=False, verbose_name='تم دفع الضمان')
    
    # الحالة
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='الحالة')
    is_active = models.BooleanField(default=True, verbose_name='نشط حالياً')
    
    # الملاحظات
    contract_notes = models.TextField(blank=True, verbose_name='ملاحظات العقد')
    attachment = models.FileField(upload_to='rental_contracts/', blank=True, null=True, verbose_name='الملف المرفق (صورة العقد)')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عقد إيجار'
        verbose_name_plural = 'عقود الإيجار'
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.rental_shop.name} - {self.tenant_name} ({self.get_rent_type_display()})"
    
    @property
    def days_remaining(self):
        """الأيام المتبقية من العقد"""
        today = timezone.now().date()
        delta = self.end_date - today
        return max(0, delta.days)
    
    @property
    def is_expiring_soon(self):
        """هل العقد ينتهي في الشهر القادم"""
        return 0 <= self.days_remaining <= 30
    
    @property
    def is_expired(self):
        """هل انتهى العقد"""
        return self.days_remaining == 0
    
    def save(self, *args, **kwargs):
        # تحديث الحالة تلقائياً
        today = timezone.now().date()
        if self.end_date < today:
            self.status = 'expired'
            self.is_active = False
        elif self.start_date <= today <= self.end_date:
            self.status = 'active'
            self.is_active = True
        
        super().save(*args, **kwargs)


class RentalPayment(models.Model):
    """سجل الدفعات"""
    PAYMENT_STATUS_CHOICES = [
        ('completed', 'مكتملة'),
        ('pending', 'معلقة'),
        ('failed', 'فشلت'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'نقداً'),
        ('check', 'شيك'),
        ('transfer', 'تحويل بنكي'),
        ('card', 'بطاقة ائتمان'),
    ]
    
    rental_contract = models.ForeignKey(RentalContract, on_delete=models.CASCADE, related_name='payments', verbose_name='العقد')
    
    # تفاصيل الدفعة
    payment_date = models.DateField(verbose_name='تاريخ الدفع')
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], verbose_name='المبلغ المدفوع')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, verbose_name='طريقة الدفع')
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='completed', verbose_name='الحالة')
    
    # التفاصيل
    period_start = models.DateField(verbose_name='بدية الفترة')
    period_end = models.DateField(verbose_name='نهاية الفترة')
    
    reference_number = models.CharField(max_length=100, blank=True, verbose_name='رقم الإيصال/المرجع')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, verbose_name='من سجلها')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'دفعة إيجار'
        verbose_name_plural = 'دفعات الإيجار'
        ordering = ['-payment_date']

    def __str__(self):
        return f"دفعة {self.rental_contract.rental_shop.name} - {self.amount} ج.م"


class RentalAlert(models.Model):
    """تنبيهات الإيجار"""
    ALERT_TYPE_CHOICES = [
        ('payment_due', 'دفعة مستحقة'),
        ('contract_expiring', 'العقد ينتهي'),
        ('payment_late', 'الدفعة متأخرة'),
    ]
    
    rental_contract = models.ForeignKey(RentalContract, on_delete=models.CASCADE, related_name='alerts', verbose_name='العقد')
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPE_CHOICES, verbose_name='نوع التنبيه')
    alert_date = models.DateField(verbose_name='تاريخ التنبيه')
    
    is_read = models.BooleanField(default=False, verbose_name='تم قراءته')
    message = models.TextField(verbose_name='رسالة التنبيه')
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تنبيه إيجار'
        verbose_name_plural = 'تنبيهات الإيجار'
        ordering = ['-alert_date']

    def __str__(self):
        return f"{self.get_alert_type_display()} - {self.rental_contract.rental_shop.name}"
