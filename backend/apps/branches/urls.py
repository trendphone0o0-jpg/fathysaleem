from django.urls import path
from rest_framework.routers import SimpleRouter
from . import views

router = SimpleRouter()
router.register(r'phone-numbers', views.BranchPhoneNumberViewSet, basename='branch-phone-number')

urlpatterns = [
    # Router URLs for phone numbers
    *router.urls,
    
    path('', views.BranchListCreateView.as_view(), name='branch-list'),
    path('<int:pk>/', views.BranchDetailView.as_view(), name='branch-detail'),
    path('headquarters/', views.headquarters_view, name='headquarters'),
    path('<int:branch_id>/transactions/', views.CustodyTransactionListView.as_view(), name='custody-transactions'),
    path('<int:branch_id>/add-custody/', views.add_branch_custody, name='add-branch-custody'),
    path('<int:branch_id>/withdraw-custody/', views.withdraw_branch_custody, name='withdraw-branch-custody'),
    path('<int:branch_id>/custody-status/', views.branch_custody_status, name='custody-status'),
    path('<int:branch_id>/alerts/', views.CustodyAlertListView.as_view(), name='branch-alerts'),
    path('<int:branch_id>/statistics/', views.custody_statistics, name='custody-statistics'),
    path('alerts/<int:alert_id>/acknowledge/', views.acknowledge_alert, name='acknowledge-alert'),
    path('summary/', views.all_branches_summary, name='branches-summary'),
]
