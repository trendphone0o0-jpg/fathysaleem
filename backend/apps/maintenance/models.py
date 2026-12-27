from decimal import Decimal
import calendar
import datetime
from django.db import models
from django.utils import timezone
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.authentication.models import User

class ServiceCenter(models.Model):
    """مراكز الخدمة والورش الخارجية المتعاقد معها"""
    SPECIALIZATION_CHOICES = [
        ('engine', 'محركات'),
        ('brakes', 'فرامل'),
        ('electrical', 'كهربائي'),
        ('transmission', 'ناقل حركة'),
        ('general', 'صيانة عامة'),
        ('painting', 'دهان'),
        ('tires', 'إطارات'),
    ]
    
    name = models.CharField(max_length=100, verbose_name='اسم المركز')
    contact_person = models.CharField(max_length=100, verbose_name='جهة الاتصال')
    phone = models.CharField(max_length=20, verbose_name='الهاتف')
    specialization = models.CharField(max_length=20, choices=SPECIALIZATION_CHOICES, verbose_name='التخصص')
    location = models.TextField(blank=True, verbose_name='الموقع')
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='سعر الساعة')
    is_approved = models.BooleanField(default=True, verbose_name='معتمد')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مركز خدمة'
        verbose_name_plural = 'مراكز الخدمة'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} - {self.get_specialization_display()}"


class MaintenanceTechnician(models.Model):
    """عمال الورشة الداخلية للجراج"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='technician_profile', verbose_name='المستخدم')
    specialization = models.CharField(max_length=100, verbose_name='التخصص')
    daily_wage = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='الأجر اليومي')
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='معدل الساعة')
    is_available = models.BooleanField(default=True, verbose_name='متاح')
    experience_years = models.IntegerField(default=0, verbose_name='سنوات الخبرة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'فني صيانة'
        verbose_name_plural = 'فنيو الصيانة'
        ordering = ['user__first_name']

    def __str__(self):
        return f"{self.user.first_name} - {self.specialization}"


class GarageTool(models.Model):
    """Quantity-based inventory for a branch garage's maintenance tools."""
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name='garage_tools')
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=30, default='قطعة')
    quantity = models.PositiveIntegerField(default=0)
    min_stock_level = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['branch__name', 'name']

    def __str__(self):
        return f'{self.name} - {self.branch.name}'


class OilChange(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, verbose_name='المركبة')
    maintenance = models.OneToOneField(
        'maintenance.Maintenance',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='oil_change_record',
        verbose_name='سجل الصيانة',
    )
    oil_type = models.ForeignKey(
        'settings.OilType',
        on_delete=models.PROTECT,
        verbose_name='نوع الزيت',
    )
    change_date = models.DateTimeField(verbose_name='تاريخ التغيير')
    odometer_at_change = models.IntegerField(verbose_name='عداد السيارة عند التغيير')
    liters = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='كمية الزيت (لتر)')
    next_change_at_km = models.IntegerField(verbose_name='التغيير القادم عند')
    cost = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='التكلفة')
    performed_by = models.CharField(max_length=100, verbose_name='تم بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تغيير زيت'
        verbose_name_plural = 'تغييرات الزيوت'
        ordering = ['-change_date']

    def save(self, *args, **kwargs):
        interval_km = self.oil_type.change_interval_km
        self.next_change_at_km = self.odometer_at_change + max(0, interval_km)
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'next_change_at_km' not in update_fields:
            kwargs['update_fields'] = (*update_fields, 'next_change_at_km')
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.vehicle.plate_number} - {self.change_date.strftime('%Y-%m-%d')}"

class Maintenance(models.Model):
    MAINTENANCE_LOCATION_CHOICES = [
        ('internal', 'ورشة الجراج'),
        ('external', 'ورشة خارجية'),
        ('service_center', 'مركز خدمة متعاقد'),
    ]
    
    TYPE_CHOICES = [
        ('oil_change', 'تغيير زيت'),
        ('repair', 'إصلاح'),
        ('inspection', 'فحص'),
        ('painting', 'دهان'),
        ('electrical', 'كهربائي'),
        ('engine', 'محرك'),
        ('brakes', 'فرامل'),
        ('other', 'أخرى'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'معلق'),
        ('in_progress', 'قيد التنفيذ'),
        ('completed', 'مكتمل'),
        ('cancelled', 'ملغى'),
    ]
    
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='maintenance_records', verbose_name='المركبة')
    maintenance_location = models.CharField(max_length=20, choices=MAINTENANCE_LOCATION_CHOICES, default='internal', verbose_name='مكان الصيانة')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='نوع الصيانة')
    oil_type = models.ForeignKey(
        'settings.OilType',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='maintenance_records',
        verbose_name='نوع الزيت',
    )
    oil_liters = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='كمية الزيت عند التغيير (لتر)',
    )
    odometer_at_change = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='عداد المركبة عند تغيير الزيت',
    )
    description = models.TextField(verbose_name='الوصف/الأعطال')
    
    # للورشة الداخلية
    assigned_technician = models.ForeignKey(MaintenanceTechnician, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='الفني المسئول')
    technician_hours = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='ساعات العمل')
    
    # للورشة الخارجية أو مركز الخدمة
    service_center = models.ForeignKey(ServiceCenter, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='مركز الخدمة')
    
    start_date = models.DateTimeField(verbose_name='تاريخ البدء')
    expected_end_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الانتهاء المتوقع')
    actual_end_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الانتهاء الفعلي')
    
    # التكاليف
    parts_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='تكلفة قطع الغيار')
    labor_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='تكلفة العمالة')
    other_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='تكاليف أخرى')
    total_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='التكلفة الإجمالية')
    
    # من يتحمل التكلفة
    cost_responsibility = models.CharField(max_length=20, choices=[('driver', 'السائق'), ('garage', 'الجراج')], default='garage', verbose_name='من يتحمل التكلفة')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات إضافية')
    
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, verbose_name='أنشأها')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'صيانة'
        verbose_name_plural = 'الصيانات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.vehicle.plate_number} - {self.get_type_display()} ({self.get_maintenance_location_display()})"
    
    def calculate_total_cost(self):
        """حساب التكلفة الإجمالية"""
        parts_cost = Decimal(str(self.parts_cost or 0))
        other_cost = Decimal(str(self.other_cost or 0))
        labor_cost = Decimal(str(self.labor_cost or 0))

        if self.maintenance_location == 'internal' and self.assigned_technician and self.technician_hours:
            labor_cost = Decimal(str(self.assigned_technician.hourly_rate)) * Decimal(str(self.technician_hours))
        elif self.maintenance_location == 'service_center' and self.service_center and self.technician_hours:
            labor_cost = Decimal(str(self.service_center.hourly_rate)) * Decimal(str(self.technician_hours))

        self.parts_cost = parts_cost
        self.labor_cost = labor_cost
        self.other_cost = other_cost
        self.total_cost = parts_cost + labor_cost + other_cost
        return self.total_cost
    
    def save(self, *args, **kwargs):
        self.calculate_total_cost()
        super().save(*args, **kwargs)


class MaintenanceCard(models.Model):
    """كارت الصيانة - يُطبع عند دخول السيارة للصيانة"""
    
    maintenance = models.OneToOneField(Maintenance, on_delete=models.CASCADE, related_name='card', verbose_name='سجل الصيانة')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='maintenance_cards', verbose_name='المركبة')
    defect_type = models.CharField(max_length=100, verbose_name='نوع العطل')
    defect_description = models.TextField(verbose_name='وصف العطل/سبب الصيانة')
    printed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الطباعة')
    printed_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='printed_maintenance_cards', verbose_name='طبعها')
    is_printed = models.BooleanField(default=False, verbose_name='تم الطباعة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='created_maintenance_cards', verbose_name='أنشأها')

    class Meta:
        verbose_name = 'كارت صيانة'
        verbose_name_plural = 'كارتات الصيانة'
        ordering = ['-created_at']

    def __str__(self):
        return f"كارت صيانة {self.vehicle.plate_number} - {self.defect_type}"


class MaintenanceReport(models.Model):
    """تقرير الصيانة - يُنشأ بعد اكتمال الصيانة مع التكاليف والنتائج"""
    
    maintenance = models.OneToOneField(Maintenance, on_delete=models.CASCADE, related_name='report', verbose_name='سجل الصيانة')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='maintenance_reports', verbose_name='المركبة')
    maintenance_type = models.CharField(max_length=100, verbose_name='نوع الصيانة')
    
    # تفاصيل التكاليف
    parts_cost = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='تكلفة قطع الغيار')
    labor_cost = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='تكلفة العمالة')
    other_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='تكاليف أخرى')
    total_cost = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='التكلفة الإجمالية')
    
    # الورشة/الفني
    performed_by = models.CharField(max_length=100, verbose_name='من قام بالصيانة')  # اسم الفني أو مركز الخدمة
    service_location = models.CharField(max_length=20, choices=[('internal', 'ورشة الجراج'), ('external', 'ورشة خارجية'), ('service_center', 'مركز خدمة')], verbose_name='موقع الصيانة')
    
    # النتائج والملاحظات
    results_summary = models.TextField(verbose_name='ملخص النتائج')
    parts_replaced = models.TextField(blank=True, verbose_name='القطع المستبدلة')
    defects_fixed = models.TextField(blank=True, verbose_name='الأعطال المصلحة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات إضافية')
    
    # المسئولية المالية
    cost_responsibility = models.CharField(max_length=20, choices=[('driver', 'السائق'), ('garage', 'الجراج')], verbose_name='من يتحمل التكلفة')
    
    # الحالة
    is_completed = models.BooleanField(default=False, verbose_name='مكتملة')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الاكتمال')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='created_maintenance_reports', verbose_name='أنشأها')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'تقرير صيانة'
        verbose_name_plural = 'تقارير الصيانة'
        ordering = ['-created_at']

    def __str__(self):
        return f"تقرير صيانة {self.vehicle.plate_number} - {self.total_cost} ج.م"


class MaintenanceRequest(models.Model):
    """طلب صيانة يتم إنشاؤه عند ظهور العطل أو البلاغ الأولي."""
    REQUEST_TYPE_CHOICES = [
        ('breakdown', 'عطل'),
        ('inspection', 'فحص'),
        ('routine', 'صيانة دورية'),
        ('accident', 'حادث'),
        ('other', 'أخرى'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'منخفض'),
        ('normal', 'عادي'),
        ('high', 'مرتفع'),
        ('critical', 'حرج'),
    ]
    STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('submitted', 'مقدم'),
        ('approved', 'معتمد'),
        ('in_progress', 'قيد التنفيذ'),
        ('completed', 'مكتمل'),
        ('cancelled', 'ملغي'),
    ]

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='maintenance_requests', verbose_name='المركبة')
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPE_CHOICES, default='breakdown', verbose_name='نوع الطلب')
    issue_summary = models.CharField(max_length=255, verbose_name='ملخص المشكلة')
    issue_description = models.TextField(blank=True, verbose_name='وصف المشكلة')
    reported_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='maintenance_requests', verbose_name='أبلغ بواسطة')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal', verbose_name='الأولوية')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='submitted', verbose_name='الحالة')
    approved_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_maintenance_requests', verbose_name='اعتمد بواسطة')
    maintenance = models.OneToOneField(Maintenance, on_delete=models.SET_NULL, null=True, blank=True, related_name='request', verbose_name='صيانة مرتبطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'طلب صيانة'
        verbose_name_plural = 'طلبات الصيانة'
        ordering = ['-created_at']

    def __str__(self):
        return f"طلب صيانة {self.vehicle.plate_number} - {self.get_request_type_display()}"


class MaintenanceOrder(models.Model):
    """أمر الصيانة المعتمد الذي يحتوي على تفاصيل التنفيذ والتكلفة."""
    ORDER_STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('approved', 'معتمد'),
        ('waiting_parts', 'بانتظار القطع'),
        ('in_progress', 'قيد التنفيذ'),
        ('completed', 'مكتمل'),
        ('closed', 'مغلق'),
        ('cancelled', 'ملغي'),
    ]

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='maintenance_orders', verbose_name='المركبة')
    request = models.ForeignKey(MaintenanceRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders', verbose_name='طلب الصيانة')
    maintenance = models.OneToOneField(Maintenance, on_delete=models.SET_NULL, null=True, blank=True, related_name='order', verbose_name='سجل الصيانة')
    order_number = models.CharField(max_length=50, unique=True, verbose_name='رقم الأمر')
    title = models.CharField(max_length=200, verbose_name='عنوان الأمر')
    status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='draft', verbose_name='حالة الأمر')
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='التكلفة التقديرية')
    approved_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_maintenance_orders', verbose_name='اعتمد بواسطة')
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='created_maintenance_orders', verbose_name='أنشأه')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'أمر صيانة'
        verbose_name_plural = 'أوامر الصيانة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order_number} - {self.vehicle.plate_number}"


class AnnualInspection(models.Model):
    RESULT_CHOICES = [('passed', 'ناجح'), ('failed', 'راسب'), ('conditional', 'ناجح بشروط')]

    inspection_number = models.CharField(max_length=60, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='annual_inspections')
    inspector = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='annual_inspections')
    inspection_type = models.CharField(max_length=50, default='annual')
    inspection_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    odometer = models.PositiveIntegerField(default=0)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    inspection_center = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    document = models.FileField(upload_to='annual_inspections/', blank=True, null=True)
    maintenance_request = models.ForeignKey(MaintenanceRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='inspection_records')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-inspection_date']


MONTHLY_INSPECTION_CHECKLIST = [
    ('engine', 'المحرك ومستوى الزيت'),
    ('cooling', 'نظام التبريد والردياتير'),
    ('brakes', 'الفرامل'),
    ('tires', 'الإطارات وضغط الهواء'),
    ('lights', 'الإضاءة والإشارات'),
    ('battery', 'البطارية والتوصيلات الكهربائية'),
    ('steering', 'التوجيه والعفشة'),
    ('fluids', 'السوائل والتسريبات'),
    ('safety', 'معدات السلامة وطفاية الحريق'),
    ('body', 'الهيكل والمرايا والزجاج'),
]
MONTHLY_INSPECTION_RESULTS = [
    ('passed', 'سليم'),
    ('needs_attention', 'يحتاج إلى صيانة'),
    ('not_applicable', 'لا ينطبق'),
]


def next_month_date(value):
    month = value.month + 1
    year = value.year + (month > 12)
    month = (month - 1) % 12 + 1
    return value.replace(year=year, month=month, day=min(value.day, calendar.monthrange(year, month)[1]))


def default_monthly_inspection_due_date():
    today = timezone.localdate()
    return next_month_date(today)


class MonthlyInspectionPlan(models.Model):
    SELECTION_MODE_CHOICES = [
        ('all', 'فحص جميع البنود'),
        ('selected', 'فحص البنود المحددة فقط'),
    ]

    vehicle = models.OneToOneField(
        Vehicle, on_delete=models.CASCADE, related_name='monthly_inspection_plan',
        verbose_name='المركبة',
    )
    selection_mode = models.CharField(max_length=20, choices=SELECTION_MODE_CHOICES, default='all')
    selected_items = models.JSONField(default=list, blank=True)
    next_due_date = models.DateField(default=default_monthly_inspection_due_date)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['next_due_date', 'vehicle__plate_number']

    @property
    def checklist(self):
        if self.selection_mode == 'all':
            return [key for key, _ in MONTHLY_INSPECTION_CHECKLIST]
        return self.selected_items

    def __str__(self):
        return f'الفحص الشهري - {self.vehicle.plate_number}'


class MonthlyVehicleInspection(models.Model):
    plan = models.ForeignKey(
        MonthlyInspectionPlan, on_delete=models.PROTECT, related_name='inspections',
        verbose_name='خطة الفحص',
    )
    due_date = models.DateField(verbose_name='تاريخ استحقاق الفحص')
    inspection_date = models.DateField(verbose_name='تاريخ الفحص')
    results = models.JSONField(default=list)
    notes = models.TextField(blank=True)
    inspector = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, related_name='monthly_vehicle_inspections',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-inspection_date', '-created_at']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'due_date'], name='unique_monthly_vehicle_inspection_due'),
        ]

    def __str__(self):
        return f'فحص {self.plan.vehicle.plate_number} - {self.inspection_date}'


class MaintenanceTask(models.Model):
    STATUS_CHOICES = [('pending', 'معلقة'), ('in_progress', 'قيد التنفيذ'), ('completed', 'مكتملة'), ('cancelled', 'ملغاة')]

    maintenance_order = models.ForeignKey(MaintenanceOrder, on_delete=models.PROTECT, related_name='tasks')
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    worker = models.ForeignKey(MaintenanceTechnician, on_delete=models.SET_NULL, null=True, blank=True, related_name='maintenance_tasks')
    labor_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['id']


class MaintenanceExecution(models.Model):
    EXECUTION_TYPES = [
        ('internal_workshop', 'ورشة داخلية'),
        ('external_service_center', 'مركز خدمة خارجي'),
        ('external_worker', 'عامل خارجي داخل الجراج'),
    ]

    maintenance_order = models.ForeignKey(MaintenanceOrder, on_delete=models.PROTECT, related_name='executions')
    execution_type = models.CharField(max_length=35, choices=EXECUTION_TYPES)
    service_center = models.ForeignKey(ServiceCenter, on_delete=models.PROTECT, null=True, blank=True, related_name='maintenance_executions')
    external_worker_name = models.CharField(max_length=150, blank=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='maintenance_executions_created')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.execution_type == 'external_service_center' and not self.service_center_id:
            raise ValidationError({'service_center': 'مركز الخدمة مطلوب لهذا النوع'})
        if self.execution_type == 'external_worker' and not self.external_worker_name:
            raise ValidationError({'external_worker_name': 'اسم العامل الخارجي مطلوب'})


class MaintenanceDiagnosis(models.Model):
    """تشخيص الصيانة الناتج عن الفحص الفني."""
    maintenance = models.ForeignKey(Maintenance, on_delete=models.CASCADE, related_name='diagnoses', verbose_name='الصيانة')
    diagnosis_summary = models.TextField(verbose_name='ملخص التشخيص')
    root_cause = models.TextField(blank=True, verbose_name='سبب العطل الأساسي')
    recommended_action = models.TextField(blank=True, verbose_name='الإجراء المقترح')
    technician = models.ForeignKey(MaintenanceTechnician, on_delete=models.SET_NULL, null=True, blank=True, related_name='diagnoses', verbose_name='الفني')
    diagnosed_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ التشخيص')

    class Meta:
        verbose_name = 'تشخيص صيانة'
        verbose_name_plural = 'تشخيصات الصيانة'

    def __str__(self):
        return f"تشخيص {self.maintenance.vehicle.plate_number}"


class MaintenanceLabor(models.Model):
    """عمالة الصيانة المسندة إلى فني أو ورشة."""
    maintenance = models.ForeignKey(Maintenance, on_delete=models.CASCADE, related_name='labor_entries', verbose_name='الصيانة')
    technician = models.ForeignKey(MaintenanceTechnician, on_delete=models.SET_NULL, null=True, blank=True, related_name='labor_entries', verbose_name='الفني')
    description = models.CharField(max_length=255, verbose_name='وصف العمل')
    hours = models.DecimalField(max_digits=6, decimal_places=2, default=0, verbose_name='عدد الساعات')
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='سعر الساعة')
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='التكلفة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'عمالة صيانة'
        verbose_name_plural = 'عمالة الصيانة'

    def save(self, *args, **kwargs):
        if not self.cost and self.hours and self.hourly_rate:
            self.cost = self.hours * self.hourly_rate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.maintenance.vehicle.plate_number} - {self.description}"


class MaintenanceExpense(models.Model):
    """تكلفة إضافية مرتبطة بالصيانة مثل قطع غيار أو خدمات خارجية."""
    EXPENSE_TYPE_CHOICES = [
        ('parts', 'قطع غيار'),
        ('labor', 'عمالة'),
        ('service', 'خدمة خارجية'),
        ('other', 'أخرى'),
    ]

    maintenance = models.ForeignKey(Maintenance, on_delete=models.CASCADE, related_name='expenses', verbose_name='الصيانة')
    expense_type = models.CharField(max_length=20, choices=EXPENSE_TYPE_CHOICES, default='parts', verbose_name='نوع التكلفة')
    description = models.CharField(max_length=255, verbose_name='الوصف')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='المبلغ')
    vendor = models.CharField(max_length=150, blank=True, verbose_name='المورد/الجهة')
    invoice_reference = models.CharField(max_length=100, blank=True, verbose_name='مرجع الفاتورة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تكلفة صيانة'
        verbose_name_plural = 'تكاليف الصيانة'

    def __str__(self):
        return f"{self.maintenance.vehicle.plate_number} - {self.description} - {self.amount}"
