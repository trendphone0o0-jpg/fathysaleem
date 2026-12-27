from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'system-settings', views.SystemSettingsViewSet, basename='system-settings')
router.register(r'oil-types', views.OilTypeViewSet, basename='oil-types')
router.register(r'vehicle-oil-levels', views.VehicleOilLevelViewSet, basename='vehicle-oil-levels')

urlpatterns = [
    path('', include(router.urls)),
    path('oil-top-ups/', views.OilTopUpListCreateView.as_view(), name='oil-top-up-list'),
    path('oil-alerts/', views.get_oil_alerts, name='oil-alerts'),
    path('refill-oil/<int:vehicle_id>/', views.refill_oil, name='refill-oil-by-vehicle'),
    path('refill-oil/<int:vehicle_id>/<int:oil_type_id>/', views.refill_oil, name='refill-oil'),
]
