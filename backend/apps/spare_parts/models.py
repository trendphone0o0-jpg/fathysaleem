from django.db import models
from django.db.models import Case, DecimalField, F, Sum, Value, When
from django.core.validators import MinValueValidator
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone
import uuid
import re
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch


class SparePartCategory(models.Model):
    """تصنيف قطع الغيار"""
    code = models.CharField(max_length=20, unique=True, blank=True, null=True, help_text="كود التصنيف الداخلي")
    name = models.CharField(max_length=100, unique=True)
    parent = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True, related_name='children',
        verbose_name='التصنيف الأعلى',
    )
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True, related_name='spare_part_categories')
    warehouse = models.ForeignKey('Warehouse', on_delete=models.SET_NULL, null=True, blank=True, related_name='spare_part_categories')
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "تصنيفات قطع الغيار"
        ordering = ['name']

    def generate_code(self):
        branch = self.branch if isinstance(self.branch, Branch) else (
            Branch.objects.filter(pk=self.branch).select_related().first() if self.branch else None
        )
        branch_prefix = (branch.code if branch else 'GEN').upper()
        slug = ''.join(ch for ch in self.name if ch.isalnum()).upper()[:5] or 'CAT'
        prefix = f"{branch_prefix}-{slug}"
        candidate = prefix
        index = 1
        while SparePartCategory.objects.filter(code=candidate).exclude(pk=self.pk).exists():
            candidate = f"{prefix}-{index:02d}"
            index += 1
        return candidate

    def save(self, *args, **kwargs):
        if not self.code or not self.code.strip():
            self.code = self.generate_code()
        super().save(*args, **kwargs)

    def get_full_name(self):
        names = []
        category = self
        seen_ids = set()
        while category and category.pk not in seen_ids:
            seen_ids.add(category.pk)
            names.append(category.name)
            category = category.parent
        return ' / '.join(reversed(names))

    def __str__(self):
        return f"{self.code or self.name} - {self.name}"


class Warehouse(models.Model):
    """المخازن"""
    TYPE_CHOICES = [
        ('new_parts', 'قطع جديدة'),
        ('maintenance', 'قطع تحتاج صيانة'),
        ('refurbished', 'قطع مجددة صالحة للصرف'),
        ('scrap', 'قطع هالك'),
    ]

    name = models.CharField(max_length=100, blank=True)
    code = models.CharField(max_length=40, unique=True, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='warehouses')
    warehouse_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='new_parts')
    location = models.TextField(blank=True, null=True)
    responsible_person = models.ForeignKey(
        'authentication.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_warehouses',
    )
    categories = models.ManyToManyField(
        'SparePartCategory', blank=True, related_name='warehouses',
    )
    capacity = models.IntegerField(null=True, blank=True, help_text="السعة بالوحدات")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "المخازن"
        ordering = ['branch', 'name']

    def generate_code(self):
        branch_prefix = ''.join(char for char in (self.branch.code or 'BR') if char.isalnum()).upper()[:12] or 'BR'
        type_code = {
            'new_parts': 'NEW',
            'maintenance': 'MNT',
            'refurbished': 'REF',
            'scrap': 'SCR',
        }.get(self.warehouse_type, 'WH')
        prefix = f'{branch_prefix}-{type_code}'
        index = 1
        candidate = f'{prefix}-{index:03d}'
        while Warehouse.objects.filter(code=candidate).exclude(pk=self.pk).exists():
            index += 1
            candidate = f'{prefix}-{index:03d}'
        return candidate

    def save(self, *args, **kwargs):
        if not self.code:
            if not self.branch_id:
                raise ValueError('يجب تحديد الفرع قبل إنشاء كود المخزن')
            self.code = self.generate_code()
        else:
            self.code = self.code.strip().upper()
        if not self.name or not self.name.strip():
            self.name = f'{self.get_warehouse_type_display()} {self.code}'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} - {self.branch.name}"


class Supplier(models.Model):
    """الموردين المعتمدين"""
    name = models.CharField(max_length=100)
    contact_person = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField()
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "الموردين"
        ordering = ['name']

    def __str__(self):
        return self.name


class SupplierContact(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='contacts')
    name = models.CharField(max_length=100)
    job_title = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.name} - {self.supplier.name}'


class SupplierPhone(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='phones')
    phone_number = models.CharField(max_length=20)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.phone_number


class SupplierBankAccount(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='bank_accounts')
    bank_name = models.CharField(max_length=100, blank=True)
    account_number = models.CharField(max_length=100)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.account_number


class SparePart(models.Model):
    """قطع الغيار"""
    TRACKING_CHOICES = [
        ('quantity', 'بالكمية'),
        ('serialized', 'بالكمية والرقم المسلسل'),
    ]

    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    category = models.ForeignKey(SparePartCategory, on_delete=models.SET_NULL, null=True, related_name='spare_parts')
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name='spare_parts')
    tracking_mode = models.CharField(max_length=20, choices=TRACKING_CHOICES, default='quantity')
    manufacturer = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True)
    min_stock_level = models.IntegerField(default=5, validators=[MinValueValidator(0)])
    image = models.ImageField(upload_to='spare_parts/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "قطع الغيار"
        ordering = ['code']

    def generate_code(self):
        if not self.category:
            raise ValueError('لا يمكن إنشاء كود قطعة غيار بدون تصنيف')

        category = self.category if hasattr(self.category, 'code') else SparePartCategory.objects.filter(pk=self.category).first()
        if not category:
            raise ValueError('التصنيف المحدد غير موجود')

        category_code = (category.code or category.generate_code()).strip().upper()
        next_number = SparePart.objects.filter(category=self.category).exclude(pk=self.pk).count() + 1
        return f"{category_code}-{next_number:03d}"

    def save(self, *args, **kwargs):
        if not self.code or not self.code.strip():
            self.code = self.generate_code()
        else:
            normalized = self.code.strip().upper()
            if normalized != self.code:
                self.code = normalized

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} - {self.name}"


class WarehouseStock(models.Model):
    """جرد المخزن"""
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name='stocks')
    spare_part = models.ForeignKey(SparePart, on_delete=models.CASCADE, related_name='warehouse_stocks')
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    opening_balance = models.PositiveIntegerField(null=True, blank=True)
    min_stock_level = models.PositiveIntegerField(null=True, blank=True, default=None)
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "جرد المخازن"
        unique_together = ('warehouse', 'spare_part')

    def save(self, *args, **kwargs):
        if self.min_stock_level is None and self.spare_part_id:
            self.min_stock_level = self.spare_part.min_stock_level
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.spare_part.code} - {self.warehouse.name}: {self.quantity}"


class PurchaseOrder(models.Model):
    STATUS_CHOICES = [('draft', 'مسودة'), ('submitted', 'مقدمة'), ('approved', 'معتمدة'), ('cancelled', 'ملغاة'), ('converted', 'تحولت لفاتورة')]

    order_number = models.CharField(max_length=50, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='purchase_orders')
    order_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    expected_date = models.DateField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='purchase_orders_created')
    approved_by = models.ForeignKey('authentication.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='purchase_orders_approved')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-order_date']

    def __str__(self):
        return f"{self.order_number} - {self.supplier.name}"


class PurchaseOrderItem(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name='items')
    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='purchase_order_items')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def save(self, *args, **kwargs):
        self.total = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class PurchaseInvoice(models.Model):
    """فواتير الشراء"""
    PAYMENT_TYPE_CHOICES = [
        ('cash', 'كاش'),
        ('on_account', 'أجل'),
        ('installment', 'أقساط'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'معلقة'),
        ('received', 'مستلمة'),
        ('partial', 'استقبال جزئي'),
        ('cancelled', 'ملغاة'),
    ]

    invoice_number = models.CharField(max_length=50, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='purchase_invoices')
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, null=True, blank=True, related_name='invoices')
    invoice_date = models.DateField()
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True, null=True)
    created_by = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "فواتير الشراء"
        ordering = ['-invoice_date']

    def __str__(self):
        return f"فاتورة {self.invoice_number} من {self.supplier.name}"


class PurchaseInvoiceItem(models.Model):
    """أصناف فاتورة الشراء"""
    invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.CASCADE, related_name='items')
    spare_part = models.ForeignKey(SparePart, on_delete=models.CASCADE)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.TextField(blank=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.SET_NULL, null=True, related_name='purchase_items')
    quantity_received = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    procurement_source = models.CharField(
        max_length=24,
        choices=[
            ('free_purchase', 'شراء حر'),
            ('approved_supplier', 'مورد معتمد'),
            ('import', 'استيراد'),
        ],
        default='approved_supplier',
    )

    class Meta:
        verbose_name_plural = "أصناف فواتير الشراء"

    def __str__(self):
        return f"{self.spare_part.code} - {self.quantity} وحدة"


class PurchaseBackorder(models.Model):
    STATUS_CHOICES = [
        ('pending', 'بانتظار التوريد'),
        ('fulfilled', 'تم استلام الكمية'),
    ]

    invoice_item = models.OneToOneField(
        PurchaseInvoiceItem,
        on_delete=models.PROTECT,
        related_name='backorder',
    )
    quantity_pending = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.invoice_item.invoice.invoice_number} - {self.quantity_pending} متبقي'


class GoodsReceipt(models.Model):
    STATUS_CHOICES = [('draft', 'مسودة'), ('received', 'مستلم'), ('cancelled', 'ملغى')]

    receipt_number = models.CharField(max_length=60, unique=True)
    invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.PROTECT, related_name='goods_receipts')
    received_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='received')
    received_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='goods_receipts_received')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-received_date']


class GoodsReceiptItem(models.Model):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.PROTECT, related_name='items')
    invoice_item = models.ForeignKey(PurchaseInvoiceItem, on_delete=models.PROTECT, related_name='goods_receipt_items')
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name='goods_receipt_items')
    quantity_received = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['receipt', 'invoice_item'], name='unique_receipt_invoice_item')]


class SupplierInstallment(models.Model):
    STATUS_CHOICES = [('pending', 'مستحق'), ('paid', 'مدفوع'), ('overdue', 'متأخر'), ('cancelled', 'ملغى')]

    invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.PROTECT, related_name='installments')
    installment_number = models.PositiveIntegerField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['due_date', 'installment_number']
        constraints = [models.UniqueConstraint(fields=['invoice', 'installment_number'], name='unique_invoice_installment')]


class SupplierPayment(models.Model):
    PAYMENT_METHODS = [('cash', 'كاش'), ('bank_transfer', 'تحويل بنكي'), ('cheque', 'شيك'), ('other', 'أخرى')]

    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='payments')
    invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.PROTECT, null=True, blank=True, related_name='payments')
    installment = models.ForeignKey(SupplierInstallment, on_delete=models.PROTECT, null=True, blank=True, related_name='payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_date = models.DateField()
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHODS, default='cash')
    reference_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='supplier_payments_created')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-created_at']


class MaintenanceSparePartUsage(models.Model):
    """استخدام قطع الغيار في الصيانة"""
    maintenance = models.ForeignKey('maintenance.Maintenance', on_delete=models.CASCADE, null=True, blank=True, related_name='spare_parts_used')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.PROTECT, null=True, blank=True, related_name='spare_parts_used')
    spare_part = models.ForeignKey(SparePart, on_delete=models.CASCADE)
    quantity_used = models.IntegerField(validators=[MinValueValidator(1)])
    warehouse = models.ForeignKey(Warehouse, on_delete=models.SET_NULL, null=True, related_name='maintenance_usage')
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    total_cost = models.DecimalField(max_digits=12, decimal_places=2)
    usage_date = models.DateTimeField(auto_now_add=True)
    source_type = models.CharField(
        max_length=20,
        default='new',
        choices=[('new', 'قطعة جديدة من المخزن'), ('refurbished', 'قطعة معاد تأهيلها')],
    )
    movement_type = models.CharField(max_length=30, default='used', choices=[('used', 'استخدام'), ('returned_to_stock', 'إرجاع للمخزن'), ('installed', 'تركيب مباشر')], blank=True)
    destination_location = models.CharField(max_length=30, default='warehouse', choices=[('warehouse', 'مخزن'), ('vehicle', 'سيارة'), ('trailer', 'مقطورة')], blank=True)
    notes = models.TextField(blank=True, null=True)
    invoice_number = models.CharField(max_length=100, blank=True, null=True)
    external_party = models.CharField(max_length=100, blank=True, null=True)
    is_replacement = models.BooleanField(default=False)
    part_units = models.ManyToManyField('SparePartUnit', blank=True, related_name='maintenance_usages')
    replaced_unit = models.ForeignKey(
        'SparePartUnit', on_delete=models.PROTECT, null=True, blank=True,
        related_name='replacement_usages',
    )

    class Meta:
        verbose_name_plural = "استخدام قطع الغيار في الصيانة"
        ordering = ['-usage_date']
        constraints = [
            models.UniqueConstraint(
                fields=['replaced_unit'],
                condition=models.Q(replaced_unit__isnull=False),
                name='unique_replaced_unit_per_usage',
            ),
        ]

    def __str__(self):
        return f"{self.spare_part.code} - {self.quantity_used} وحدة"


class StockAlert(models.Model):
    """تنبيهات الجرد المنخفض"""
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name='stock_alerts')
    spare_part = models.ForeignKey(SparePart, on_delete=models.CASCADE, related_name='stock_alerts')
    current_quantity = models.IntegerField()
    min_stock_level = models.IntegerField()
    alert_type = models.CharField(
        max_length=20,
        choices=[
            ('low', 'جرد منخفض'),
            ('critical', 'جرد حرج'),
            ('out_of_stock', 'انقطاع تام'),
        ],
        default='low'
    )
    is_acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.CharField(max_length=100, blank=True, null=True)
    acknowledged_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "تنبيهات الجرد"
        ordering = ['-created_at']

    def __str__(self):
        return f"تنبيه {self.get_alert_type_display()} - {self.spare_part.code}"


class StockMovement(models.Model):
    """سجل تحركات المخزون (سجل تاريخي للتدقيق)"""
    SOURCE_CHOICES = [
        ('opening_balance', 'Opening Balance'),
        ('purchase', 'Purchase'),
        ('goods_receipt', 'Goods Receipt'),
        ('usage', 'Usage'),
        ('material_issue', 'Material Issue'),
        ('removed_return', 'Removed Part Return'),
        ('transfer', 'Warehouse Transfer'),
        ('stocktake', 'Inventory Stocktake'),
        ('manual', 'Manual'),
    ]

    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name='movements')
    spare_part = models.ForeignKey(SparePart, on_delete=models.CASCADE, related_name='movements')
    quantity_delta = models.IntegerField()  # positive for additions, negative for consumption
    balance_after = models.IntegerField()
    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    source_id = models.IntegerField(null=True, blank=True, help_text='ID of source record (invoice item, usage id, etc)')
    created_by = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "حركات الجرد"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_source_type_display()} {self.spare_part.code} {self.quantity_delta} -> {self.balance_after}"


def generate_stock_transfer_number():
    return f"TR-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"


class StockTransfer(models.Model):
    STATUS_CHOICES = [
        ('submitted', 'طلب تحويل'),
        ('approved', 'معتمد'),
        ('dispatched', 'تم الصرف - بالطريق'),
        ('received', 'تم الاستلام'),
        ('cancelled', 'ملغي'),
    ]

    transfer_number = models.CharField(max_length=40, unique=True, default=generate_stock_transfer_number)
    source_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='outgoing_transfers',
    )
    destination_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='incoming_transfers',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='submitted')
    requested_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, related_name='stock_transfers_requested',
    )
    approved_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='stock_transfers_approved',
    )
    dispatched_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='stock_transfers_dispatched',
    )
    received_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='stock_transfers_received',
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return self.transfer_number


class StockTransferItem(models.Model):
    transfer = models.ForeignKey(StockTransfer, on_delete=models.PROTECT, related_name='items')
    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='stock_transfer_items')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    units = models.ManyToManyField('SparePartUnit', blank=True, related_name='stock_transfer_items')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['transfer', 'spare_part'], name='unique_stock_transfer_part'),
        ]

    def __str__(self):
        return f'{self.spare_part.code} - {self.quantity}'


def generate_stocktake_number():
    return f"ST-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"


class Stocktake(models.Model):
    STATUS_CHOICES = [
        ('submitted', 'بانتظار الاعتماد'),
        ('approved', 'تم اعتماد الجرد'),
        ('cancelled', 'ملغي'),
    ]

    stocktake_number = models.CharField(max_length=40, unique=True, default=generate_stocktake_number)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name='stocktakes')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='submitted')
    counted_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, related_name='stocktakes_counted',
    )
    approved_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='stocktakes_approved',
    )
    counted_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-counted_at']

    def __str__(self):
        return self.stocktake_number


class StocktakeItem(models.Model):
    stocktake = models.ForeignKey(Stocktake, on_delete=models.PROTECT, related_name='items')
    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='stocktake_items')
    expected_quantity = models.PositiveIntegerField()
    counted_quantity = models.PositiveIntegerField()
    counted_units = models.ManyToManyField('SparePartUnit', blank=True, related_name='stocktake_items')
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['stocktake', 'spare_part'], name='unique_stocktake_part'),
        ]

    @property
    def quantity_delta(self):
        return self.counted_quantity - self.expected_quantity

    def __str__(self):
        return f'{self.spare_part.code}: {self.expected_quantity} -> {self.counted_quantity}'


def generate_material_request_number():
    return f"MR-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"


class MaterialRequest(models.Model):
    """طلب صرف مواد مرتبط بأمر صيانة قبل التأثير على رصيد المخزن."""
    STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('submitted', 'مقدم'),
        ('approved', 'معتمد'),
        ('issued', 'مصروف'),
        ('cancelled', 'ملغي'),
    ]

    request_number = models.CharField(max_length=40, unique=True, default=generate_material_request_number)
    maintenance_order = models.ForeignKey(
        'maintenance.MaintenanceOrder',
        on_delete=models.PROTECT,
        related_name='material_requests',
    )
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name='material_requests')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    requested_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, related_name='material_requests'
    )
    approved_by = models.ForeignKey(
        'authentication.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_material_requests'
    )
    issued_by = models.ForeignKey(
        'authentication.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='issued_material_requests'
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.request_number} - {self.maintenance_order.order_number}"


class MaterialRequestItem(models.Model):
    """صنف مطلوب للصرف، يحتفظ بسعر التكلفة وقت الطلب."""
    material_request = models.ForeignKey(MaterialRequest, on_delete=models.CASCADE, related_name='items')
    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='material_request_items')
    quantity_requested = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    issued_quantity = models.PositiveIntegerField(default=0)
    part_units = models.ManyToManyField(
        'SparePartUnit', blank=True, related_name='material_request_items',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['material_request', 'spare_part'],
                name='unique_material_request_part',
            )
        ]

    @property
    def total_cost(self):
        return self.quantity_requested * self.unit_cost

    def __str__(self):
        return f"{self.spare_part.code} - {self.quantity_requested}"


class RemovedPart(models.Model):
    """قطعة خرجت من السيارة وتحتفظ بدورة حياتها بعد الاستبدال."""
    STATUS_CHOICES = [
        ('awaiting_inspection', 'بانتظار الفحص'),
        ('reconditioning', 'قيد الإصلاح'),
        ('reconditioned', 'مجددة'),
        ('scrapped', 'هالك'),
        ('returned_to_stock', 'عادت للمخزون'),
        ('installed_after_repair', 'أعيد تركيبها بعد الإصلاح'),
    ]

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name='removed_parts')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.PROTECT, null=True, blank=True, related_name='removed_parts')
    maintenance = models.ForeignKey(
        'maintenance.Maintenance', on_delete=models.PROTECT, null=True, blank=True, related_name='removed_parts'
    )
    source_usage = models.OneToOneField(
        MaintenanceSparePartUsage, on_delete=models.PROTECT, null=True, blank=True,
        related_name='removed_part'
    )
    part_units = models.ManyToManyField('SparePartUnit', blank=True, related_name='removal_records')
    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='removed_parts')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    original_unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='awaiting_inspection')
    removal_reason = models.TextField()
    inspection_notes = models.TextField(blank=True)
    repair_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    scrap_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    return_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, null=True, blank=True, related_name='returned_removed_parts'
    )
    service_center = models.ForeignKey(
        'maintenance.ServiceCenter', on_delete=models.PROTECT, null=True, blank=True,
        related_name='removed_parts'
    )
    removed_at = models.DateTimeField(default=timezone.now)
    inspected_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        'authentication.User', on_delete=models.PROTECT, related_name='removed_parts_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-removed_at']

    def __str__(self):
        target = self.vehicle or self.trailer
        return f"{self.spare_part.code} - {target.plate_number if target else 'غير محدد'} ({self.get_status_display()})"


@receiver(post_save, sender=RemovedPart)
def clear_replaced_unit_assignment(sender, instance, **kwargs):
    if instance.status not in {'awaiting_inspection', 'reconditioning', 'scrapped', 'reconditioned', 'returned_to_stock'}:
        return
    for unit in instance.part_units.select_related('warehouse'):
        if unit.status not in {'installed', 'maintenance', 'scrap'}:
            continue
        if instance.status == 'awaiting_inspection':
            continue
        unit.status = 'maintenance' if instance.status in {'reconditioning', 'reconditioned'} else 'scrap'
        unit.vehicle = None
        unit.trailer = None
        unit.save(update_fields=['status', 'vehicle', 'trailer', 'updated_at'])


class SparePartSerialSequence(models.Model):
    category = models.OneToOneField(SparePartCategory, on_delete=models.CASCADE, related_name='serial_sequence')
    last_value = models.PositiveIntegerField(default=0)


class SparePartUnit(models.Model):
    """Physical spare part unit with its own category-scoped serial/barcode."""
    STATUS_CHOICES = [
        ('available', 'متاحة'),
        ('in_transit', 'بالطريق بين الفروع'),
        ('missing', 'مفقودة بالجرد'),
        ('maintenance', 'تحتاج صيانة'),
        ('scrap', 'هالك'),
        ('installed', 'مركبة'),
    ]
    CONDITION_CHOICES = [
        ('new', 'جديدة'),
        ('recycled', 'مجددة'),
    ]
    PROCUREMENT_SOURCE_CHOICES = [
        ('free_purchase', 'شراء حر'),
        ('approved_supplier', 'مورد معتمد'),
        ('import', 'استيراد'),
    ]

    spare_part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='units')
    category = models.ForeignKey(SparePartCategory, on_delete=models.PROTECT, related_name='part_units')
    serial_number = models.CharField(max_length=100)
    barcode = models.CharField(max_length=100, unique=True)
    procurement_source = models.CharField(max_length=24, choices=PROCUREMENT_SOURCE_CHOICES, default='approved_supplier')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='new')
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, null=True, blank=True, related_name='part_units')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name='spare_part_units')
    trailer = models.ForeignKey('vehicles.Trailer', on_delete=models.PROTECT, null=True, blank=True, related_name='spare_part_units')
    installed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category_id', 'serial_number']
        constraints = [
            models.UniqueConstraint(fields=['category', 'serial_number'], name='unique_part_serial_per_category'),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and not self.serial_number:
            from django.db import transaction

            with transaction.atomic():
                category = SparePartCategory.objects.select_for_update().get(pk=self.category_id)
                sequence, _ = SparePartSerialSequence.objects.get_or_create(category=category)
                sequence = SparePartSerialSequence.objects.select_for_update().get(pk=sequence.pk)
                sequence.last_value += 1
                sequence.save(update_fields=['last_value'])
                serial = f"{category.code or category.generate_code()}-{sequence.last_value:06d}"
                self.serial_number = serial
                self.barcode = serial
                super().save(*args, **kwargs)
            return
        if self.serial_number and not self.barcode:
            self.barcode = self.serial_number
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.serial_number} - {self.spare_part.name}"


class SparePartRepairOrder(models.Model):
    LOCATION_CHOICES = [
        ('garage', 'جراج الشركة'),
        ('service_center', 'مركز خدمة'),
        ('external_workshop', 'ورشة خارجية'),
    ]
    STATUS_CHOICES = [
        ('in_progress', 'قيد الصيانة'),
        ('repaired', 'تم الإصلاح'),
        ('not_repairable', 'تعذر الإصلاح'),
    ]
    DESTINATION_CHOICES = [
        ('recycled_stock', 'مخزن القطع المجددة الصالحة للصرف'),
        ('install', 'تركيب مباشر على سيارة'),
        ('scrap', 'مخزن القطع الهالكة'),
    ]

    units = models.ManyToManyField(SparePartUnit, related_name='repair_orders')
    parent_maintenance_order = models.ForeignKey(
        'maintenance.MaintenanceOrder', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='part_repair_orders',
    )
    maintenance = models.ForeignKey(
        'maintenance.Maintenance', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='part_repair_orders',
    )
    location = models.CharField(max_length=24, choices=LOCATION_CHOICES)
    service_center = models.ForeignKey(
        'maintenance.ServiceCenter', on_delete=models.PROTECT, null=True, blank=True,
        related_name='spare_part_repair_orders',
    )
    external_workshop = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    repair_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    destination = models.CharField(max_length=20, choices=DESTINATION_CHOICES, blank=True)
    install_vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name='part_repair_orders',
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('authentication.User', on_delete=models.PROTECT, related_name='part_repair_orders_created')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"أمر صيانة قطعة #{self.pk}"


@receiver([post_save, post_delete], sender=MaintenanceSparePartUsage)
def update_maintenance_costs(sender, instance, **kwargs):
    maintenance = instance.maintenance
    if not maintenance:
        return
    total_parts_cost = maintenance.spare_parts_used.aggregate(
        total=Sum(
            Case(
                When(movement_type='returned_to_stock', then=Value(0)),
                default=F('total_cost'),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        )
    )['total'] or 0
    maintenance.parts_cost = total_parts_cost
    maintenance.calculate_total_cost()
    maintenance.save(update_fields=['parts_cost', 'labor_cost', 'total_cost'])
