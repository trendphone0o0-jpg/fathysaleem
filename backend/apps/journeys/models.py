from decimal import Decimal

from django.db import models
from django.db.models import Sum, Count
from django.utils import timezone
from apps.authentication.models import User, DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle, Trailer
from apps.companies.models import Company, Route
from apps.settings.models import SystemSettings

def get_today():
    """Return today's date"""
    return timezone.now().date()

class Journey(models.Model):
    STATUS_CHOICES = [
        ('created', 'متسجل'),
        ('on_way', 'شغال'),
        ('completed', 'مقفول'),
        ('broken', 'ملغي'),
    ]
    
    journey_number = models.CharField(max_length=20, unique=True, verbose_name='رقم المشوار')
    driver = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='السواق')
    assistant_driver = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name='assistant_journeys', verbose_name='السواق المساعد')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, verbose_name='العربية')
    trailer = models.ForeignKey(Trailer, on_delete=models.SET_NULL, null=True, blank=True, related_name='journeys', verbose_name='المقطورة')
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, verbose_name='الفرع')
    start_date = models.DateTimeField(default=timezone.now, verbose_name='ميعاد بداية المشوار')
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='ميعاد رجوع المشوار')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='created', verbose_name='حالة المشوار')
    total_distance = models.IntegerField(default=0, verbose_name='المسافة الإجمالية (كم)')
    total_fuel_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='إجمالي تكلفة الوقود')
    final_expenses = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='المصروفات النهائية',
    )
    final_salary = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='الراتب النهائي')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='created_journeys', verbose_name='أنشأها')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مشوار'
        verbose_name_plural = 'المشاوير'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.journey_number} - {self.driver.username}"

    @property
    def nights_count(self):
        """عدد الليالي = الفرق بين تاريخ نهاية الرحلة وتاريخ بدايتها.

        يتم حسابها بناءً على الفرق بين التاريخين فقط حتى تُعتبر الماضيات التي
        تعبر منتصف الليل ليلة واحدة.
        """
        if self.start_date and self.end_date:
            start = self.start_date
            end = self.end_date
            if timezone.is_aware(start):
                start = timezone.localtime(start)
            if timezone.is_aware(end):
                end = timezone.localtime(end)
            duration_days = (end.date() - start.date()).days
            return max(0, duration_days)
        return 0

    @property
    def night_allowance_rate(self):
        """الحصول على سعر الليلة من إعدادات النظام (مركز التنبيهات)"""
        settings = SystemSettings.get_settings()
        return settings.night_allowance_rate

    @property
    def night_allowance_total(self):
        """إجمالي مكافأة الليل = عدد الليالي × سعر الليلة من المركز"""
        return self.nights_count * self.night_allowance_rate

    @property
    def total_salaries(self):
        return self.legs.aggregate(total=Sum('salary'))['total'] or 0

    @property
    def total_nollon(self):
        """Count the garage fare once per journey, from its primary leg."""
        return self.legs.filter(sequence_number=1).aggregate(total=Sum('nollon'))['total'] or 0

    @property
    def total_expenses(self):
        if self.final_expenses is not None:
            return self.final_expenses
        return self.legs.aggregate(total=Sum('expenses'))['total'] or 0

    @property
    def total_advances(self):
        """إجمالي السلف المنفصلة فقط، دون احتساب العهدة التي أُنشئت تلقائيًا من الرحلة."""
        return self.advances.filter(request_status='approved').exclude(reason='عهدة بدء الرحلة').aggregate(total=Sum('amount'))['total'] or 0

    @property
    def total_custody(self):
        """Sum custody recorded against the journey's primary and sub-legs."""
        return self.legs.aggregate(total=Sum('advance_amount'))['total'] or Decimal('0')

    @property
    def total_advance_remaining(self):
        """Remaining custody after deducting leg expenses from the journey custody amount."""
        total_custody = self.total_custody
        total_expenses = self.total_custody_expenses
        remaining = max(0, total_custody - total_expenses)
        return remaining

    @property
    def custody_refund(self):
        """الفرق لصالح السائق عندما تكون المصروفات أعلى من قيمة العهدة."""
        total_custody = self.total_custody
        total_expenses = self.total_custody_expenses
        return max(0, total_expenses - total_custody)

    @property
    def fuel_paid_from_custody(self):
        return self.fuel_transactions.filter(
            funding_source='driver_custody',
        ).aggregate(total=Sum('amount_paid_at_purchase'))['total'] or Decimal('0')

    @property
    def total_custody_expenses(self):
        return self.total_expenses + self.fuel_paid_from_custody

    def calculate_final_salary(self):
        """
        حساب الراتب النهائي للسائق:

        - الراتب الأساسي للرحلات الفرعية/الأساسية هو أساس الحساب.
        - بدل الليل يُضاف إلى الراتب الأساسي.
        - السلفة المنفصلة تُخصم من الراتب.
        - إذا تجاوزت المصروفات الممولة من العهدة إجمالي العهدة، يُضاف الفرق + النولون إلى الراتب النهائي.
        - إذا كانت العهدة المتبقية بعد المصروفات غير صفرية، تُخصم من الراتب.
        - يُخصم فقط المتبقي من العهدة بعد المصروفات، دون إعادة خصم أصل العهدة.
        - تكلفة الوقود لا تُخصم من راتب السائق، بل تُستبعد من حساب العائد.
        """
        incomes = self.night_allowance_total + self.total_salaries
        fuel_cost_total = self.fuel_transactions.aggregate(total=Sum('total'))['total']
        if fuel_cost_total is None:
            fuel_cost_total = self.legs.aggregate(total=Sum('fuel_cost'))['total'] or Decimal('0')
        custody_fuel_paid = self.fuel_paid_from_custody

        if self.custody_refund > 0 and (
            fuel_cost_total == 0 or custody_fuel_paid > 0
        ):
            incomes += self.total_nollon + self.custody_refund
            deductions = self.total_advances
        else:
            deductions = self.total_advances + self.total_advance_remaining

        final_salary = max(0, incomes - deductions)
        return final_salary

    def recalculate_totals(self):
        """Recalculate cached total fields on the Journey and persist them.

        This updates `total_distance` and `total_fuel_cost` from legs and fuel transactions.
        Also touch `final_salary` if already set to keep consistency.
        """
        totals = self.legs.aggregate(
            distance=Sum('distance_km'),
            fuel=Sum('fuel_cost')
        )
        distance = totals.get('distance') or 0
        fuel_transactions_total = self.fuel_transactions.aggregate(total=Sum('total'))['total']
        fuel = fuel_transactions_total if fuel_transactions_total is not None else (totals.get('fuel') or Decimal('0'))
        self.total_distance = distance
        self.total_fuel_cost = fuel
        # Optionally update final_salary calculation if it was already set
        if self.final_salary is not None:
            self.final_salary = self.calculate_final_salary()
        self.save()


class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)
    object_id = models.IntegerField(null=True, blank=True)
    data = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سجل تدقيق'
        verbose_name_plural = 'سجلات التدقيق'

    def __str__(self):
        return f"{self.action} - {self.model_name}({self.object_id}) by {self.user} at {self.created_at}"

class Leg(models.Model):
    TRIP_TYPE_CHOICES = [
        ('company', 'مشوار شركة'),
        ('private', 'مشوار خاص'),
    ]
    CARGO_TYPE_CHOICES = [
        ('ton', 'طن'),
        ('pallet', 'بالة'),
    ]
    SALARY_TYPE_CHOICES = [
        ('ton', 'حمولة بالطن'),
        ('pallet_24', 'بالتة 24'),
        ('pallet_26', 'بالتة 26'),
        ('pallet_28', 'بالتة 28'),
    ]
    
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name='legs', verbose_name='المشوار الرئيسي')
    sequence_number = models.IntegerField(verbose_name='ترتيب المشوار')
    leg_date = models.DateField(default=get_today, verbose_name='تاريخ المشوار الفرعي')
    start_date = models.DateTimeField(default=timezone.now, verbose_name='تاريخ ووقت البداية')
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ ووقت النهاية')
    from_location = models.CharField(max_length=100, verbose_name='من')
    to_location = models.CharField(max_length=100, verbose_name='لحد')
    cargo_type = models.CharField(max_length=10, choices=CARGO_TYPE_CHOICES, blank=True, verbose_name='نوع الحمولة')
    loading_location = models.CharField(max_length=150, blank=True, verbose_name='مكان التحميل')
    trip_type = models.CharField(max_length=20, choices=TRIP_TYPE_CHOICES, verbose_name='نوع المشوار')
    salary_type = models.CharField(
        max_length=20,
        choices=SALARY_TYPE_CHOICES,
        default='ton',
        verbose_name='نوع الراتب',
    )
    company = models.ForeignKey(Company, on_delete=models.PROTECT, null=True, blank=True, verbose_name='الشركة')
    route = models.ForeignKey(Route, on_delete=models.PROTECT, null=True, blank=True, verbose_name='الخط')
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, null=True, blank=True, related_name='legs', verbose_name='فرع المشوار')
    distance_km = models.IntegerField(verbose_name='المسافة (كم)')
    salary = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='أجرة السواق')
    nollon = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='النولون')
    advance_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='العهدة')
    expenses = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='المصروفات')
    scale_expenses = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='مصاريف الميزان')
    expenses_recorded = models.BooleanField(default=False, verbose_name='تم تسجيل المصروفات')
    fuel_liters = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='كمية السولار (لتر)')
    fuel_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='تكلفة السولار')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مشوار فرعي'
        verbose_name_plural = 'المشاوير الفرعية'
        ordering = ['journey', 'sequence_number']
        unique_together = ['journey', 'sequence_number']

    def __str__(self):
        return f"{self.journey.journey_number} - {self.from_location} → {self.to_location}"
    
    @property
    def accounting_month(self):
        """الشهر المستخدم في المحاسبة الشهرية (بناءً على start_date)."""
        start_date = self.start_date
        if timezone.is_aware(start_date):
            start_date = timezone.localtime(start_date)
        return start_date.month
    
    @property
    def accounting_year(self):
        """السنة المستخدمة في المحاسبة الشهرية (بناءً على start_date)."""
        start_date = self.start_date
        if timezone.is_aware(start_date):
            start_date = timezone.localtime(start_date)
        return start_date.year
    
    @property
    def duration_hours(self):
        """مدة الرحلة بالساعات"""
        if self.start_date and self.end_date:
            duration = self.end_date - self.start_date
            return duration.total_seconds() / 3600
        return 0


class FuelStation(models.Model):
    STATION_TYPE_CHOICES = [
        ('contracted', 'متعاقدة'),
        ('roadside', 'طارئة على الطريق'),
    ]

    name = models.CharField(max_length=150, unique=True, verbose_name='اسم محطة الوقود')
    station_type = models.CharField(
        max_length=20,
        choices=STATION_TYPE_CHOICES,
        default='contracted',
        verbose_name='تصنيف المحطة',
    )
    is_active = models.BooleanField(default=True, verbose_name='نشطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'محطة وقود'
        verbose_name_plural = 'محطات الوقود'
        ordering = ['name']

    def __str__(self):
        return self.name


class FuelTransaction(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'نقدي'),
        ('bank_transfer', 'تحويل بنكي'),
        ('credit', 'آجل'),
    ]
    FUNDING_SOURCE_CHOICES = [
        ('driver_custody', 'عهدة السائق'),
        ('company', 'مدفوع من الشركة'),
    ]

    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name='fuel_transactions', verbose_name='الجولة')
    leg = models.ForeignKey(Leg, on_delete=models.SET_NULL, null=True, blank=True, related_name='fuel_transactions', verbose_name='الرحلة الفرعية')
    station = models.ForeignKey(FuelStation, on_delete=models.SET_NULL, null=True, blank=True, related_name='fuel_transactions', verbose_name='محطة الوقود')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, verbose_name='المركبة')
    station_name = models.CharField(max_length=150, blank=True, verbose_name='محطة الوقود')
    liters = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='اللترات')
    price_per_liter = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='سعر اللتر')
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='الإجمالي')
    amount_paid_at_purchase = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='المدفوع عند الشراء',
    )
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='cash', verbose_name='طريقة الدفع')
    funding_source = models.CharField(
        max_length=20,
        choices=FUNDING_SOURCE_CHOICES,
        default='company',
        verbose_name='مصدر الدفع',
    )
    payment_date = models.DateField(default=timezone.localdate, verbose_name='تاريخ الدفع')
    invoice_number = models.CharField(max_length=100, blank=True, verbose_name='رقم الفاتورة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='fuel_transactions_created', verbose_name='أنشأها')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'معاملة سولار'
        verbose_name_plural = 'معاملات السولار'
        ordering = ['-payment_date', '-created_at']

    def save(self, *args, **kwargs):
        if not self.total:
            self.total = (self.liters or 0) * (self.price_per_liter or 0)
        super().save(*args, **kwargs)

    @property
    def station_payment_allocated(self):
        return self.payment_allocations.aggregate(
            total=Sum('amount'),
        )['total'] or Decimal('0')

    @property
    def amount_paid_total(self):
        return min(
            self.total,
            self.amount_paid_at_purchase + self.station_payment_allocated,
        )

    @property
    def amount_due(self):
        return max(Decimal('0'), self.total - self.amount_paid_total)

    @property
    def payment_status(self):
        if self.amount_due == 0:
            return 'paid'
        if self.amount_paid_total > 0:
            return 'partial'
        return 'deferred'

    def __str__(self):
        return f"{self.journey.journey_number} - {self.liters} لتر"


class FuelStationPayment(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'نقدي'),
        ('bank_transfer', 'تحويل بنكي'),
        ('check', 'شيك'),
    ]

    station = models.ForeignKey(FuelStation, on_delete=models.PROTECT, related_name='payments', verbose_name='محطة الوقود')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='المبلغ')
    payment_date = models.DateField(default=timezone.localdate, verbose_name='تاريخ الدفع')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='cash', verbose_name='طريقة الدفع')
    reference_number = models.CharField(max_length=100, blank=True, verbose_name='رقم المرجع')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='fuel_station_payments_created', verbose_name='سجلها')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'دفعة محطة وقود'
        verbose_name_plural = 'دفعات محطات الوقود'
        ordering = ['-payment_date', '-created_at']

    def __str__(self):
        return f"{self.station.name} - {self.amount}"


class FuelStationPaymentAllocation(models.Model):
    payment = models.ForeignKey(
        FuelStationPayment,
        on_delete=models.CASCADE,
        related_name='allocations',
        verbose_name='دفعة المحطة',
    )
    fuel_transaction = models.ForeignKey(
        FuelTransaction,
        on_delete=models.PROTECT,
        related_name='payment_allocations',
        verbose_name='فاتورة الوقود',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='المبلغ المخصص')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تخصيص دفعة محطة'
        verbose_name_plural = 'تخصيصات دفعات المحطات'
        unique_together = ['payment', 'fuel_transaction']


class JourneySettlement(models.Model):
    STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('approved', 'معتمدة'),
        ('paid', 'مدفوعة'),
        ('carried_forward', 'مرحل'),
        ('cancelled', 'ملغاة'),
    ]

    journey = models.OneToOneField(Journey, on_delete=models.PROTECT, related_name='settlement', verbose_name='الجولة')
    driver_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='أجور الرحلات')
    night_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='أجور الليالي')
    custody_issued = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='العهدة المسلمة')
    approved_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='المصروفات المعتمدة')
    custody_remaining = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='متبقي العهدة')
    advances = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='السلف')
    fuel_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='تكلفة السولار')
    driver_due = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='المستحق للسائق')
    driver_debit = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='الرصيد على السائق')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='حالة التسوية')
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_journey_settlements', verbose_name='اعتمدها')
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'تسوية جولة'
        verbose_name_plural = 'تسويات الجولات'
        ordering = ['-created_at']

    @property
    def driver_result(self):
        if self.driver_due > 0:
            return 'driver_due'
        if self.driver_debit > 0:
            return 'driver_debit'
        return 'balanced'

    def recalculate(self):
        self.driver_salary = self.journey.total_salaries or 0
        self.night_allowance = self.journey.night_allowance_total or 0
        self.custody_issued = self.journey.total_custody or 0
        self.approved_expenses = self.journey.total_custody_expenses or 0
        self.custody_remaining = max(0, self.custody_issued - self.approved_expenses)
        self.advances = self.journey.total_advances or 0
        self.fuel_cost = self.journey.total_fuel_cost or 0
        driver_income = self.driver_salary + self.night_allowance
        driver_deductions = self.advances + self.custody_remaining
        if self.journey.custody_refund > 0 and (
            self.journey.total_fuel_cost == 0 or self.journey.fuel_paid_from_custody > 0
        ):
            driver_income += self.journey.total_nollon + self.journey.custody_refund
            driver_deductions = self.advances
        result = driver_income - driver_deductions
        self.driver_due = max(0, result)
        self.driver_debit = max(0, -result)

    def __str__(self):
        return f"تسوية {self.journey.journey_number}"

class TripCard(models.Model):
    journey = models.OneToOneField(Journey, on_delete=models.CASCADE, verbose_name='الجولة')
    printed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الطباعة')
    returned_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الإرجاع')
    printed_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='printed_cards', null=True, blank=True, verbose_name='طبعها')
    returned_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='returned_cards', null=True, blank=True, verbose_name='استلمها')
    driver_notes = models.TextField(blank=True, verbose_name='ملاحظات السائق')
    staff_notes = models.TextField(blank=True, verbose_name='ملاحظات الموظف')
    is_printed = models.BooleanField(default=False, verbose_name='تم الطباعة')
    is_returned = models.BooleanField(default=False, verbose_name='تم الإرجاع')

    class Meta:
        verbose_name = 'كارت الرحلة'
        verbose_name_plural = 'كارتات الرحلات'

    def __str__(self):
        return f"كارت {self.journey.journey_number}"

class Advance(models.Model):
    REQUEST_STATUS_CHOICES = [
        ('pending', 'قيد المراجعة'),
        ('approved', 'مقبولة'),
        ('rejected', 'مرفوضة'),
    ]

    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name='advances', null=True, blank=True, verbose_name='الجولة')
    driver = models.ForeignKey(User, on_delete=models.PROTECT, related_name='driver_advances', verbose_name='السائق')
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, null=True, blank=True, related_name='advances', verbose_name='الفرع')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='المبلغ')
    reason = models.TextField(verbose_name='السبب')
    request_status = models.CharField(max_length=20, choices=REQUEST_STATUS_CHOICES, default='approved', verbose_name='حالة الطلب')
    is_deducted = models.BooleanField(default=False, verbose_name='تم الخصم')
    given_at = models.DateTimeField(default=timezone.now, verbose_name='تاريخ التسليم')
    given_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='given_advances', verbose_name='سلمها')
    reviewed_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='reviewed_advances', null=True, blank=True, verbose_name='راجعها')
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ المراجعة')

    class Meta:
        verbose_name = 'سلفة'
        verbose_name_plural = 'السلف'

    def __str__(self):
        return f"{self.driver.username} - {self.amount} ج.م"

class Expense(models.Model):
    leg = models.ForeignKey(Leg, on_delete=models.CASCADE, related_name='expense_records', verbose_name='الرحلة')
    amount = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='المبلغ')
    description = models.CharField(max_length=200, verbose_name='الوصف')
    receipt_number = models.CharField(max_length=50, blank=True, verbose_name='رقم الإيصال')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='أضافها')

    class Meta:
        verbose_name = 'مصروف'
        verbose_name_plural = 'المصروفات'

    def __str__(self):
        return f"{self.leg} - {self.amount} ج.م"
