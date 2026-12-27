from django.contrib import admin
from .models import RentalShop, RentalContract, RentalPayment, RentalAlert

@admin.register(RentalShop)
class RentalShopAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'shop_number', 'area_sqm', 'status']
    list_filter = ['status', 'location']
    search_fields = ['name', 'location', 'shop_number', 'description']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(RentalContract)
class RentalContractAdmin(admin.ModelAdmin):
    list_display = ['rental_shop', 'tenant_name', 'start_date', 'end_date', 'rent_amount', 'status', 'is_active']
    list_filter = ['status', 'is_active', 'rent_type', 'start_date', 'end_date']
    search_fields = ['tenant_name', 'tenant_phone', 'rental_shop__name', 'tenant_id_number']
    raw_id_fields = ['rental_shop']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('المحل', {
            'fields': ('rental_shop',)
        }),
        ('بيانات المستأجر', {
            'fields': ('tenant_name', 'tenant_phone', 'tenant_id_number', 'tenant_address')
        }),
        ('العقد', {
            'fields': ('start_date', 'end_date', 'rent_type', 'rent_amount')
        }),
        ('الضمان', {
            'fields': ('deposit_amount', 'deposit_paid')
        }),
        ('الحالة', {
            'fields': ('status', 'is_active', 'contract_notes')
        }),
        ('المرفقات', {
            'fields': ('attachment',)
        }),
        ('المسئول', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(RentalPayment)
class RentalPaymentAdmin(admin.ModelAdmin):
    list_display = ['rental_contract', 'payment_date', 'amount', 'payment_method', 'status', 'reference_number']
    list_filter = ['status', 'payment_method', 'payment_date']
    search_fields = ['rental_contract__rental_shop__name', 'rental_contract__tenant_name', 'reference_number']
    raw_id_fields = ['rental_contract', 'created_by']
    readonly_fields = ['created_at']
    fieldsets = (
        ('العقد', {
            'fields': ('rental_contract',)
        }),
        ('الدفعة', {
            'fields': ('payment_date', 'amount', 'payment_method', 'status')
        }),
        ('الفترة', {
            'fields': ('period_start', 'period_end')
        }),
        ('التفاصيل', {
            'fields': ('reference_number', 'notes')
        }),
        ('المسئول', {
            'fields': ('created_by', 'created_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(RentalAlert)
class RentalAlertAdmin(admin.ModelAdmin):
    list_display = ['rental_contract', 'alert_type', 'alert_date', 'is_read']
    list_filter = ['alert_type', 'is_read', 'alert_date']
    search_fields = ['rental_contract__rental_shop__name', 'rental_contract__tenant_name', 'message']
    raw_id_fields = ['rental_contract']
    readonly_fields = ['created_at']
