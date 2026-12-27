from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'service-centers', views.ServiceCenterViewSet, basename='service-center')
router.register(r'garage-tools', views.GarageToolViewSet, basename='garage-tool')
router.register(r'technicians', views.MaintenanceTechnicianViewSet, basename='technician')
router.register(r'requests', views.MaintenanceRequestViewSet, basename='maintenance-request')
router.register(r'orders', views.MaintenanceOrderViewSet, basename='maintenance-order')
router.register(r'diagnoses', views.MaintenanceDiagnosisViewSet, basename='maintenance-diagnosis')
router.register(r'labor', views.MaintenanceLaborViewSet, basename='maintenance-labor')
router.register(r'expenses', views.MaintenanceExpenseViewSet, basename='maintenance-expense')
router.register(r'inspections', views.AnnualInspectionViewSet, basename='annual-inspection')
router.register(r'monthly-inspection-plans', views.MonthlyInspectionPlanViewSet, basename='monthly-inspection-plan')
router.register(r'monthly-inspections', views.MonthlyVehicleInspectionViewSet, basename='monthly-inspection')
router.register(r'tasks', views.MaintenanceTaskViewSet, basename='maintenance-task')
router.register(r'executions', views.MaintenanceExecutionViewSet, basename='maintenance-execution')
router.register(r'reports', views.MaintenanceReportViewSet, basename='maintenance-report')

urlpatterns = [
    path('', include(router.urls)),
    
    # Legacy URLs (للتوافقية)
    path('oil-types/', views.OilTypeListCreateView.as_view(), name='oil-type-list'),
    path('oil-types/<int:pk>/', views.OilTypeDetailView.as_view(), name='oil-type-detail'),
    path('oil-changes/', views.OilChangeListCreateView.as_view(), name='oil-change-list'),
    path('oil-changes/<int:pk>/', views.OilChangeDetailView.as_view(), name='oil-change-detail'),
    path('maintenance/', views.MaintenanceListCreateView.as_view(), name='maintenance-list'),
    path('maintenance/<int:pk>/', views.MaintenanceDetailView.as_view(), name='maintenance-detail'),
    path('maintenance/<int:maintenance_id>/start/', views.start_maintenance, name='maintenance-start'),
    path('maintenance/<int:maintenance_id>/cancel/', views.cancel_maintenance, name='maintenance-cancel'),
    path('maintenance/<int:maintenance_id>/finish/', views.finish_maintenance, name='maintenance-finish'),
    path('maintenance-cards/', views.MaintenanceCardListCreateView.as_view(), name='maintenance-card-list'),
    path('maintenance-cards/<int:pk>/', views.MaintenanceCardDetailView.as_view(), name='maintenance-card-detail'),
    path('maintenance-cards/<int:card_id>/export/', views.export_maintenance_card, name='export-maintenance-card'),
    path('maintenance-cards/<int:card_id>/print/', views.print_maintenance_card, name='print-maintenance-card'),
    path('vehicles/<int:vehicle_id>/maintenance-cards/', views.vehicle_maintenance_cards, name='vehicle-maintenance-cards'),
    path('vehicles/<int:vehicle_id>/history/', views.vehicle_maintenance_history, name='vehicle-maintenance-history'),
    path('oil-consumption/', views.vehicle_oil_consumption, name='vehicle-oil-consumption'),
    path('maintenance/<int:maintenance_id>/spare-parts/', views.maintenance_spare_parts, name='maintenance-spare-parts'),
    path('upcoming-oil-changes/', views.upcoming_oil_changes, name='upcoming-oil-changes'),
    
    # Dashboard
    path('dashboard/', views.maintenance_dashboard, name='maintenance-dashboard'),
]
