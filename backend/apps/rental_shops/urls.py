from django.urls import path, include
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'shops', views.RentalShopViewSet, basename='rental-shop')
router.register(r'contracts', views.RentalContractViewSet, basename='rental-contract')
router.register(r'payments', views.RentalPaymentViewSet, basename='rental-payment')
router.register(r'alerts', views.RentalAlertViewSet, basename='rental-alert')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', views.rental_dashboard, name='rental-dashboard'),
]
