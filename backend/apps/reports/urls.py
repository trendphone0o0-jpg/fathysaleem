from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'documents', views.EntityDocumentViewSet, basename='entity-document')
router.register(r'definitions', views.ReportDefinitionViewSet, basename='report-definition')
router.register(r'executions', views.ReportExecutionViewSet, basename='report-execution')
router.register(r'document-versions', views.EntityDocumentVersionViewSet, basename='entity-document-version')
router.register(r'timeline', views.EntityTimelineEventViewSet, basename='entity-timeline')
router.register(r'compliance', views.EntityComplianceRecordViewSet, basename='entity-compliance')
router.register(r'audit', views.AuditLogViewSet, basename='audit-log')
router.register(r'notifications', views.NotificationViewSet, basename='notification')

urlpatterns = [
    path('', include(router.urls)),
    path('entity-overview/', views.entity_overview, name='entity-overview'),
    path('control-center/', views.control_center_dashboard, name='control-center-dashboard'),
    path('', views.ReportListCreateView.as_view(), name='report-list'),
    path('journey-summary/', views.journey_summary_report, name='journey-summary-report'),
    path('driver-performance/', views.driver_performance_report, name='driver-performance-report'),
    path('vehicle-usage/', views.vehicle_usage_report, name='vehicle-usage-report'),
    path('route-fuel-efficiency/', views.route_fuel_efficiency_report, name='route-fuel-efficiency-report'),
    path('vehicle-maintenance-costs/', views.vehicle_maintenance_cost_report, name='vehicle-maintenance-cost-report'),
    path('financial/', views.financial_report, name='financial-report'),
    path('branch-custody/', views.branch_custody_report, name='branch-custody-report'),
    path('dashboard/', views.dashboard_stats, name='dashboard-stats'),
    path('export/', views.export_report, name='export-report'),
]
