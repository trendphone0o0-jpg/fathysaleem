from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'alerts', views.AlertViewSet, basename='alert')
router.register(r'logs', views.AlertLogViewSet, basename='alert-log')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', views.alerts_center_dashboard, name='alerts-dashboard'),
    path('bulk-acknowledge/', views.bulk_acknowledge_alerts, name='bulk-acknowledge'),
    path('bulk-mark-read/', views.bulk_mark_read_alerts, name='bulk-mark-read'),
]
