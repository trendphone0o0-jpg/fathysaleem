from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'trailers/(?P<trailer_id>\d+)/phone-numbers', views.TrailerPhoneNumberViewSet, basename='trailer-phone-numbers')
router.register(r'trailers/(?P<trailer_id>\d+)/maintenance-logs', views.TrailerMaintenanceLogViewSet, basename='trailer-maintenance-logs')
router.register(r'trailer-assignments', views.TrailerAssignmentViewSet, basename='trailer-assignment')

urlpatterns = [
    # Vehicles
    path('', views.VehicleListCreateView.as_view(), name='vehicle-list'),
    path('<int:pk>/', views.VehicleDetailView.as_view(), name='vehicle-detail'),
    path('<int:vehicle_id>/360/', views.vehicle_360, name='vehicle-360'),
    path('available/', views.available_vehicles, name='available-vehicles'),
    path('<int:vehicle_id>/status/', views.update_vehicle_status, name='update-vehicle-status'),
    path('<int:vehicle_id>/history/', views.VehicleStatusHistoryListView.as_view(), name='vehicle-status-history'),
    
    # Lifecycle Management
    path('lifecycle/by-status/', views.vehicles_by_lifecycle_status, name='vehicles-by-lifecycle-status'),
    path('lifecycle/statistics/', views.lifecycle_statistics, name='lifecycle-statistics'),
    path('<int:vehicle_id>/lifecycle/move/', views.move_vehicle_lifecycle, name='move-vehicle-lifecycle'),
    path('<int:vehicle_id>/lifecycle/timeline/', views.VehicleLifecycleTimelineListView.as_view(), name='vehicle-lifecycle-timeline'),
    
    # Trailers
    path('trailers/', views.TrailerListCreateView.as_view(), name='trailer-list'),
    path('trailers/<int:pk>/', views.TrailerDetailView.as_view(), name='trailer-detail'),
    path('trailers/available/', views.available_trailers, name='available-trailers'),
    path('trailers/statistics/', views.trailer_statistics, name='trailer-statistics'),
    path('trailers/maintenance-due/', views.trailer_maintenance_due, name='trailer-maintenance-due'),
    path('trailers/insurance-expiry/', views.trailer_insurance_expiry, name='trailer-insurance-expiry'),
    
    # Router URLs
    path('', include(router.urls)),
]
