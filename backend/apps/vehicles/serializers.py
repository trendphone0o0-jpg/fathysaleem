from rest_framework import serializers
from .models import Vehicle, VehicleStatusHistory, Trailer, VehicleLifecycleTimeline, TrailerPhoneNumber, TrailerMaintenanceLog, TrailerAssignment

class TrailerPhoneNumberSerializer(serializers.ModelSerializer):
    phone_type_display = serializers.CharField(source='get_phone_type_display', read_only=True)
    
    class Meta:
        model = TrailerPhoneNumber
        fields = ['id', 'phone_number', 'phone_type', 'phone_type_display', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class TrailerMaintenanceLogSerializer(serializers.ModelSerializer):
    maintenance_type_display = serializers.CharField(source='get_maintenance_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = TrailerMaintenanceLog
        fields = ['id', 'maintenance_type', 'maintenance_type_display', 'maintenance_date', 
                 'description', 'cost', 'technician_name', 'next_maintenance_date', 
                 'created_at', 'created_by', 'created_by_name']
        read_only_fields = ['id', 'created_at']


class TrailerSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    trailer_type_display = serializers.CharField(source='get_trailer_type_display', read_only=True)
    condition_status_display = serializers.CharField(source='get_condition_status_display', read_only=True)
    tyre_condition_display = serializers.CharField(source='get_tyre_condition_display', read_only=True)
    responsible_person_name = serializers.CharField(source='responsible_person.username', read_only=True)
    phone_numbers = TrailerPhoneNumberSerializer(many=True, read_only=True)
    maintenance_logs = TrailerMaintenanceLogSerializer(many=True, read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    needs_maintenance = serializers.BooleanField(read_only=True)
    insurance_is_valid = serializers.BooleanField(read_only=True)
    license_is_valid = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Trailer
        fields = ['id', 'plate_number', 'image', 'trailer_type', 'trailer_type_display', 
                 'color', 'manufacture_year', 'capacity_tons', 'tare_weight', 'gross_weight',
                 'number_of_tyres', 'tyre_condition', 'tyre_condition_display',
                 'status', 'status_display', 'condition_status', 'condition_status_display',
                 'last_maintenance_date', 'next_maintenance_date', 'last_inspection_date',
                 'insurance_number', 'insurance_expiry', 'license_expiry',
                 'branch', 'branch_name', 'responsible_person', 'responsible_person_name',
                 'phone_numbers', 'maintenance_logs', 'notes',
                 'is_available', 'needs_maintenance', 'insurance_is_valid', 'license_is_valid',
                 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

class VehicleStatusHistorySerializer(serializers.ModelSerializer):
    vehicle_info = serializers.CharField(source='vehicle.__str__', read_only=True)
    changed_by_name = serializers.CharField(source='changed_by.username', read_only=True)
    
    class Meta:
        model = VehicleStatusHistory
        fields = ['id', 'vehicle', 'vehicle_info', 'status', 'changed_at', 
                 'changed_by', 'changed_by_name', 'notes']
        read_only_fields = ['id', 'changed_at']

class VehicleLifecycleTimelineSerializer(serializers.ModelSerializer):
    vehicle_info = serializers.CharField(source='vehicle.__str__', read_only=True)
    changed_by_name = serializers.CharField(source='changed_by.username', read_only=True)
    
    class Meta:
        model = VehicleLifecycleTimeline
        fields = ['id', 'vehicle', 'vehicle_info', 'from_status', 'to_status', 
                 'changed_at', 'changed_by', 'changed_by_name', 'notes']
        read_only_fields = ['id', 'changed_at']


class TrailerAssignmentSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    trailer_plate = serializers.CharField(source='trailer.plate_number', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.username', read_only=True)
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = TrailerAssignment
        fields = ['id', 'vehicle', 'vehicle_plate', 'trailer', 'trailer_plate', 'assigned_at',
                  'released_at', 'assigned_by', 'assigned_by_name', 'notes', 'is_active', 'created_at']
        read_only_fields = ['id', 'assigned_by', 'released_at', 'created_at']

class VehicleSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=Vehicle.STATUS_CHOICES, default='in_garage')
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    trailer_plate = serializers.CharField(source='trailer.plate_number', read_only=True, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    fuel_type_display = serializers.CharField(source='get_fuel_type_display', read_only=True)
    condition_status_display = serializers.CharField(source='get_condition_status_display', read_only=True)
    oil_type_name = serializers.CharField(source='oil_type.name', read_only=True)
    oil_type_emoji = serializers.CharField(source='oil_type.emoji', read_only=True)
    responsible_person_name = serializers.CharField(source='responsible_person.username', read_only=True)
    lifecycle_timeline = VehicleLifecycleTimelineSerializer(many=True, read_only=True)
    
    class Meta:
        model = Vehicle
        fields = ['id', 'plate_number', 'chassis_number', 'engine_number', 'image', 'make', 'model', 'year', 'vehicle_type', 
                 'fuel_type', 'fuel_type_display', 'fuel_tank_capacity', 'engine_type', 'engine_power',
                 'load_capacity', 'number_of_axles', 'max_speed',
                 'current_mileage', 'condition_status', 'condition_status_display',
                 'purchase_date', 'license_expiry', 'insurance_expiry',
                 'status', 'status_display', 'branch', 'branch_name', 
                 'trailer', 'trailer_plate', 'oil_type', 'oil_type_name', 'oil_type_emoji',
                 'responsible_person', 'responsible_person_name',
                 'notes', 'lifecycle_timeline', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def create(self, validated_data):
        validated_data['status'] = 'in_garage'
        return super().create(validated_data)
