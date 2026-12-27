from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from apps.authentication.models import User
from apps.vehicles.models import Vehicle

class Report(models.Model):
    REPORT_TYPES = [
        ('journey_summary', 'ملخص الجولات'),
        ('driver_performance', 'أداء السائقين'),
        ('vehicle_usage', 'استخدام المركبات'),
        ('financial', 'مالي'),
        ('maintenance', 'صيانة'),
    ]
    
    name = models.CharField(max_length=200, verbose_name='اسم التقرير')
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES, verbose_name='نوع التقرير')
    parameters = models.JSONField(default=dict, verbose_name='المعلمات')
    generated_by = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='أنشأها')
    file_path = models.CharField(max_length=500, blank=True, verbose_name='مسار الملف')
    generated_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')

    class Meta:
        verbose_name = 'تقرير'
        verbose_name_plural = 'التقارير'
        ordering = ['-generated_at']

    def __str__(self):
        return f"{self.name} - {self.generated_at.strftime('%Y-%m-%d')}"


class ReportDefinition(models.Model):
    STATUS_CHOICES = [('active', 'نشط'), ('archived', 'مؤرشف')]

    name = models.CharField(max_length=200)
    code = models.CharField(max_length=80, unique=True)
    report_type = models.CharField(max_length=60)
    description = models.TextField(blank=True)
    filters = models.JSONField(default=dict, blank=True)
    columns = models.JSONField(default=list, blank=True)
    grouping = models.JSONField(default=list, blank=True)
    sorting = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='report_definitions_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class ReportExecution(models.Model):
    FORMAT_CHOICES = [('json', 'JSON'), ('csv', 'CSV'), ('pdf', 'PDF'), ('xlsx', 'Excel')]
    STATUS_CHOICES = [('running', 'قيد التشغيل'), ('completed', 'مكتمل'), ('failed', 'فشل')]

    definition = models.ForeignKey(ReportDefinition, on_delete=models.PROTECT, related_name='executions')
    executed_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='report_executions')
    filters_snapshot = models.JSONField(default=dict, blank=True)
    output_format = models.CharField(max_length=20, choices=FORMAT_CHOICES, default='json')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running')
    result_snapshot = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    executed_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-executed_at']


class EntityDocument(models.Model):
    """وثيقة موحدة يمكن ربطها بأي كيان مهم في النظام."""
    DOCUMENT_TYPES = [
        ('license', 'ترخيص'),
        ('insurance', 'تأمين'),
        ('inspection', 'فحص'),
        ('contract', 'عقد'),
        ('invoice', 'فاتورة'),
        ('receipt', 'إيصال'),
        ('photo', 'صورة'),
        ('other', 'أخرى'),
    ]

    title = models.CharField(max_length=200)
    document_type = models.CharField(max_length=30, choices=DOCUMENT_TYPES, default='other')
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT, related_name='entity_documents')
    object_id = models.PositiveBigIntegerField()
    entity = GenericForeignKey('content_type', 'object_id')
    document_number = models.CharField(max_length=100, blank=True)
    issued_at = models.DateField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    attachment = models.FileField(upload_to='entity_documents/', blank=True, null=True)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='uploaded_entity_documents')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['content_type', 'object_id']),
            models.Index(fields=['expires_at']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['document_number'],
                condition=~models.Q(document_number=''),
                name='unique_entity_document_number',
            ),
        ]

    def __str__(self):
        return f"{self.title} - {self.object_id}"


class EntityDocumentVersion(models.Model):
    STATUS_CHOICES = [('draft', 'مسودة'), ('approved', 'معتمدة'), ('superseded', 'مستبدلة')]

    document = models.ForeignKey(EntityDocument, on_delete=models.PROTECT, related_name='versions')
    version = models.PositiveIntegerField()
    file = models.FileField(upload_to='entity_document_versions/', blank=True, null=True)
    snapshot = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='entity_document_versions_created')
    approved_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name='entity_document_versions_approved')
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-version']
        constraints = [
            models.UniqueConstraint(fields=['document', 'version'], name='unique_entity_document_version')
        ]

    def __str__(self):
        return f"{self.document.title} V{self.version}"


class EntityTimelineEvent(models.Model):
    """حدث زمني موحد للتشغيل والصيانة والمالية والامتثال."""
    event_type = models.CharField(max_length=50)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT, related_name='timeline_events')
    object_id = models.PositiveBigIntegerField()
    entity = GenericForeignKey('content_type', 'object_id')
    occurred_at = models.DateTimeField()
    actor = models.ForeignKey(User, on_delete=models.PROTECT, related_name='entity_timeline_events')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-occurred_at', '-created_at']
        indexes = [
            models.Index(fields=['content_type', 'object_id', '-occurred_at']),
        ]

    def __str__(self):
        return f"{self.title} - {self.object_id}"


class EntityComplianceRecord(models.Model):
    """التزام قانوني أو تشغيلي مرتبط بأي كيان."""
    STATUS_CHOICES = [
        ('valid', 'ساري'),
        ('due_soon', 'يستحق قريباً'),
        ('expired', 'منتهي'),
        ('not_applicable', 'غير منطبق'),
    ]

    requirement_code = models.CharField(max_length=60)
    title = models.CharField(max_length=200)
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT, related_name='compliance_records')
    object_id = models.PositiveBigIntegerField()
    entity = GenericForeignKey('content_type', 'object_id')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='valid')
    due_date = models.DateField(null=True, blank=True)
    reference_document = models.ForeignKey(EntityDocument, on_delete=models.PROTECT, null=True, blank=True, related_name='compliance_records')
    notes = models.TextField(blank=True)
    checked_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='checked_compliance_records')
    checked_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', 'title']
        constraints = [
            models.UniqueConstraint(
                fields=['requirement_code', 'content_type', 'object_id'],
                name='unique_entity_compliance_requirement',
            )
        ]
        indexes = [
            models.Index(fields=['content_type', 'object_id']),
            models.Index(fields=['status', 'due_date']),
        ]

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"


class AuditLog(models.Model):
    ACTIONS = [('create', 'إنشاء'), ('update', 'تعديل'), ('delete', 'حذف'), ('approve', 'اعتماد'), ('reverse', 'عكس'), ('login', 'دخول')]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='audit_logs')
    action = models.CharField(max_length=20, choices=ACTIONS)
    entity_type = models.CharField(max_length=100)
    entity_id = models.PositiveBigIntegerField(null=True, blank=True)
    old_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)
    device = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['entity_type', 'entity_id']), models.Index(fields=['user', '-created_at'])]


class Notification(models.Model):
    PRIORITIES = [('low', 'منخفضة'), ('medium', 'متوسطة'), ('high', 'عالية'), ('urgent', 'عاجلة')]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='notifications')
    notification_type = models.CharField(max_length=60)
    title = models.CharField(max_length=200)
    message = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITIES, default='medium')
    entity_type = models.CharField(max_length=100, blank=True)
    entity_id = models.PositiveBigIntegerField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', 'read_at', '-created_at'])]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'notification_type', 'entity_type', 'entity_id'],
                condition=(
                    models.Q(entity_id__isnull=False)
                    & ~models.Q(entity_type='')
                ),
                name='unique_user_notification_entity',
            ),
        ]
