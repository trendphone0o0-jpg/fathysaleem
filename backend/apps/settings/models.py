from decimal import Decimal

from django.db import models
from django.core.validators import MinValueValidator
from django.conf import settings
from django.utils import timezone

class SystemSettings(models.Model):
    """نظام الإعدادات العام للنظام"""
    company_name = models.CharField(
        max_length=200,
        default='فتحي سليم للنقل والتجارة',
        verbose_name='اسم الشركة',
    )
    company_address = models.CharField(
        max_length=300,
        blank=True,
        default='',
        verbose_name='عنوان الشركة',
    )
    company_phone = models.CharField(
        max_length=50,
        blank=True,
        default='',
        verbose_name='تليفون الشركة',
    )
    night_allowance_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=150,
        validators=[MinValueValidator(0)],
        verbose_name="سعر الليلة"
    )
    max_advance = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=5000,
        validators=[MinValueValidator(0)],
        verbose_name="الحد الأقصى للسلفة"
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="آخر من قام بالتحديث"
    )

    class Meta:
        verbose_name = "إعدادات النظام"
        verbose_name_plural = "إعدادات النظام"

    def __str__(self):
        return "إعدادات النظام"

    @classmethod
    def get_settings(cls):
        """الحصول على الإعدادات أو إنشاء إعدادات افتراضية"""
        obj, created = cls.objects.get_or_create(id=1)
        return obj


class OilType(models.Model):
    """أنواع الزيوت ومتطلباتها"""
    name = models.CharField(max_length=100, verbose_name="اسم الزيت")
    emoji = models.CharField(max_length=10, default="🛢️", verbose_name="أيقونة")
    description = models.TextField(blank=True, verbose_name="الوصف")

    # الحد الأدنى المطلوب (باللتر)
    min_required_liters = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name="الحد الأدنى المطلوب (لتر)"
    )

    # حد التحذير (عند الوصول له يظهر تنبيه)
    warning_threshold_liters = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name="حد التحذير (لتر)"
    )

    # معدل الاستهلاك التقريبي لكل 1000 كم
    consumption_rate_per_1000_km = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="استهلاك الزيت لكل 1000 كم"
    )

    # فترة التغيير المقترحة حسب الكيلومترات
    change_interval_km = models.IntegerField(
        default=0,
        verbose_name="فترة التغيير (كم)"
    )

    is_active = models.BooleanField(default=True, verbose_name="نشط")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "نوع الزيت"
        verbose_name_plural = "أنواع الزيوت"
        ordering = ['name']

    def __str__(self):
        return f"{self.emoji} {self.name}"


class VehicleOilLevel(models.Model):
    """مستوى الزيت الحالي لكل سيارة"""
    vehicle = models.ForeignKey(
        'vehicles.Vehicle',
        on_delete=models.CASCADE,
        related_name='oil_levels',
        verbose_name="السيارة"
    )
    oil_type = models.ForeignKey(
        OilType,
        on_delete=models.CASCADE,
        related_name='vehicle_levels',
        verbose_name="نوع الزيت"
    )
    current_liters = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        default=0,
        verbose_name="الكمية الحالية (لتر)"
    )
    last_refill_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="آخر تعبئة"
    )
    last_refill_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="كمية آخر تعبئة"
    )
    last_refill_odometer = models.IntegerField(
        default=0,
        verbose_name="عداد السيارة عند آخر تعبئة"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "مستوى الزيت للسيارة"
        verbose_name_plural = "مستويات الزيوت"
        unique_together = ('vehicle', 'oil_type')

    def __str__(self):
        return f"{self.vehicle.plate_number} - {self.oil_type.name}"

    @property
    def is_below_warning(self):
        """هل المستوى أقل من حد التحذير؟"""
        return self.current_liters < self.oil_type.warning_threshold_liters

    @property
    def is_critical(self):
        """هل المستوى حرج (أقل من الحد الأدنى)؟"""
        return self.current_liters < self.oil_type.min_required_liters

    @property
    def percentage(self):
        """نسبة الزيت الحالي من الحد الأدنى"""
        if self.oil_type.min_required_liters == 0:
            return 0
        return round((float(self.current_liters) / float(self.oil_type.min_required_liters)) * 100, 2)

    @property
    def distance_since_last_refill(self):
        """المسافة المقطوعة منذ آخر تعبئة، باستخدام عداد الرحلات المسجلة للسيارة"""
        current_mileage = int(getattr(self.vehicle, 'current_mileage', 0) or 0)
        return max(0, current_mileage - int(self.last_refill_odometer or 0))

    @property
    def estimated_consumed_liters(self):
        """الزيت المتوقع استهلاكه بناءً على المسافة المقطوعة"""
        if self.distance_since_last_refill <= 0 or self.oil_type.consumption_rate_per_1000_km == 0:
            return Decimal('0.00')

        consumption = (Decimal(self.distance_since_last_refill) / Decimal('1000')) * self.oil_type.consumption_rate_per_1000_km
        return round(consumption, 2)

    @property
    def estimated_remaining_liters(self):
        """الكمية المتبقية من الزيت بناءً على الاستهلاك المتوقع"""
        return max(Decimal('0.00'), self.current_liters - self.estimated_consumed_liters)


class OilTopUp(models.Model):
    vehicle = models.ForeignKey(
        'vehicles.Vehicle',
        on_delete=models.PROTECT,
        related_name='oil_top_ups',
        verbose_name='المركبة',
    )
    oil_type = models.ForeignKey(
        OilType,
        on_delete=models.PROTECT,
        related_name='vehicle_top_ups',
        verbose_name='نوع الزيت',
    )
    refill_date = models.DateTimeField(default=timezone.now, verbose_name='تاريخ التزويد')
    odometer_at_refill = models.PositiveIntegerField(verbose_name='العداد عند التزويد')
    liters = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='الكمية المضافة (لتر)')
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='التكلفة')
    performed_by = models.CharField(max_length=100, blank=True, verbose_name='تم بواسطة')
    invoice_number = models.CharField(max_length=100, blank=True, verbose_name='رقم الفاتورة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تزويد زيت'
        verbose_name_plural = 'تزويدات الزيت'
        ordering = ['-refill_date', '-pk']

    def __str__(self):
        return f"{self.vehicle.plate_number} - {self.liters} لتر"
