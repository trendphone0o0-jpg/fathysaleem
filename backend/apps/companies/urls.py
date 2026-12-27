from django.urls import path
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'phone-numbers', views.CompanyPhoneNumberViewSet, basename='company-phone-number')

urlpatterns = [
    # Router URLs for phone numbers
    *router.urls,
    
    path('', views.CompanyListCreateView.as_view(), name='company-list'),
    path('<int:pk>/', views.CompanyDetailView.as_view(), name='company-detail'),
    path('routes/', views.RouteListCreateView.as_view(), name='route-list'),
    path('routes/<int:pk>/', views.RouteDetailView.as_view(), name='route-detail'),
    path('<int:company_id>/routes/', views.company_routes, name='company-routes'),
]
