from django.contrib import admin
from .models import Report, ReportDefinition, ReportExecution, EntityDocument, EntityDocumentVersion, EntityTimelineEvent, EntityComplianceRecord, AuditLog, Notification

@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ['name', 'report_type', 'generated_by', 'generated_at']
    list_filter = ['report_type', 'generated_at']
    search_fields = ['name', 'generated_by__username']
    readonly_fields = ['generated_at', 'generated_by']


@admin.register(ReportDefinition)
class ReportDefinitionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'report_type', 'status', 'created_by', 'updated_at']
    list_filter = ['report_type', 'status', 'updated_at']
    search_fields = ['name', 'code', 'description']
    readonly_fields = ['created_by', 'created_at', 'updated_at']


@admin.register(ReportExecution)
class ReportExecutionAdmin(admin.ModelAdmin):
    list_display = ['definition', 'executed_by', 'output_format', 'status', 'executed_at', 'completed_at']
    list_filter = ['status', 'output_format', 'executed_at']
    search_fields = ['definition__name', 'executed_by__username']
    readonly_fields = [field.name for field in ReportExecution._meta.fields]


@admin.register(EntityDocument)
class EntityDocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'document_type', 'content_type', 'object_id', 'expires_at', 'uploaded_by']
    list_filter = ['document_type', 'content_type', 'expires_at']
    search_fields = ['title', 'document_number']
    readonly_fields = ['uploaded_by', 'created_at']


@admin.register(EntityDocumentVersion)
class EntityDocumentVersionAdmin(admin.ModelAdmin):
    list_display = ['document', 'version', 'status', 'created_by', 'approved_by', 'created_at']
    list_filter = ['status', 'created_at', 'approved_at']
    search_fields = ['document__title', 'document__document_number']
    readonly_fields = ['version', 'status', 'created_by', 'approved_by', 'created_at', 'approved_at']


@admin.register(EntityTimelineEvent)
class EntityTimelineEventAdmin(admin.ModelAdmin):
    list_display = ['occurred_at', 'event_type', 'title', 'content_type', 'object_id', 'actor']
    list_filter = ['event_type', 'content_type', 'occurred_at']
    search_fields = ['title', 'description']
    readonly_fields = ['actor', 'created_at']


@admin.register(EntityComplianceRecord)
class EntityComplianceRecordAdmin(admin.ModelAdmin):
    list_display = ['title', 'requirement_code', 'status', 'due_date', 'content_type', 'object_id', 'checked_by']
    list_filter = ['status', 'content_type', 'due_date']
    search_fields = ['title', 'requirement_code']
    readonly_fields = ['checked_by', 'checked_at', 'updated_at']


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'user', 'action', 'entity_type', 'entity_id', 'ip_address']
    list_filter = ['action', 'entity_type', 'created_at']
    search_fields = ['user__username', 'entity_type', 'device']
    readonly_fields = [field.name for field in AuditLog._meta.fields]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'user', 'notification_type', 'title', 'priority', 'read_at']
    list_filter = ['priority', 'notification_type', 'read_at']
    search_fields = ['user__username', 'title', 'message']
    readonly_fields = ['created_at', 'read_at']
