from rest_framework import serializers
from .models import Report, ReportDefinition, ReportExecution, EntityDocument, EntityDocumentVersion, EntityTimelineEvent, EntityComplianceRecord, AuditLog, Notification
from django.contrib.contenttypes.models import ContentType

class ReportSerializer(serializers.ModelSerializer):
    generated_by_name = serializers.CharField(source='generated_by.username', read_only=True)
    report_type_display = serializers.CharField(source='get_report_type_display', read_only=True)
    
    class Meta:
        model = Report
        fields = ['id', 'name', 'report_type', 'report_type_display', 'parameters',
                 'generated_by', 'generated_by_name', 'file_path', 'generated_at']
        read_only_fields = ['id', 'generated_at', 'generated_by']


class ReportDefinitionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = ReportDefinition
        fields = ['id', 'name', 'code', 'report_type', 'description', 'filters', 'columns',
                  'grouping', 'sorting', 'status', 'created_by', 'created_by_name',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']


class ReportExecutionSerializer(serializers.ModelSerializer):
    definition_name = serializers.CharField(source='definition.name', read_only=True)
    executed_by_name = serializers.CharField(source='executed_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ReportExecution
        fields = ['id', 'definition', 'definition_name', 'executed_by', 'executed_by_name',
                  'filters_snapshot', 'output_format', 'status', 'status_display',
                  'result_snapshot', 'error_message', 'executed_at', 'completed_at']
        read_only_fields = ['id', 'executed_by', 'status', 'result_snapshot', 'error_message', 'executed_at', 'completed_at']


class EntityReferenceSerializerMixin(serializers.Serializer):
    entity_type = serializers.CharField(write_only=True, required=False)

    def validate_entity_type(self, value):
        try:
            return ContentType.objects.get(model=value.lower())
        except ContentType.DoesNotExist as exc:
            raise serializers.ValidationError('نوع الكيان غير معروف') from exc

    def validate(self, attrs):
        entity_type = attrs.pop('entity_type', None)
        if entity_type:
            attrs['content_type'] = entity_type
        if not attrs.get('content_type'):
            raise serializers.ValidationError({'entity_type': 'نوع الكيان مطلوب'})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['entity_type'] = instance.content_type.model
        return data


class EntityDocumentSerializer(EntityReferenceSerializerMixin, serializers.ModelSerializer):
    document_type_display = serializers.CharField(source='get_document_type_display', read_only=True)
    uploaded_by_name = serializers.CharField(source='uploaded_by.username', read_only=True)

    class Meta:
        model = EntityDocument
        fields = ['id', 'title', 'document_type', 'document_type_display', 'entity_type',
                  'content_type', 'object_id', 'document_number', 'issued_at', 'expires_at',
                  'attachment', 'notes', 'uploaded_by', 'uploaded_by_name', 'created_at']
        read_only_fields = ['id', 'content_type', 'uploaded_by', 'created_at']


class EntityDocumentVersionSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.username', read_only=True, allow_null=True)

    class Meta:
        model = EntityDocumentVersion
        fields = ['id', 'document', 'version', 'file', 'snapshot', 'status', 'status_display',
                  'created_by', 'created_by_name', 'approved_by', 'approved_by_name',
                  'created_at', 'approved_at']
        read_only_fields = ['id', 'version', 'status', 'created_by', 'approved_by', 'created_at', 'approved_at']


class EntityTimelineEventSerializer(EntityReferenceSerializerMixin, serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = EntityTimelineEvent
        fields = ['id', 'event_type', 'title', 'description', 'entity_type', 'content_type',
                  'object_id', 'occurred_at', 'actor', 'actor_name', 'metadata', 'created_at']
        read_only_fields = ['id', 'content_type', 'actor', 'created_at']


class EntityComplianceRecordSerializer(EntityReferenceSerializerMixin, serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    checked_by_name = serializers.CharField(source='checked_by.username', read_only=True)

    class Meta:
        model = EntityComplianceRecord
        fields = ['id', 'requirement_code', 'title', 'entity_type', 'content_type', 'object_id',
                  'status', 'status_display', 'due_date', 'reference_document', 'notes',
                  'checked_by', 'checked_by_name', 'checked_at', 'updated_at']
        read_only_fields = ['id', 'content_type', 'checked_by', 'checked_at', 'updated_at']


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'user', 'user_name', 'action', 'action_display', 'entity_type', 'entity_id',
                  'old_values', 'new_values', 'ip_address', 'device', 'created_at']


class NotificationSerializer(serializers.ModelSerializer):
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'user', 'notification_type', 'title', 'message', 'priority',
                  'priority_display', 'entity_type', 'entity_id', 'read_at', 'created_at']
        read_only_fields = ['id', 'user', 'read_at', 'created_at']
