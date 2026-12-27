from django.contrib import admin
from .models import Alert, AlertLog

@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ['alert_type', 'priority', 'status', 'vehicle', 'driver', 'is_read', 'created_at']
    list_filter = ['alert_type', 'priority', 'status', 'is_read', 'created_at']
    search_fields = ['title', 'description', 'vehicle__plate_number', 'driver__user__first_name']
    raw_id_fields = ['vehicle', 'driver', 'acknowledged_by']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('التنبيه', {
            'fields': ('alert_type', 'priority', 'status', 'title', 'description')
        }),
        ('الربط', {
            'fields': ('vehicle', 'driver', 'related_model', 'related_id')
        }),
        ('التفاصيل', {
            'fields': ('expiry_date', 'days_remaining')
        }),
        ('القراءة والإقرار', {
            'fields': ('is_read', 'acknowledged_at', 'acknowledged_by')
        }),
        ('المسئول', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        if obj:  # تحرير موجود
            return readonly + ('alert_type', 'vehicle', 'driver')
        return readonly


@admin.register(AlertLog)
class AlertLogAdmin(admin.ModelAdmin):
    list_display = ['alert_type', 'priority', 'vehicle', 'driver', 'resolved_by', 'created_at']
    list_filter = ['alert_type', 'priority', 'created_at']
    search_fields = ['title', 'description', 'vehicle__plate_number', 'driver__user__first_name']
    raw_id_fields = ['vehicle', 'driver', 'resolved_by']
    readonly_fields = ['created_at']
