from django.contrib import admin
from .models import (
    SparePartCategory, Warehouse, Supplier, SupplierContact, SupplierPhone,
    SupplierBankAccount, SparePart,
    WarehouseStock, PurchaseInvoice, PurchaseInvoiceItem,
    MaintenanceSparePartUsage, StockAlert, StockMovement
    , MaterialRequest, MaterialRequestItem
    , RemovedPart
)


@admin.register(SparePartCategory)
class SparePartCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    search_fields = ['name']
    list_filter = ['is_active', 'created_at']


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ['name', 'branch', 'location', 'capacity', 'is_active']
    search_fields = ['name', 'location']
    list_filter = ['branch', 'is_active']


class SupplierContactInline(admin.TabularInline):
    model = SupplierContact
    extra = 0


class SupplierPhoneInline(admin.TabularInline):
    model = SupplierPhone
    extra = 0


class SupplierBankAccountInline(admin.TabularInline):
    model = SupplierBankAccount
    extra = 0


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email', 'is_approved']
    search_fields = ['name', 'contact_person', 'phone']
    list_filter = ['is_approved', 'created_at']
    inlines = [SupplierContactInline, SupplierPhoneInline, SupplierBankAccountInline]


@admin.register(SparePart)
class SparePartAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'category', 'supplier', 'unit_price', 'min_stock_level', 'is_active']
    search_fields = ['code', 'name']
    list_filter = ['category', 'supplier', 'is_active']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(WarehouseStock)
class WarehouseStockAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'spare_part', 'quantity', 'last_updated']
    search_fields = ['warehouse__name', 'spare_part__code']
    list_filter = ['warehouse', 'last_updated']


class PurchaseInvoiceItemInline(admin.TabularInline):
    model = PurchaseInvoiceItem
    extra = 1
    fields = ['spare_part', 'quantity', 'unit_price', 'total', 'warehouse', 'quantity_received']


@admin.register(PurchaseInvoice)
class PurchaseInvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'supplier', 'invoice_date', 'total_amount', 'payment_type', 'status']
    search_fields = ['invoice_number', 'supplier__name']
    list_filter = ['status', 'payment_type', 'invoice_date']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [PurchaseInvoiceItemInline]


@admin.register(MaintenanceSparePartUsage)
class MaintenanceSparePartUsageAdmin(admin.ModelAdmin):
    list_display = ['maintenance', 'spare_part', 'quantity_used', 'total_cost', 'usage_date']
    search_fields = ['spare_part__code', 'maintenance__id']
    list_filter = ['usage_date']


@admin.register(StockAlert)
class StockAlertAdmin(admin.ModelAdmin):
    list_display = ['spare_part', 'warehouse', 'current_quantity', 'min_stock_level', 'alert_type', 'is_acknowledged', 'created_at']
    search_fields = ['spare_part__code', 'warehouse__name']
    list_filter = ['alert_type', 'is_acknowledged', 'created_at']
    readonly_fields = ['created_at', 'acknowledged_at']
    actions = ['acknowledge_alerts']

    def acknowledge_alerts(self, request, queryset):
        updated = queryset.update(is_acknowledged=True, acknowledged_by=request.user.username)
        self.message_user(request, f'{updated} تنبيهات تم تأكيدها')
    acknowledge_alerts.short_description = 'تأكيد التنبيهات المحددة'


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'spare_part', 'warehouse', 'quantity_delta', 'balance_after', 'source_type', 'created_by']
    search_fields = ['spare_part__code', 'warehouse__name', 'created_by']
    list_filter = ['source_type', 'created_at']
    readonly_fields = ['created_at']


class MaterialRequestItemInline(admin.TabularInline):
    model = MaterialRequestItem
    extra = 0
    fields = ['spare_part', 'quantity_requested', 'unit_cost', 'issued_quantity']
    readonly_fields = ['issued_quantity']


@admin.register(MaterialRequest)
class MaterialRequestAdmin(admin.ModelAdmin):
    list_display = [
        'request_number', 'maintenance_order', 'warehouse', 'status',
        'requested_by', 'approved_by', 'issued_at',
    ]
    search_fields = ['request_number', 'maintenance_order__order_number', 'warehouse__name']
    list_filter = ['status', 'warehouse', 'created_at']
    readonly_fields = [
        'request_number', 'requested_by', 'approved_by', 'issued_by',
        'submitted_at', 'approved_at', 'issued_at', 'created_at', 'updated_at',
    ]
    inlines = [MaterialRequestItemInline]


@admin.register(RemovedPart)
class RemovedPartAdmin(admin.ModelAdmin):
    list_display = [
        'spare_part', 'vehicle', 'maintenance', 'quantity', 'status',
        'original_unit_cost', 'repair_cost', 'scrap_value', 'return_warehouse',
    ]
    search_fields = ['spare_part__code', 'vehicle__plate_number', 'maintenance__id']
    list_filter = ['status', 'return_warehouse', 'removed_at']
    readonly_fields = [
        'status', 'inspected_at', 'processed_at', 'created_by',
        'created_at', 'updated_at',
    ]
