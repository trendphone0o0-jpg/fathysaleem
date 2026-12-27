from rest_framework import serializers
from .models import Alert, AlertLog

class AlertSerializer(serializers.ModelSerializer):
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    vehicle_info = serializers.SerializerMethodField()
    driver_info = serializers.SerializerMethodField()
    acknowledged_by_name = serializers.CharField(source='acknowledged_by.username', read_only=True, allow_null=True)
    
    class Meta:
        model = Alert
        fields = ['id', 'alert_type', 'alert_type_display', 'priority', 'priority_display',
                  'status', 'status_display', 'title', 'description',
                  'vehicle', 'vehicle_info', 'driver', 'driver_info',
                  'expiry_date', 'days_remaining',
                  'related_model', 'related_id',
                  'is_read', 'acknowledged_at', 'acknowledged_by', 'acknowledged_by_name',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_vehicle_info(self, obj):
        if obj.vehicle:
            return {
                'id': obj.vehicle.id,
                'plate_number': obj.vehicle.plate_number,
                'make': obj.vehicle.make,
                'model': obj.vehicle.model
            }
        return None
    
    def get_driver_info(self, obj):
        if obj.driver:
            return {
                'id': obj.driver.id,
                'name': obj.driver.user.get_full_name(),
                'license_number': obj.driver.license_number if hasattr(obj.driver, 'license_number') else None
            }
        return None


class AlertLogSerializer(serializers.ModelSerializer):
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    vehicle_info = serializers.SerializerMethodField()
    driver_info = serializers.SerializerMethodField()
    resolved_by_name = serializers.CharField(source='resolved_by.username', read_only=True, allow_null=True)
    
    class Meta:
        model = AlertLog
        fields = ['id', 'alert_type', 'alert_type_display', 'priority', 'priority_display',
                  'title', 'description', 'vehicle', 'vehicle_info', 'driver', 'driver_info',
                  'action_taken', 'resolved_by', 'resolved_by_name', 'resolved_at',
                  'created_at']
        read_only_fields = ['id', 'created_at']
    
    def get_vehicle_info(self, obj):
        if obj.vehicle:
            return {
                'id': obj.vehicle.id,
                'plate_number': obj.vehicle.plate_number
            }
        return None
    
    def get_driver_info(self, obj):
        if obj.driver:
            return {
                'id': obj.driver.id,
                'name': obj.driver.user.get_full_name()
            }
        return None
