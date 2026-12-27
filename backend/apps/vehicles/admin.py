from django.contrib import admin
from .models import Vehicle, VehicleStatusHistory, TrailerAssignment

@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ['plate_number', 'make', 'model', 'year', 'status', 'branch', 'created_at']
    list_filter = ['status', 'branch', 'year', 'created_at']
    search_fields = ['plate_number', 'make', 'model']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(VehicleStatusHistory)
class VehicleStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'status', 'changed_at', 'changed_by']
    list_filter = ['status', 'changed_at']
    search_fields = ['vehicle__plate_number', 'changed_by__username']
    readonly_fields = ['changed_at']


@admin.register(TrailerAssignment)
class TrailerAssignmentAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'trailer', 'assigned_at', 'released_at', 'assigned_by']
    list_filter = ['assigned_at', 'released_at']
    search_fields = ['vehicle__plate_number', 'trailer__plate_number', 'assigned_by__username']
    readonly_fields = ['assigned_by', 'created_at']
