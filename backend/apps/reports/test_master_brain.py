from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from rest_framework.test import APIClient

from .models import AuditLog, EntityDocument, EntityDocumentVersion, Notification, ReportDefinition, ReportExecution
from .services import notify_user, record_audit


class MasterBrainTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='brain-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_audit_and_notification_are_visible_in_control_center(self):
        record_audit(
            user=self.user,
            action='approve',
            entity_type='PurchaseOrder',
            entity_id=12,
            old_values={'status': 'submitted'},
            new_values={'status': 'approved'},
        )
        notify_user(
            user=self.user,
            notification_type='purchase_order_approved',
            title='أمر شراء معتمد',
            message='تم اعتماد أمر الشراء',
            priority='high',
            entity_type='PurchaseOrder',
            entity_id=12,
        )

        audit_response = self.client.get('/api/reports/audit/?entity_type=PurchaseOrder')
        self.assertEqual(audit_response.status_code, 200)
        self.assertEqual(len(audit_response.data['results']), 1)
        notification_response = self.client.get('/api/reports/notifications/unread/')
        self.assertEqual(notification_response.status_code, 200)
        notifications = notification_response.data['results'] if isinstance(notification_response.data, dict) else notification_response.data
        self.assertEqual(len(notifications), 1)

        notification_id = notifications[0]['id']
        read_response = self.client.post(f'/api/reports/notifications/{notification_id}/mark_read/')
        self.assertEqual(read_response.status_code, 200)
        self.assertEqual(Notification.objects.get(pk=notification_id).read_at is not None, True)
        self.assertEqual(AuditLog.objects.count(), 1)

    def test_document_versions_are_numbered_and_previous_version_is_superseded(self):
        document = EntityDocument.objects.create(
            title='عقد اختبار',
            document_type='contract',
            content_type=ContentType.objects.get_for_model(type(self.user)),
            object_id=self.user.id,
            uploaded_by=self.user,
        )
        first = self.client.post('/api/reports/document-versions/', {
            'document': document.id,
            'snapshot': {'title': 'V1'},
        }, format='json')
        self.assertEqual(first.status_code, 201)
        second = self.client.post('/api/reports/document-versions/', {
            'document': document.id,
            'snapshot': {'title': 'V2'},
        }, format='json')
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.data['version'], 2)
        approved = self.client.post(f"/api/reports/document-versions/{second.data['id']}/approve/")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(EntityDocumentVersion.objects.get(pk=first.data['id']).status, 'superseded')
        self.assertEqual(EntityDocumentVersion.objects.get(pk=second.data['id']).status, 'approved')

    def test_report_definition_execution_keeps_filters_and_result_snapshot(self):
        definition_response = self.client.post('/api/reports/definitions/', {
            'name': 'تقرير تكلفة الأسطول',
            'code': 'fleet-cost',
            'report_type': 'vehicle_cost',
            'filters': {'branch': 1, 'year': 2026},
            'columns': ['vehicle', 'total_cost'],
            'grouping': ['vehicle'],
            'sorting': ['-total_cost'],
        }, format='json')
        self.assertEqual(definition_response.status_code, 201)
        execution_response = self.client.post(
            f"/api/reports/definitions/{definition_response.data['id']}/execute/",
            {'filters': {'branch': 2, 'year': 2026}, 'output_format': 'json'},
            format='json',
        )
        self.assertEqual(execution_response.status_code, 201)
        execution = ReportExecution.objects.get()
        self.assertEqual(execution.filters_snapshot, {'branch': 2, 'year': 2026})
        self.assertEqual(execution.result_snapshot['columns'], ['vehicle', 'total_cost'])

    def test_control_center_dashboard_aggregates_kpis_for_reports_documents_and_alerts(self):
        report_definition = ReportDefinition.objects.create(
            name='تقرير المشتريات',
            code='purchases',
            report_type='financial',
            created_by=self.user,
        )
        ReportExecution.objects.create(
            definition=report_definition,
            executed_by=self.user,
            filters_snapshot={'month': 9},
            output_format='json',
            status='completed',
            result_snapshot={'rows': [1, 2]},
        )
        EntityDocument.objects.create(
            title='عقد فرع',
            document_type='contract',
            content_type=ContentType.objects.get_for_model(type(self.user)),
            object_id=self.user.id,
            uploaded_by=self.user,
        )
        notify_user(
            user=self.user,
            notification_type='document_expiring',
            title='وثيقة قريبة من الانتهاء',
            message='إتاحة العقد تنتهي خلال 5 أيام',
            priority='medium',
            entity_type='Vehicle',
            entity_id=1,
        )
        record_audit(
            user=self.user,
            action='approve',
            entity_type='PurchaseOrder',
            entity_id=42,
            old_values={'status': 'submitted'},
            new_values={'status': 'approved'},
        )

        response = self.client.get('/api/reports/control-center/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('kpis', response.data)
        self.assertGreaterEqual(response.data['kpis']['total_reports'], 1)
        self.assertGreaterEqual(response.data['kpis']['unread_notifications'], 1)
        self.assertGreaterEqual(response.data['kpis']['audit_events_24h'], 1)
