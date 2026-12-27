from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse

def api_info(request):
    """API info endpoint for root URL"""
    return JsonResponse({
        'message': 'Garage Management System API',
        'version': '1.0.0',
        'endpoints': {
            'admin': '/admin/',
            'authentication': '/api/auth/',
            'branches': '/api/branches/',
            'vehicles': '/api/vehicles/',
            'companies': '/api/companies/',
            'journeys': '/api/journeys/',
            'maintenance': '/api/maintenance/',
            'reports': '/api/reports/',
            'spare_parts': '/api/spare-parts/',
            'traffic': '/api/traffic/',
            'rental_shops': '/api/rental/',
            'alerts': '/api/alerts/',
            'settings': '/api/settings/',
        },
        'frontend': 'http://localhost:3000',
        'status': 'running'
    })

urlpatterns = [
    path('', api_info, name='api-info'),
    path('admin/', admin.site.urls),
    path('api/auth/', include('apps.authentication.urls')),
    path('api/branches/', include('apps.branches.urls')),
    path('api/vehicles/', include('apps.vehicles.urls')),
    path('api/companies/', include('apps.companies.urls')),
    path('api/journeys/', include('apps.journeys.urls')),
    path('api/maintenance/', include('apps.maintenance.urls')),
    path('api/reports/', include('apps.reports.urls')),
    path('api/spare-parts/', include('apps.spare_parts.urls')),
    path('api/traffic/', include('apps.traffic.urls')),
    path('api/rental/', include('apps.rental_shops.urls')),
    path('api/alerts/', include('apps.alerts.urls')),
    path('api/settings/', include('apps.settings.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
