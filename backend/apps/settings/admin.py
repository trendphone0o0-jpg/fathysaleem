from django.contrib import admin
from .models import SystemSettings, OilType, VehicleOilLevel


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ['night_allowance_rate', 'max_advance', 'updated_at', 'updated_by']
    readonly_fields = ['updated_at', 'updated_by']
    fieldsets = (
        ('إعدادات الراتب', {
            'fields': ('night_allowance_rate', 'max_advance')
        }),
        ('معلومات التتبع', {
            'fields': ('updated_at', 'updated_by')
        }),
    )


@admin.register(OilType)
class OilTypeAdmin(admin.ModelAdmin):
    list_display = ['emoji', 'name', 'min_required_liters', 'warning_threshold_liters', 'is_active']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name']
    fieldsets = (
        ('معلومات الزيت', {
            'fields': ('name', 'emoji')
        }),
        ('المتطلبات', {
            'fields': ('min_required_liters', 'warning_threshold_liters')
        }),
        ('الحالة', {
            'fields': ('is_active',)
        }),
    )


@admin.register(VehicleOilLevel)
class VehicleOilLevelAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'oil_type', 'current_liters', 'updated_at']
    list_filter = ['oil_type', 'updated_at']
    search_fields = ['vehicle__plate_number', 'oil_type__name']
    readonly_fields = ['updated_at']
    fieldsets = (
        ('معلومات الربط', {
            'fields': ('vehicle', 'oil_type')
        }),
        ('مستويات الزيت', {
            'fields': ('current_liters',)
        }),
        ('آخر تعبئة', {
            'fields': ('last_refill_date', 'last_refill_amount')
        }),
        ('التتبع', {
            'fields': ('updated_at',)
        }),
    )
