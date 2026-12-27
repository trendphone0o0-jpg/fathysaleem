from django.contrib import admin
from .models import Company, Route

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'contact_person', 'phone']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ['company', 'from_location', 'to_location', 'distance_km', 'fixed_salary', 'is_active']
    list_filter = ['company', 'is_active', 'created_at']
    search_fields = ['company__name', 'from_location', 'to_location']
    readonly_fields = ['created_at', 'updated_at']
