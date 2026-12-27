from django.contrib import admin
from .models import (
    ServiceCenter, MaintenanceTechnician, OilChange, 
    Maintenance, MaintenanceCard, MaintenanceReport
    , AnnualInspection, MaintenanceTask, MaintenanceExecution
)

@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    list_display = ['name', 'specialization', 'phone', 'hourly_rate', 'is_approved']
    list_filter = ['specialization', 'is_approved']
    search_fields = ['name', 'contact_person', 'phone']

@admin.register(MaintenanceTechnician)
class MaintenanceTechnicianAdmin(admin.ModelAdmin):
    list_display = ['user', 'specialization', 'daily_wage', 'hourly_rate', 'is_available']
    list_filter = ['specialization', 'is_available']
    search_fields = ['user__first_name', 'user__last_name', 'specialization']
    raw_id_fields = ['user']

@admin.register(OilChange)
class OilChangeAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'oil_type', 'change_date', 'odometer_at_change', 'liters', 'next_change_at_km', 'cost']
    list_filter = ['oil_type', 'change_date']
    search_fields = ['vehicle__plate_number', 'performed_by']
    raw_id_fields = ['vehicle', 'oil_type']

@admin.register(Maintenance)
class MaintenanceAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'maintenance_location', 'type', 'status', 'total_cost', 'cost_responsibility']
    list_filter = ['maintenance_location', 'type', 'status', 'start_date']
    search_fields = ['vehicle__plate_number', 'description']
    raw_id_fields = ['vehicle', 'assigned_technician', 'service_center', 'created_by']
    fieldsets = (
        ('معلومات المركبة', {
            'fields': ('vehicle', 'maintenance_location')
        }),
        ('تفاصيل الصيانة', {
            'fields': ('type', 'description', 'assigned_technician', 'service_center')
        }),
        ('التواريخ', {
            'fields': ('start_date', 'expected_end_date', 'actual_end_date')
        }),
        ('التكاليف', {
            'fields': ('parts_cost', 'labor_cost', 'other_cost', 'total_cost')
        }),
        ('الحالة', {
            'fields': ('status', 'cost_responsibility', 'notes')
        }),
        ('المسئول', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ['total_cost', 'created_at', 'updated_at']


@admin.register(MaintenanceCard)
class MaintenanceCardAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'defect_type', 'is_printed', 'printed_at', 'created_at']
    list_filter = ['is_printed', 'created_at', 'printed_at']
    search_fields = ['vehicle__plate_number', 'defect_type', 'defect_description']
    raw_id_fields = ['vehicle', 'maintenance', 'created_by', 'printed_by']
    readonly_fields = ['created_at', 'printed_at']


@admin.register(MaintenanceReport)
class MaintenanceReportAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'maintenance_type', 'total_cost', 'service_location', 'cost_responsibility', 'is_completed']
    list_filter = ['service_location', 'cost_responsibility', 'is_completed', 'created_at']
    search_fields = ['vehicle__plate_number', 'maintenance_type', 'results_summary']
    raw_id_fields = ['vehicle', 'maintenance', 'created_by']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('معلومات المركبة', {
            'fields': ('vehicle', 'maintenance')
        }),
        ('نوع الصيانة', {
            'fields': ('maintenance_type', 'service_location', 'performed_by')
        }),
        ('التكاليف', {
            'fields': ('parts_cost', 'labor_cost', 'other_cost', 'total_cost', 'cost_responsibility')
        }),
        ('النتائج', {
            'fields': ('results_summary', 'parts_replaced', 'defects_fixed')
        }),
        ('الحالة', {
            'fields': ('is_completed', 'completed_at', 'notes')
        }),
        ('المسئول', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(AnnualInspection)
class AnnualInspectionAdmin(admin.ModelAdmin):
    list_display = ['inspection_number', 'vehicle', 'inspection_date', 'expiry_date', 'result', 'inspector']
    list_filter = ['result', 'inspection_type', 'inspection_date']
    search_fields = ['inspection_number', 'vehicle__plate_number', 'inspection_center']
    readonly_fields = ['inspector', 'created_at']


@admin.register(MaintenanceTask)
class MaintenanceTaskAdmin(admin.ModelAdmin):
    list_display = ['maintenance_order', 'description', 'status', 'worker', 'labor_cost', 'completed_at']
    list_filter = ['status', 'worker']
    search_fields = ['maintenance_order__order_number', 'description']


@admin.register(MaintenanceExecution)
class MaintenanceExecutionAdmin(admin.ModelAdmin):
    list_display = ['maintenance_order', 'execution_type', 'service_center', 'external_worker_name', 'start_date', 'cost']
    list_filter = ['execution_type', 'service_center', 'start_date']
    search_fields = ['maintenance_order__order_number', 'external_worker_name']
    readonly_fields = ['created_by', 'created_at']
