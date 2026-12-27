from rest_framework import serializers
from .models import RentalShop, RentalContract, RentalPayment, RentalAlert
from django.utils import timezone

class RentalShopSerializer(serializers.ModelSerializer):
    active_contract = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = RentalShop
        fields = ['id', 'name', 'location', 'shop_number', 'area_sqm', 'description', 'status', 'status_display', 'active_contract', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_active_contract(self, obj):
        contract = obj.active_contract
        if contract:
            return {
                'id': contract.id,
                'tenant_name': contract.tenant_name,
                'rent_amount': str(contract.rent_amount),
                'end_date': contract.end_date,
                'days_remaining': contract.days_remaining
            }
        return None


class RentalPaymentSerializer(serializers.ModelSerializer):
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = RentalPayment
        fields = ['id', 'rental_contract', 'payment_date', 'amount', 'payment_method', 'payment_method_display',
                  'status', 'status_display', 'period_start', 'period_end',
                  'reference_number', 'notes', 'created_by', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate(self, attrs):
        contract = attrs.get('rental_contract')
        period_start = attrs.get('period_start')
        period_end = attrs.get('period_end')
        amount = attrs.get('amount')

        if period_start and period_end and period_start > period_end:
            raise serializers.ValidationError({'period_end': 'نهاية الفترة المدفوعة يجب أن تكون بعد بدايتها'})
        if contract and period_start and period_end:
            if period_start < contract.start_date or period_end > contract.end_date:
                raise serializers.ValidationError({'period_end': 'فترة الدفعة يجب أن تقع ضمن تاريخ عقد الإيجار'})
        if amount is not None and amount < 0:
            raise serializers.ValidationError({'amount': 'المبلغ المدفوع لا يمكن أن يكون سالبًا'})
        return attrs


class RentalAlertSerializer(serializers.ModelSerializer):
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    
    class Meta:
        model = RentalAlert
        fields = ['id', 'rental_contract', 'alert_type', 'alert_type_display', 'alert_date', 'is_read', 'message', 'created_at']
        read_only_fields = ['id', 'created_at']


class RentalContractSerializer(serializers.ModelSerializer):
    rental_shop_info = serializers.SerializerMethodField()
    rent_type_display = serializers.CharField(source='get_rent_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    days_remaining = serializers.SerializerMethodField()
    is_expiring_soon = serializers.SerializerMethodField()
    payments_info = RentalPaymentSerializer(source='payments', many=True, read_only=True)
    alerts = RentalAlertSerializer(many=True, read_only=True)
    
    class Meta:
        model = RentalContract
        fields = ['id', 'rental_shop', 'rental_shop_info', 'tenant_name', 'tenant_phone',
                  'tenant_id_number', 'tenant_address',
                  'start_date', 'end_date', 'rent_type', 'rent_type_display', 'rent_amount',
                  'deposit_amount', 'deposit_paid',
                  'status', 'status_display', 'is_active',
                  'days_remaining', 'is_expiring_soon',
                  'contract_notes', 'attachment',
                  'payments_info', 'alerts',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_rental_shop_info(self, obj):
        return {
            'id': obj.rental_shop.id,
            'name': obj.rental_shop.name,
            'location': obj.rental_shop.location,
            'shop_number': obj.rental_shop.shop_number
        }
    
    def get_days_remaining(self, obj):
        return obj.days_remaining
    
    def validate(self, attrs):
        start_date = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end_date = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        rent_amount = attrs.get('rent_amount', getattr(self.instance, 'rent_amount', None))

        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({'end_date': 'نهاية العقد يجب أن تكون بعد بدايته'})
        if rent_amount is not None and rent_amount < 0:
            raise serializers.ValidationError({'rent_amount': 'قيمة الإيجار لا يمكن أن تكون سالبة'})
        return attrs

    def get_is_expiring_soon(self, obj):
        return obj.is_expiring_soon
