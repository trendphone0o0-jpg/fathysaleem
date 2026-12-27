from django.contrib import admin
from .models import TrafficViolation, TrafficDocument, DriverLedgerEntry

@admin.register(TrafficViolation)
class TrafficViolationAdmin(admin.ModelAdmin):
    list_display = ['violation_number', 'vehicle', 'driver', 'violation_type', 'amount', 'status', 'violation_date']
    list_filter = ['violation_type', 'status', 'responsibility', 'violation_date']
    search_fields = ['violation_number', 'vehicle__plate_number', 'driver__user__first_name', 'location']
    raw_id_fields = ['vehicle', 'driver', 'created_by']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('بيانات المخالفة', {
            'fields': ('violation_number', 'violation_type', 'vehicle', 'driver')
        }),
        ('التفاصيل', {
            'fields': ('violation_date', 'location', 'description')
        }),
        ('المبلغ والدفع', {
            'fields': ('amount', 'responsibility', 'payment_date', 'payment_method')
        }),
        ('الحالة', {
            'fields': ('status', 'notes')
        }),
        ('المسئول', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(TrafficDocument)
class TrafficDocumentAdmin(admin.ModelAdmin):
    list_display = ['document_type', 'document_number', 'vehicle', 'driver', 'issue_date', 'expiry_date', 'status']
    list_filter = ['document_type', 'status', 'expiry_date']
    search_fields = ['document_number', 'vehicle__plate_number', 'driver__user__first_name']
    raw_id_fields = ['vehicle', 'driver']
    readonly_fields = ['status', 'created_at', 'updated_at']
    fieldsets = (
        ('نوع الوثيقة', {
            'fields': ('document_type', 'document_number')
        }),
        ('الربط', {
            'fields': ('vehicle', 'driver')
        }),
        ('التواريخ', {
            'fields': ('issue_date', 'expiry_date', 'status')
        }),
        ('التفاصيل', {
            'fields': ('issuing_authority', 'location', 'attachment', 'notes')
        }),
        ('المسئول', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        return readonly + ('created_at', 'updated_at')


@admin.register(DriverLedgerEntry)
class DriverLedgerEntryAdmin(admin.ModelAdmin):
    list_display = ['driver', 'violation', 'amount', 'status', 'settled_at', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['driver__user__username', 'violation__violation_number']
    readonly_fields = ['created_by', 'settled_at', 'created_at']
