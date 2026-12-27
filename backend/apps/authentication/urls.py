from django.urls import path
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'phone-numbers', views.PhoneNumberViewSet, basename='phone-number')

urlpatterns = [
    # Router URLs for phone numbers
    *router.urls,
    
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('users/', views.UserListView.as_view(), name='user-list'),
    path('users/<int:user_id>/role/', views.update_user_role, name='update-user-role'),
    path('users/<int:user_id>/role/', views.update_user_role, name='update-user-role'),
    path('drivers-list/', views.DriverListView.as_view(), name='driver-list-simple'),
    path('drivers/', views.DriverProfileListView.as_view(), name='driver-list'),
    path('drivers/<int:pk>/', views.DriverProfileDetailView.as_view(), name='driver-detail'),
    path('drivers/<int:driver_id>/status/', views.update_driver_status, name='update-driver-status'),
    path('workers/<int:pk>/', views.WorkerProfileDetailView.as_view(), name='worker-detail'),
    path('employees/<int:pk>/', views.EmployeeProfileDetailView.as_view(), name='employee-detail'),
    path('branch-managers/<int:pk>/', views.BranchManagerProfileDetailView.as_view(), name='branch-manager-detail'),
    path('status-history/', views.UserStatusHistoryListView.as_view(), name='user-status-history'),
    
    # Driver Accounting
    path('accounting/', views.driver_accounting_list, name='driver-accounting-list'),
    path('accounting/<int:driver_id>/', views.driver_accounting_detail, name='driver-accounting-detail'),
    path('accounting/<int:driver_id>/history/', views.driver_accounting_history, name='driver-accounting-history'),
    path('accounting/<int:accounting_id>/paid/', views.mark_accounting_paid, name='mark-accounting-paid'),
    path('accounting/<int:accounting_id>/deductions/', views.update_accounting_deductions, name='update-accounting-deductions'),
]
