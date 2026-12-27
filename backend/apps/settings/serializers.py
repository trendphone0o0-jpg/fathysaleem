from decimal import Decimal
from rest_framework import serializers
from .models import SystemSettings, OilType, OilTopUp, VehicleOilLevel


class SystemSettingsSerializer(serializers.ModelSerializer):
    updated_by_name = serializers.CharField(source='updated_by.get_full_name', read_only=True)

    class Meta:
        model = SystemSettings
        fields = [
            'id',
            'company_name',
            'company_address',
            'company_phone',
            'night_allowance_rate',
            'max_advance',
            'updated_at',
            'updated_by',
            'updated_by_name'
        ]


class OilTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = OilType
        fields = [
            'id',
            'name',
            'emoji',
            'description',
            'min_required_liters',
            'warning_threshold_liters',
            'consumption_rate_per_1000_km',
            'change_interval_km',
            'is_active',
            'created_at',
            'updated_at'
        ]


class VehicleOilLevelSerializer(serializers.ModelSerializer):
    oil_type_name = serializers.CharField(source='oil_type.name', read_only=True)
    oil_type_emoji = serializers.CharField(source='oil_type.emoji', read_only=True)
    oil_type_consumption_rate = serializers.DecimalField(source='oil_type.consumption_rate_per_1000_km', read_only=True, max_digits=8, decimal_places=3)
    oil_type_change_interval_km = serializers.IntegerField(source='oil_type.change_interval_km', read_only=True)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    is_below_warning = serializers.BooleanField(read_only=True)
    is_critical = serializers.BooleanField(read_only=True)
    percentage = serializers.SerializerMethodField()
    distance_since_last_refill = serializers.ReadOnlyField()
    estimated_consumed_liters = serializers.ReadOnlyField()
    estimated_remaining_liters = serializers.ReadOnlyField()

    class Meta:
        model = VehicleOilLevel
        fields = [
            'id',
            'vehicle',
            'vehicle_plate',
            'oil_type',
            'oil_type_name',
            'oil_type_emoji',
            'oil_type_consumption_rate',
            'oil_type_change_interval_km',
            'current_liters',
            'last_refill_date',
            'last_refill_amount',
            'last_refill_odometer',
            'distance_since_last_refill',
            'estimated_consumed_liters',
            'estimated_remaining_liters',
            'is_below_warning',
            'is_critical',
            'percentage',
            'updated_at'
        ]

    def get_percentage(self, obj):
        return round(obj.percentage, 2)


class OilTopUpSerializer(serializers.ModelSerializer):
    liters = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal('0.01'))
    cost = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), required=False)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    oil_type_name = serializers.CharField(source='oil_type.name', read_only=True)

    class Meta:
        model = OilTopUp
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'oil_type', 'oil_type_name',
            'refill_date', 'odometer_at_refill', 'liters', 'cost',
            'performed_by', 'invoice_number', 'notes', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']
