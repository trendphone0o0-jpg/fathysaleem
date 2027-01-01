import datetime
from decimal import Decimal

from rest_framework import serializers
from django.utils import timezone
from django.db import transaction, models
from django.db.models import Sum
from .models import (
    Journey, Leg, TripCard, Advance, Expense, FuelStation, FuelTransaction,
    FuelStationPayment, FuelStationPaymentAllocation, JourneySettlement,
)
from .fuel_accounting import allocate_payment_fifo, apply_station_credit_to_transaction
from apps.authentication.serializers import UserSerializer
from apps.authentication.models import User, DriverProfile
from apps.vehicles.serializers import VehicleSerializer
from apps.branches.serializers import BranchSerializer
from apps.vehicles.models import Vehicle, Trailer
from apps.branches.models import Branch
from apps.companies.models import Company, Route

class LegSerializer(serializers.ModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all(),
        required=True,
        allow_null=False,
    )
    expenses = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        read_only=True,
    )
    scale_expenses = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        read_only=True,
    )
    expenses_recorded = serializers.BooleanField(read_only=True)
    company_name = serializers.CharField(source='company.name', read_only=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    route_info = serializers.SerializerMethodField()
    duration_hours = serializers.FloatField(read_only=True)
    accounting_month = serializers.IntegerField(read_only=True)
    accounting_year = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Leg
        fields = ['id', 'journey', 'sequence_number', 'leg_date', 'start_date', 'end_date',
                 'from_location', 'to_location', 'cargo_type', 'salary_type', 'loading_location', 'trip_type', 'company', 'company_name',
                 'route', 'branch', 'branch_name', 'route_info', 'distance_km', 'salary', 'nollon', 'advance_amount',
                 'expenses', 'scale_expenses', 'expenses_recorded', 'fuel_liters', 'fuel_cost',
                 'duration_hours', 'accounting_month', 'accounting_year', 'created_at']
        read_only_fields = ['id', 'created_at', 'journey', 'sequence_number', 'duration_hours', 'scale_expenses',
                           'accounting_month', 'accounting_year']

    def validate(self, attrs):
        trip_type = attrs.get('trip_type')
        if trip_type == 'company':
            if not attrs.get('company'):
                raise serializers.ValidationError({'company': 'الشركة مطلوبة للرحلة التجارية'})
            if not attrs.get('route'):
                raise serializers.ValidationError({'route': 'الخط مطلوب للرحلة التجارية'})
            if attrs['route'].company_id != attrs['company'].id:
                raise serializers.ValidationError({'route': 'خط السير لا يتبع الشركة المختارة'})
            attrs['cargo_type'] = ''
            attrs['loading_location'] = ''
        elif trip_type == 'private':
            attrs['loading_location'] = (attrs.get('loading_location') or '').strip()
        else:
            attrs['company'] = None
            attrs['route'] = None
        return attrs

    def create(self, validated_data):
        """Ensure route-derived fields are populated from the Route when not provided."""
        route = validated_data.get('route', None)
        trip_type = validated_data.get('trip_type', 'company')
        if trip_type == 'private':
            validated_data['company'] = None
            validated_data['route'] = None
        elif route:
            if not validated_data.get('from_location'):
                validated_data['from_location'] = route.from_location
            if not validated_data.get('to_location'):
                validated_data['to_location'] = route.to_location
            if not validated_data.get('distance_km'):
                validated_data['distance_km'] = route.distance_km
            if not validated_data.get('salary'):
                validated_data['salary'] = route.fixed_salary
            if not validated_data.get('nollon'):
                validated_data['nollon'] = route.nollon

        if validated_data.get('journey') and validated_data['journey'].legs.exists():
            validated_data['nollon'] = 0
            validated_data['expenses'] = 0
        return super().create(validated_data)

    def update(self, instance, validated_data):
        """Prevent editing of route-derived fields for sub-journeys (sequence_number > 1).

        Fields locked: from_location, to_location, distance_km, route, salary, nollon
        """
        immutable_fields = {'from_location', 'to_location', 'distance_km', 'route', 'salary', 'nollon'}
        # Consider a leg a sub-journey when sequence_number > 1
        if getattr(instance, 'sequence_number', 0) and instance.sequence_number > 1:
            intersect = immutable_fields.intersection(validated_data.keys())
            if intersect:
                raise serializers.ValidationError({f: 'هذا الحقل مولّد تلقائياً ولا يمكن تعديله لرحلات فرعية' for f in intersect})

        return super().update(instance, validated_data)
    
    def get_route_info(self, obj):
        if obj.route:
            return {
                'id': obj.route.id,
                'from_location': obj.route.from_location,
                'to_location': obj.route.to_location,
                'distance_km': obj.route.distance_km,
                'fixed_salary': obj.route.fixed_salary,
                'salary_per_ton': obj.route.salary_per_ton,
                'salary_24_pallet': obj.route.salary_24_pallet,
                'salary_26_pallet': obj.route.salary_26_pallet,
                'salary_28_pallet': obj.route.salary_28_pallet,
                'nollon': obj.route.nollon
            }
        return None

class TripCardSerializer(serializers.ModelSerializer):
    journey_number = serializers.CharField(source='journey.journey_number', read_only=True)
    printed_by_name = serializers.CharField(source='printed_by.username', read_only=True)
    returned_by_name = serializers.CharField(source='returned_by.username', read_only=True)
    
    class Meta:
        model = TripCard
        fields = ['id', 'journey', 'journey_number', 'printed_at', 'returned_at',
                 'printed_by', 'printed_by_name', 'returned_by', 'returned_by_name',
                 'driver_notes', 'staff_notes', 'is_printed', 'is_returned']
        read_only_fields = ['id', 'printed_at', 'returned_at']


class FuelTransactionSerializer(serializers.ModelSerializer):
    total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
    )

    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    journey_number = serializers.CharField(source='journey.journey_number', read_only=True)
    driver_name = serializers.CharField(source='journey.driver.username', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    funding_source_display = serializers.CharField(source='get_funding_source_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    amount_due = serializers.ReadOnlyField()
    amount_paid_total = serializers.ReadOnlyField()
    payment_status = serializers.ReadOnlyField()

    class Meta:
        model = FuelTransaction
        fields = [
            'id', 'journey', 'journey_number', 'driver_name', 'leg', 'vehicle',
            'vehicle_plate', 'station', 'station_name', 'liters', 'price_per_liter',
            'total', 'amount_paid_at_purchase', 'amount_paid_total', 'amount_due',
            'payment_status', 'payment_method', 'payment_method_display',
            'funding_source', 'funding_source_display', 'payment_date',
            'invoice_number', 'notes', 'created_by', 'created_by_name', 'created_at',
        ]
        read_only_fields = ['id', 'vehicle', 'created_by', 'created_at']
        extra_kwargs = {
            'journey': {'required': False},
        }

    def validate(self, attrs):
        journey = self.context.get('journey') or (
            self.instance.journey if self.instance else attrs.get('journey')
        )
        leg = attrs.get('leg')
        station = attrs.get('station')
        if journey and leg and leg.journey_id != journey.id:
            raise serializers.ValidationError({'leg': 'الرحلة الفرعية لا تنتمي إلى الجولة المحددة'})
        if station and not station.is_active:
            raise serializers.ValidationError({'station': 'محطة الوقود المحددة غير نشطة'})
        if attrs.get('liters', 0) <= 0:
            raise serializers.ValidationError({'liters': 'يجب أن تكون كمية السولار أكبر من صفر'})
        total = attrs.get('total')
        if total is not None:
            if total <= 0:
                raise serializers.ValidationError({'total': 'يجب أن تكون التكلفة الإجمالية أكبر من صفر'})
            attrs['price_per_liter'] = (
                total / attrs['liters']
            ).quantize(Decimal('0.01'))
        elif attrs.get('price_per_liter', 0) <= 0:
            raise serializers.ValidationError({'price_per_liter': 'أدخل التكلفة الإجمالية أو سعر اللتر'})
        else:
            attrs['total'] = attrs['liters'] * attrs['price_per_liter']

        payment_method = attrs.get(
            'payment_method',
            self.instance.payment_method if self.instance else 'cash',
        )
        amount_paid = attrs.get('amount_paid_at_purchase')
        if amount_paid is None:
            amount_paid = Decimal('0') if payment_method == 'credit' else attrs['total']
        if amount_paid < 0 or amount_paid > attrs['total']:
            raise serializers.ValidationError({
                'amount_paid_at_purchase': 'يجب أن يكون المدفوع بين صفر وإجمالي الفاتورة'
            })
        if payment_method == 'credit' and amount_paid > 0:
            raise serializers.ValidationError({
                'payment_method': 'حدد نقدي أو تحويل عند دفع جزء من الفاتورة'
            })
        if payment_method != 'credit' and amount_paid == 0:
            raise serializers.ValidationError({
                'payment_method': 'اختر آجلًا إذا لم يُدفع مبلغ عند الشراء'
            })
        attrs['amount_paid_at_purchase'] = amount_paid
        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            journey = self.context['journey']
            validated_data['journey'] = journey
            validated_data['vehicle'] = journey.vehicle
            validated_data['created_by'] = self.context['request'].user
            station_name = validated_data.get('station_name', '').strip()
            station = validated_data.get('station')
            if station:
                station = FuelStation.objects.select_for_update().get(pk=station.pk)
                validated_data['station_name'] = station.name
            elif station_name:
                station = FuelStation.objects.filter(name__iexact=station_name).first()
                if station is None:
                    station = FuelStation.objects.create(
                        name=station_name,
                        station_type='roadside',
                    )
                else:
                    station = FuelStation.objects.select_for_update().get(pk=station.pk)
                validated_data['station'] = station
                validated_data['station_name'] = station.name
            fuel_transaction = super().create(validated_data)
            apply_station_credit_to_transaction(fuel_transaction)
            return fuel_transaction


class FuelStationSerializer(serializers.ModelSerializer):
    total_purchases = serializers.SerializerMethodField()
    total_liters = serializers.SerializerMethodField()
    direct_payments = serializers.SerializerMethodField()
    account_payments = serializers.SerializerMethodField()
    total_paid = serializers.SerializerMethodField()
    outstanding_balance = serializers.SerializerMethodField()
    credit_balance = serializers.SerializerMethodField()
    account_balance = serializers.SerializerMethodField()
    station_type_display = serializers.CharField(source='get_station_type_display', read_only=True)

    class Meta:
        model = FuelStation
        fields = [
            'id', 'name', 'station_type', 'station_type_display', 'is_active',
            'total_purchases', 'total_liters',
            'direct_payments', 'account_payments', 'total_paid',
            'outstanding_balance', 'credit_balance', 'account_balance', 'created_at',
        ]
        read_only_fields = [
            'id', 'station_type_display', 'total_purchases', 'total_liters',
            'direct_payments', 'account_payments', 'total_paid',
            'outstanding_balance', 'credit_balance', 'account_balance', 'created_at',
        ]

    @staticmethod
    def _transactions(obj):
        return obj.fuel_transactions.prefetch_related('payment_allocations').all()

    @staticmethod
    def _account_payments(obj):
        return sum((payment.amount for payment in obj.payments.all()), Decimal('0'))

    def get_total_purchases(self, obj):
        return sum((item.total for item in self._transactions(obj)), Decimal('0'))

    def get_total_liters(self, obj):
        return sum((item.liters for item in self._transactions(obj)), Decimal('0'))

    def get_direct_payments(self, obj):
        return sum((item.amount_paid_at_purchase for item in self._transactions(obj)), Decimal('0'))

    def get_account_payments(self, obj):
        return self._account_payments(obj)

    def get_total_paid(self, obj):
        return self.get_direct_payments(obj) + self._account_payments(obj)

    def get_outstanding_balance(self, obj):
        return sum((item.amount_due for item in self._transactions(obj)), Decimal('0'))

    def get_credit_balance(self, obj):
        allocated = FuelStationPaymentAllocation.objects.filter(
            payment__station=obj,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        return max(Decimal('0'), self._account_payments(obj) - allocated)

    def get_account_balance(self, obj):
        return self.get_outstanding_balance(obj) - self.get_credit_balance(obj)

    def update(self, instance, validated_data):
        old_name = instance.name
        instance = super().update(instance, validated_data)
        if old_name != instance.name:
            instance.fuel_transactions.filter(station_name=old_name).update(
                station_name=instance.name,
            )
        return instance


class FuelStationPaymentSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.01'),
    )
    station_name = serializers.CharField(source='station.name', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    allocated_amount = serializers.SerializerMethodField()
    unallocated_amount = serializers.SerializerMethodField()

    class Meta:
        model = FuelStationPayment
        fields = [
            'id', 'station', 'station_name', 'amount', 'payment_date',
            'payment_method', 'payment_method_display', 'reference_number',
            'notes', 'allocated_amount', 'unallocated_amount',
            'created_by', 'created_by_name', 'created_at',
        ]
        read_only_fields = ['id', 'allocated_amount', 'unallocated_amount', 'created_by', 'created_at']

    def get_allocated_amount(self, obj):
        return obj.allocations.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    def get_unallocated_amount(self, obj):
        return max(Decimal('0'), obj.amount - self.get_allocated_amount(obj))

    def create(self, validated_data):
        with transaction.atomic():
            station = FuelStation.objects.select_for_update().get(pk=validated_data['station'].pk)
            validated_data['station'] = station
            validated_data['created_by'] = self.context['request'].user
            payment = super().create(validated_data)
            allocate_payment_fifo(payment)
            return payment


class JourneySettlementSerializer(serializers.ModelSerializer):
    journey_number = serializers.CharField(source='journey.journey_number', read_only=True)
    driver_name = serializers.CharField(source='journey.driver.username', read_only=True)
    driver_result = serializers.CharField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = JourneySettlement
        fields = ['id', 'journey', 'journey_number', 'driver_name', 'driver_salary',
                  'night_allowance', 'custody_issued', 'approved_expenses',
                  'custody_remaining', 'advances', 'fuel_cost', 'driver_due',
                  'driver_debit', 'driver_result', 'status', 'status_display',
                  'approved_by', 'approved_at', 'notes', 'created_at', 'updated_at']
        read_only_fields = [field for field in fields if field not in ['notes']]

class AdvanceSerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source='driver.username', read_only=True)
    given_by_name = serializers.CharField(source='given_by.username', read_only=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True, allow_null=True)
    request_status_display = serializers.CharField(source='get_request_status_display', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.username', read_only=True, allow_null=True)
    
    class Meta:
        model = Advance
        fields = ['id', 'journey', 'driver', 'driver_name', 'branch', 'branch_name', 'amount', 'reason',
                 'request_status', 'request_status_display', 'is_deducted', 'given_at', 'given_by', 'given_by_name',
                 'reviewed_by', 'reviewed_by_name', 'reviewed_at']
        read_only_fields = ['id', 'given_at', 'given_by', 'request_status', 'reviewed_by', 'reviewed_at']
        extra_kwargs = {
            'journey': {'required': False, 'allow_null': True},
            'driver': {'required': False, 'allow_null': True},
            'branch': {'required': False, 'allow_null': True},
        }

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError('يجب أن يكون مبلغ السلفة أكبر من صفر')
        return value

class ExpenseSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = Expense
        fields = ['id', 'leg', 'amount', 'description', 'receipt_number',
                 'created_at', 'created_by', 'created_by_name']
        read_only_fields = ['id', 'created_at']

class JourneySerializer(serializers.ModelSerializer):
    assistant_driver_name = serializers.CharField(source='assistant_driver.username', read_only=True)
    driver_name = serializers.SerializerMethodField()
    vehicle_info = VehicleSerializer(source='vehicle', read_only=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    legs = LegSerializer(many=True, read_only=True)
    trip_card = TripCardSerializer(source='tripcard', read_only=True)
    advances = AdvanceSerializer(many=True, read_only=True)
    nights_count = serializers.ReadOnlyField()
    night_allowance_rate = serializers.ReadOnlyField()
    night_allowance_total = serializers.ReadOnlyField()
    total_salaries = serializers.ReadOnlyField()
    total_nollon = serializers.ReadOnlyField()
    total_expenses = serializers.ReadOnlyField()
    final_expenses = serializers.ReadOnlyField()
    total_advances = serializers.ReadOnlyField()
    total_custody = serializers.ReadOnlyField()
    total_advance_remaining = serializers.ReadOnlyField()
    custody_refund = serializers.ReadOnlyField()
    calculated_final_salary = serializers.SerializerMethodField()
    fuel_transactions = FuelTransactionSerializer(many=True, read_only=True)
    
    class Meta:
        model = Journey
        fields = ['id', 'journey_number', 'driver', 'driver_name', 'vehicle', 'vehicle_info',
                 'branch', 'branch_name', 'start_date', 'end_date', 'status',
                 'total_distance', 'total_fuel_cost', 'final_salary', 'final_expenses', 'night_allowance_rate',
                 'created_by', 'created_by_name', 'created_at', 'updated_at',
                 'assistant_driver', 'assistant_driver_name', 'trailer',
                 'legs', 'trip_card', 'advances', 'nights_count', 'night_allowance_total',
                 'total_salaries', 'total_nollon', 'total_expenses', 'total_advances',
                 'total_custody', 'total_advance_remaining', 'custody_refund', 'calculated_final_salary',
                 'fuel_transactions']
        read_only_fields = ['id', 'journey_number', 'created_at', 'updated_at']
    
    def get_calculated_final_salary(self, obj):
        return obj.final_salary if obj.final_salary is not None else obj.calculate_final_salary()

    def get_driver_name(self, obj):
        return obj.driver.get_full_name() or obj.driver.username

class CreateJourneySerializer(serializers.ModelSerializer):
    company = serializers.IntegerField(required=False, allow_null=True)
    route = serializers.IntegerField(required=False, allow_null=True)
    trailer = serializers.IntegerField(required=False, allow_null=True)
    assistant_driver = serializers.IntegerField(required=False, allow_null=True)
    advance = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    driver = serializers.IntegerField()
    vehicle = serializers.IntegerField()
    branch = serializers.IntegerField()
    trip_type = serializers.CharField(default='company')
    nollon = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    fuel_liters = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    fuel_cost = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    from_location = serializers.CharField(required=False, allow_blank=True)
    to_location = serializers.CharField(required=False, allow_blank=True)
    cargo_type = serializers.ChoiceField(
        choices=Leg.CARGO_TYPE_CHOICES,
        required=False,
        allow_blank=True,
    )
    loading_location = serializers.CharField(required=False, allow_blank=True)
    distance_km = serializers.IntegerField(required=False, allow_null=True)
    salary = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    salary_type = serializers.ChoiceField(choices=Leg.SALARY_TYPE_CHOICES, required=False, default='ton')
    start_date = serializers.DateField(required=False, allow_null=True)
    
    class Meta:
        model = Journey
        fields = ['driver', 'vehicle', 'branch', 'company', 'route', 'trailer', 'assistant_driver', 'advance',
                 'trip_type', 'nollon', 'fuel_liters', 'fuel_cost', 'from_location', 'to_location',
                 'cargo_type', 'salary_type', 'loading_location', 'distance_km', 'salary', 'start_date']
    
    def create(self, validated_data):
        # Extract all integer fields
        driver_id = validated_data.pop('driver')
        assistant_driver_id = validated_data.pop('assistant_driver', None)
        vehicle_id = validated_data.pop('vehicle')
        branch_id = validated_data.pop('branch')
        company_id = validated_data.pop('company', None)
        route_id = validated_data.pop('route', None)
        trailer_id = validated_data.pop('trailer', None)
        advance_amount = validated_data.pop('advance', None)
        
        # Extract leg-specific fields
        trip_type = validated_data.pop('trip_type', 'company')
        nollon = validated_data.pop('nollon', 0)
        fuel_liters = validated_data.pop('fuel_liters', 0)
        fuel_cost = validated_data.pop('fuel_cost', 0)
        from_location = validated_data.pop('from_location', '')
        to_location = validated_data.pop('to_location', '')
        cargo_type = validated_data.pop('cargo_type', '')
        loading_location = validated_data.pop('loading_location', '')
        distance_km = validated_data.pop('distance_km', 0)
        salary = validated_data.pop('salary', 0)
        salary_type = validated_data.pop('salary_type', 'ton')
        start_date = validated_data.pop('start_date', None)
        
        if trip_type == 'company':
            if not company_id or not route_id:
                raise serializers.ValidationError({'company': 'الشركة مطلوبة للرحلة التجارية'})
            if not route_id:
                raise serializers.ValidationError({'route': 'الخط مطلوب للرحلة التجارية'})
        elif trip_type == 'private':
            missing_fields = []
            if not from_location:
                missing_fields.append('from_location')
            if not to_location:
                missing_fields.append('to_location')
            if not distance_km:
                missing_fields.append('distance_km')
            if salary is None:
                missing_fields.append('salary')
            if missing_fields:
                raise serializers.ValidationError({
                    field: 'هذا الحقل مطلوب للرحلة الخاصة' for field in missing_fields
                })

        # Get related objects
        driver_user = User.objects.get(pk=driver_id)
        vehicle = Vehicle.objects.get(pk=vehicle_id)
        branch = Branch.objects.get(pk=branch_id)
        company = Company.objects.get(pk=company_id) if company_id else None
        route = Route.objects.get(pk=route_id) if route_id else None
        
        # Check driver availability (via DriverProfile)
        try:
            driver_profile = DriverProfile.objects.get(user=driver_user)
            if not driver_profile.is_available:
                raise serializers.ValidationError('السائق غير متاح حالياً (إجازة، مريض أو في رحلة بالفعل)')
            if Journey.objects.filter(driver=driver_user, status='on_way').exists():
                raise serializers.ValidationError('السائق لديه رحلة نشطة بالفعل')
        except DriverProfile.DoesNotExist:
            raise serializers.ValidationError('ملف السائق غير موجود')
        
        # Check vehicle availability
        if not vehicle.is_available:
            raise serializers.ValidationError({
                'vehicle': 'المركبة محظورة من بدء الرحلات حالياً؛ لا يمكن الرحلة للمركبة في الصيانة أو خارج الخدمة أو في رحلة نشطة'
            })
        
        # Generate journey number
        with transaction.atomic():
            # Find the last properly formatted journey
            last_journey = None
            max_number = 0
            
            for j in Journey.objects.all().order_by('-id')[:100]:  # Check last 100 journeys
                try:
                    parts = j.journey_number.split('-')
                    if len(parts) == 2 and parts[0].startswith('J'):
                        num_str = parts[0][1:]  # Remove 'J' prefix
                        if num_str.isdigit():
                            num = int(num_str)
                            if num > max_number:
                                max_number = num
                                last_journey = j
                except:
                    pass  # Skip malformed journey numbers
            
            if max_number > 0:
                new_number = f"J{max_number + 1:03d}-{timezone.now().year}"
            else:
                new_number = f"J001-{timezone.now().year}"
            
            # Create journey
            journey = Journey.objects.create(
                journey_number=new_number,
                driver=driver_user,
                assistant_driver=User.objects.get(pk=assistant_driver_id) if assistant_driver_id else None,
                vehicle=vehicle,
                branch=branch,
                trailer=Trailer.objects.get(pk=trailer_id) if trailer_id else None,
                start_date=timezone.make_aware(datetime.datetime.combine(start_date, datetime.time.min)) if start_date else timezone.now(),
                status='on_way',
                created_by=self.context['request'].user
            )
            
            # Create trip card
            TripCard.objects.create(journey=journey)
            
            # Use provided values if available, otherwise use route defaults
            from_loc = from_location or (route.from_location if route else '')
            to_loc = to_location or (route.to_location if route else '')
            dist = distance_km or (route.distance_km if route else 0)
            if route and salary is None:
                salary_map = {
                    'ton': route.salary_per_ton,
                    'pallet_24': route.salary_24_pallet,
                    'pallet_26': route.salary_26_pallet,
                    'pallet_28': route.salary_28_pallet,
                }
                sal = salary_map.get(salary_type, route.salary_per_ton)
            else:
                sal = salary if salary is not None else 0
            
            # Create first leg
            Leg.objects.create(
                journey=journey,
                sequence_number=1,
                leg_date=start_date or journey.start_date.date(),
                start_date=journey.start_date,
                from_location=from_loc,
                to_location=to_loc,
                trip_type=trip_type,
                cargo_type=cargo_type if trip_type == 'private' else '',
                salary_type=salary_type,
                loading_location=loading_location.strip() if trip_type == 'private' else '',
                company=company if trip_type == 'company' else None,
                route=route if trip_type == 'company' else None,
                distance_km=dist,
                salary=sal,
                nollon=nollon or 0,
                advance_amount=advance_amount or 0,
                branch=branch,
                fuel_liters=fuel_liters or 0,
                fuel_cost=fuel_cost or 0,
            )

            if advance_amount and advance_amount > 0:
                from apps.branches.services import adjust_leg_custody
                adjust_leg_custody(
                    leg=journey.legs.get(sequence_number=1),
                    actor=self.context['request'].user,
                )

            # Recalculate cached totals on the journey
            try:
                journey.recalculate_totals()
            except Exception:
                pass
            
            return journey

class JourneyTotalsSerializer(serializers.Serializer):
    """Serializer for journey totals and summary"""
    journey_number = serializers.CharField()
    driver_name = serializers.CharField()
    vehicle_plate = serializers.CharField()
    status = serializers.CharField()
    start_date = serializers.DateTimeField()
    end_date = serializers.DateTimeField(allow_null=True)
    
    # Totals
    total_distance = serializers.IntegerField()
    total_salaries = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_expenses = serializers.DecimalField(max_digits=10, decimal_places=2)
    final_expenses = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    total_fuel_cost = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_nollon = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_advances = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_custody = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_advance_remaining = serializers.DecimalField(max_digits=10, decimal_places=2)
    
    # Driver compensation
    nights_count = serializers.IntegerField()
    night_allowance_rate = serializers.DecimalField(max_digits=8, decimal_places=2)
    night_allowance_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    
    # Final calculation
    calculated_final_salary = serializers.DecimalField(max_digits=10, decimal_places=2)
    
    # Legs details
    legs = LegSerializer(many=True)


class EndJourneySerializer(serializers.ModelSerializer):
    driver_status = serializers.ChoiceField(choices=[
        ('available', 'متاح'),
        ('leave', 'إجازة'),
        ('sick_leave', 'إجازة مرضية'),
    ])
    vehicle_status = serializers.ChoiceField(choices=[
        ('in_garage', 'في الجراج'),
        ('maintenance', 'في الصيانة'),
        ('in_maintenance', 'في الصيانة - قيمة قديمة'),
    ])
    maintenance_notes = serializers.CharField(required=False, allow_blank=True)
    defect_type = serializers.CharField(required=False, allow_blank=True)
    leave_end_date = serializers.DateField(required=False, allow_null=True)
    close_date = serializers.DateField(required=True)
    class Meta:
        model = Journey
        fields = ['driver_status', 'vehicle_status',
                 'maintenance_notes', 'defect_type', 'leave_end_date', 'close_date']
    
    def validate(self, data):
        """التحقق من أن maintenance_notes و defect_type إجباري عند اختيار الصيانة"""
        vehicle_status = data.get('vehicle_status')
        maintenance_notes = str(data.get('maintenance_notes', '')).strip()
        defect_type = str(data.get('defect_type', '')).strip()
        
        if vehicle_status == 'in_maintenance':
            if not maintenance_notes or maintenance_notes == 'None':
                raise serializers.ValidationError({
                    'maintenance_notes': 'وصف الصيانة (maintenance_notes) إجباري عند اختيار الصيانة'
                })
            if not defect_type or defect_type == 'None':
                raise serializers.ValidationError({
                    'defect_type': 'نوع العطل (defect_type) إجباري عند اختيار الصيانة'
                })
        
        return data
