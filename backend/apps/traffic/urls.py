from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'violations', views.TrafficViolationViewSet, basename='violation')
router.register(r'driver-ledger', views.DriverLedgerEntryViewSet, basename='driver-ledger')
router.register(r'insurance-policies', views.InsurancePolicyViewSet, basename='insurance-policy')
router.register(r'accidents', views.AccidentViewSet, basename='accident')
router.register(r'insurance-claims', views.InsuranceClaimViewSet, basename='insurance-claim')
router.register(r'documents', views.TrafficDocumentViewSet, basename='document')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', views.traffic_alerts_dashboard, name='traffic-dashboard'),
]
