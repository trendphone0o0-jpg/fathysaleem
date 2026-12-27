from rest_framework import serializers
from .models import TrafficViolation, TrafficDocument, DriverLedgerEntry, InsurancePolicy, Accident, InsuranceClaim

class TrafficViolationSerializer(serializers.ModelSerializer):
    vehicle_info = serializers.SerializerMethodField()
    driver_info = serializers.SerializerMethodField()
    violation_type_display = serializers.CharField(source='get_violation_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    responsibility_display = serializers.CharField(source='get_responsibility_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = TrafficViolation
        fields = ['id', 'violation_number', 'vehicle', 'vehicle_info', 'driver', 'driver_info', 'trailer', 'journey',
                  'violation_type', 'violation_type_display', 'violation_date', 'location',
              'amount', 'responsibility', 'responsibility_display', 'driver_amount', 'garage_amount',
                  'status', 'status_display', 'payment_date', 'payment_method',
                  'description', 'notes', 'created_by', 'created_by_name', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']
    
    def get_vehicle_info(self, obj):
        if obj.vehicle:
            return {
                'id': obj.vehicle.id,
                'plate_number': obj.vehicle.plate_number,
                'make': obj.vehicle.make,
                'model': obj.vehicle.model
            }
        return None

    def validate(self, attrs):
        responsibility = attrs.get('responsibility', 'driver')
        amount = attrs.get('amount')
        driver_amount = attrs.get('driver_amount', 0)
        garage_amount = attrs.get('garage_amount', 0)
        if responsibility == 'driver':
            driver_amount, garage_amount = amount, 0
        elif responsibility == 'garage':
            driver_amount, garage_amount = 0, amount
        elif responsibility == 'shared' and driver_amount + garage_amount != amount:
            raise serializers.ValidationError({'amount': 'مجموع حصة السائق والجراج يجب أن يساوي قيمة المخالفة'})
        attrs['driver_amount'] = driver_amount
        attrs['garage_amount'] = garage_amount
        if driver_amount and not attrs.get('driver'):
            raise serializers.ValidationError({'driver': 'السائق مطلوب عند تحميل جزء من المخالفة عليه'})
        return attrs
    
    def get_driver_info(self, obj):
        if obj.driver:
            return {
                'id': obj.driver.id,
                'name': obj.driver.user.get_full_name(),
                'license_number': obj.driver.license_number if hasattr(obj.driver, 'license_number') else None
            }
        return None


class TrafficDocumentSerializer(serializers.ModelSerializer):
    vehicle_info = serializers.SerializerMethodField()
    driver_info = serializers.SerializerMethodField()
    document_type_display = serializers.CharField(source='get_document_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    days_until_expiry = serializers.SerializerMethodField()
    
    class Meta:
        model = TrafficDocument
        fields = ['id', 'document_type', 'document_type_display', 'document_number',
                  'vehicle', 'vehicle_info', 'driver', 'driver_info',
                  'issue_date', 'expiry_date', 'days_until_expiry', 'status', 'status_display',
                  'issuing_authority', 'location', 'attachment', 'notes',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']
    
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
    
    def get_days_until_expiry(self, obj):
        return obj.days_until_expiry()


class DriverLedgerEntrySerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source='driver.user.get_full_name', read_only=True)
    violation_number = serializers.CharField(source='violation.violation_number', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = DriverLedgerEntry
        fields = ['id', 'driver', 'driver_name', 'violation', 'violation_number', 'amount',
                  'description', 'status', 'status_display', 'created_by', 'settled_at',
                  'notes', 'created_at']
        read_only_fields = ['id', 'created_by', 'settled_at', 'created_at']


class InsurancePolicySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    policy_type_display = serializers.CharField(source='get_policy_type_display', read_only=True)

    class Meta:
        model = InsurancePolicy
        fields = ['id', 'policy_number', 'insurer', 'vehicle', 'trailer', 'policy_type',
                  'policy_type_display', 'start_date', 'end_date', 'premium', 'status',
                  'status_display', 'attachment', 'notes', 'created_by', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']

    def validate(self, attrs):
        if not attrs.get('vehicle') and not attrs.get('trailer'):
            raise serializers.ValidationError('يجب ربط وثيقة التأمين بسيارة أو مقطورة')
        return attrs


class AccidentSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Accident
        fields = ['id', 'accident_number', 'vehicle', 'trailer', 'driver', 'journey',
                  'insurance_policy', 'maintenance_order', 'accident_date', 'location',
                  'description', 'estimated_damage', 'status', 'status_display',
                  'attachment', 'created_by', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']


class InsuranceClaimSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = InsuranceClaim
        fields = ['id', 'claim_number', 'accident', 'insurance_policy', 'claimed_amount',
                  'approved_amount', 'status', 'status_display', 'submitted_at',
                  'settled_at', 'notes', 'created_by', 'created_at']
        read_only_fields = ['id', 'created_by', 'submitted_at', 'settled_at', 'created_at']
