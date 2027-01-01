import datetime
import re

from rest_framework import serializers
from django.contrib.auth import authenticate
from django.db.models import Q
from django.utils.crypto import get_random_string
from django.utils import timezone
from django.db import transaction
from .models import User, DriverProfile, DriverAccounting, PhoneNumber
from .models import WorkerProfile, EmployeeProfile, BranchManagerProfile, UserStatusHistory

class PhoneNumberSerializer(serializers.ModelSerializer):
    phone_type_display = serializers.CharField(source='get_phone_type_display', read_only=True)
    
    class Meta:
        model = PhoneNumber
        fields = ['id', 'phone_number', 'phone_type', 'phone_type_display', 'is_primary', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']

class UserSerializer(serializers.ModelSerializer):
    phone_numbers = PhoneNumberSerializer(many=True, read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'role', 'role_display', 
                  'phone', 'national_id', 'phone_numbers', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at', 'phone_numbers']

class DriverProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    email = serializers.EmailField(write_only=True, required=False, allow_blank=True, allow_null=True)
    phone_numbers = serializers.JSONField(write_only=True, required=False)
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True, allow_null=True)
    national_id = serializers.CharField(write_only=True, required=False, allow_blank=True, allow_null=True)
    
    class Meta:
        model = DriverProfile
        fields = ['id', 'user', 'user_id', 'image', 'license_number', 'license_expiry', 
                 'license_image', 'national_id_image', 'status', 'hire_date', 'base_salary',
                 'first_name', 'last_name', 'email', 'phone', 'phone_numbers', 'national_id']
        read_only_fields = ['id']

    def validate(self, attrs):
        national_id = attrs.get('national_id')
        if national_id:
            if not re.fullmatch(r'[0-9]{14}', national_id):
                raise serializers.ValidationError({'national_id': 'يجب أن يتكون الرقم القومي من 14 رقمًا صحيحًا'})
            user = getattr(self.instance, 'user', None)
            existing_ids = User.objects.filter(national_id=national_id)
            if user:
                existing_ids = existing_ids.exclude(pk=user.pk)
            if existing_ids.exists():
                raise serializers.ValidationError({'national_id': 'هذا الرقم القومي مسجل بالفعل'})

        phone = attrs.get('phone')
        if phone and not re.fullmatch(r'[0-9]{11}', phone):
            raise serializers.ValidationError({'phone': 'يجب أن يكون الهاتف 11 رقمًا صحيحًا'})

        phone_numbers = attrs.get('phone_numbers')
        if phone_numbers is not None:
            if not isinstance(phone_numbers, list):
                raise serializers.ValidationError({'phone_numbers': 'أدخل أرقام الهاتف في قائمة'})
            if any(not isinstance(number, str) or not re.fullmatch(r'[0-9]{11}', number) for number in phone_numbers):
                raise serializers.ValidationError({'phone_numbers': 'يجب أن يتكون كل هاتف من 11 رقمًا صحيحًا'})
            if len(phone_numbers) != len(set(phone_numbers)):
                raise serializers.ValidationError({'phone_numbers': 'لا يمكن تكرار رقم الهاتف'})
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        user_fields = ('first_name', 'last_name', 'email', 'phone', 'national_id')
        user_updates = {field: validated_data.pop(field) for field in user_fields if field in validated_data}
        phone_numbers = validated_data.pop('phone_numbers', None)
        user = instance.user

        for field, value in user_updates.items():
            setattr(user, field, value)
        if phone_numbers is not None:
            user.phone = phone_numbers[0] if phone_numbers else None
        user.save()

        if phone_numbers is not None:
            PhoneNumber.objects.filter(user=user).delete()
            PhoneNumber.objects.bulk_create([
                PhoneNumber(user=user, phone_number=number, is_primary=index == 0)
                for index, number in enumerate(phone_numbers)
            ])
        elif 'phone' in user_updates:
            PhoneNumber.objects.filter(user=user, is_primary=True).delete()
            if user.phone:
                PhoneNumber.objects.create(user=user, phone_number=user.phone, is_primary=True)

        return super().update(instance, validated_data)

class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()
    
    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')
        
        if username and password:
            user = authenticate(username=username, password=password)
            if not user:
                raise serializers.ValidationError('بيانات الدخول غير صحيحة')
            if not user.is_active:
                raise serializers.ValidationError('الحساب غير نشط')
            attrs['user'] = user
            return attrs
        else:
            raise serializers.ValidationError('يجب إدخال اسم المستخدم وكلمة المرور')

class CreateUserSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    password_confirm = serializers.CharField(write_only=True, required=False, allow_blank=True)
    first_name = serializers.CharField(required=True, allow_blank=False)
    last_name = serializers.CharField(required=True, allow_blank=False)
    # Driver-specific fields (optional)
    license_number = serializers.CharField(write_only=True, required=False, allow_blank=True)
    license_expiry = serializers.DateField(write_only=True, required=False, allow_null=True)
    hire_date = serializers.DateField(write_only=True, required=False, allow_null=True)
    base_salary = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    image = serializers.ImageField(write_only=True, required=False, allow_null=True)
    license_image = serializers.ImageField(write_only=True, required=False, allow_null=True)
    national_id_image = serializers.ImageField(write_only=True, required=False, allow_null=True)
    phone = serializers.CharField(required=False, allow_blank=True)
    national_id = serializers.CharField(required=False, allow_blank=True)
    phone_numbers = serializers.JSONField(required=False, write_only=True)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'role', 
                  'phone', 'national_id', 'password', 'password_confirm',
                  'license_number', 'license_expiry', 'hire_date', 'base_salary', 'image',
                  'license_image', 'national_id_image', 'phone_numbers']
    
    def validate(self, attrs):
        password = attrs.get('password', '')
        password_confirm = attrs.get('password_confirm', '')

        if password or password_confirm:
            if not password or not password_confirm:
                raise serializers.ValidationError({'password': 'يجب إدخال كلمة المرور وتأكيدها معًا'})
            if password != password_confirm:
                raise serializers.ValidationError('كلمة المرور وتأكيد كلمة المرور غير متطابقين')
        
        # Validate phone format if provided
        if attrs.get('phone') and not re.fullmatch(r'[0-9]{11}', attrs['phone']):
            raise serializers.ValidationError({'phone': 'يجب أن يكون الهاتف 11 رقمًا صحيحًا'})
        
        national_id = attrs.get('national_id')
        if national_id and not re.fullmatch(r'[0-9]{14}', national_id):
            raise serializers.ValidationError({'national_id': 'يجب أن يتكون الرقم القومي من 14 رقمًا صحيحًا'})

        phone_numbers = attrs.get('phone_numbers')
        if phone_numbers is not None:
            if not isinstance(phone_numbers, list):
                raise serializers.ValidationError({'phone_numbers': 'أدخل أرقام الهاتف في قائمة'})
            if any(not isinstance(number, str) or not re.fullmatch(r'[0-9]{11}', number) for number in phone_numbers):
                raise serializers.ValidationError({'phone_numbers': 'يجب أن يتكون كل هاتف من 11 رقمًا صحيحًا'})
            if len(phone_numbers) != len(set(phone_numbers)):
                raise serializers.ValidationError({'phone_numbers': 'لا يمكن تكرار رقم الهاتف'})
            if attrs.get('phone') and phone_numbers and attrs['phone'] != phone_numbers[0]:
                raise serializers.ValidationError({'phone_numbers': 'يجب أن يكون الهاتف الأساسي أول رقم في القائمة'})
        
        # If role is driver, validate driver fields
        if attrs.get('role') == 'driver':
            if not attrs.get('license_number'):
                raise serializers.ValidationError({'license_number': 'رقم الرخصة مطلوب للسائق'})
            if not attrs.get('license_expiry'):
                raise serializers.ValidationError({'license_expiry': 'تاريخ انتهاء الرخصة مطلوب للسائق'})
            if not attrs.get('hire_date'):
                raise serializers.ValidationError({'hire_date': 'تاريخ التعيين مطلوب للسائق'})
        elif any(attrs.get(field) for field in ('image', 'license_image', 'national_id_image')):
            raise serializers.ValidationError({'image': 'صور السائق متاحة لحسابات السائقين فقط'})
        
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password_confirm', None)
        password = validated_data.pop('password', None)
        
        # Extract driver-specific fields
        driver_data = {}
        for field in [
            'license_number', 'license_expiry', 'hire_date', 'base_salary', 'image',
            'license_image', 'national_id_image',
        ]:
            if field in validated_data:
                driver_data[field] = validated_data.pop(field)
        phone_numbers = validated_data.pop('phone_numbers', None)
        if phone_numbers is not None:
            validated_data['phone'] = phone_numbers[0] if phone_numbers else None

        username = (validated_data.get('username') or '').strip()
        if not username:
            base_name = f"{(validated_data.get('first_name') or 'driver').strip() or 'driver'}_{(validated_data.get('last_name') or 'user').strip() or 'user'}"
            base_name = ''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in base_name.lower())
            base_name = base_name[:30].strip('._-') or 'driver'
            username = base_name
            while User.objects.filter(username=username).exists():
                username = f"{base_name}_{get_random_string(4, allowed_chars='0123456789')}"

        national_id = (validated_data.get('national_id') or '').strip()
        if national_id and User.objects.filter(national_id=national_id).exists():
            raise serializers.ValidationError({'national_id': 'هذا الرقم القومي مسجل بالفعل للسائق'})

        validated_data['username'] = username

        user = User.objects.create_user(**validated_data)
        user.set_password(password or 'Driver@123456')
        user.save()
        
        if user.role == 'driver':
            DriverProfile.objects.create(user=user, **driver_data)
            numbers = phone_numbers if phone_numbers is not None else ([user.phone] if user.phone else [])
            PhoneNumber.objects.bulk_create([
                PhoneNumber(user=user, phone_number=number, is_primary=index == 0)
                for index, number in enumerate(numbers)
            ])
        
        return user


class DriverAccountingSerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source='driver.get_full_name', read_only=True)
    driver_username = serializers.CharField(source='driver.username', read_only=True)
    paid_by_name = serializers.CharField(source='paid_by.username', read_only=True, allow_null=True)
    month_display = serializers.SerializerMethodField()
    night_allowance_rate = serializers.SerializerMethodField()
    total_available_custody = serializers.ReadOnlyField()
    traffic_deductions = serializers.ReadOnlyField()
    
    class Meta:
        model = DriverAccounting
        fields = [
            'id', 'driver', 'driver_name', 'driver_username', 'year', 'month', 'month_display',
            'total_journeys', 'total_distance', 'total_salary', 'total_night_allowance', 'total_nollon', 'custody_refund', 'night_allowance_rate',
            'total_expenses', 'total_fuel_cost', 'total_fuel_paid_from_custody',
            'opening_custody_balance', 'opening_carry_balance', 'carry_balance',
            'total_advance', 'total_available_custody',
            'total_advances_given', 'traffic_deductions', 'remaining_custody', 'total_due',
            'custody_carry_amount', 'custody_carry_direction',
            'additional_deductions', 'deduction_reason', 'final_salary',
            'correction_delta', 'correction_reason',
            'is_paid', 'paid_at', 'paid_by', 'paid_by_name', 'payment_notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'total_journeys', 'total_distance', 'total_salary', 'total_night_allowance', 'total_nollon', 'custody_refund', 'night_allowance_rate',
            'total_expenses', 'total_fuel_cost', 'total_fuel_paid_from_custody',
            'opening_custody_balance', 'opening_carry_balance', 'carry_balance',
            'total_advance', 'total_available_custody',
            'remaining_custody', 'traffic_deductions', 'total_due', 'custody_carry_amount', 'custody_carry_direction', 'final_salary',
            'created_at', 'updated_at'
        ]
    
    def get_night_allowance_rate(self, obj):
        """الحصول على سعر الليلة من إعدادات النظام (مركز التنبيهات)"""
        from apps.settings.models import SystemSettings
        settings = SystemSettings.get_settings()
        return settings.night_allowance_rate
    
    def get_month_display(self, obj):
        months = ['', 'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
                 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
        return f"{months[obj.month]} {obj.year}"


class DriverAccountingDetailSerializer(DriverAccountingSerializer):
    """Extended serializer with journey details"""
    journeys = serializers.SerializerMethodField()
    traffic_entries = serializers.SerializerMethodField()
    
    class Meta(DriverAccountingSerializer.Meta):
        fields = DriverAccountingSerializer.Meta.fields + ['journeys', 'traffic_entries']
    
    def get_traffic_entries(self, obj):
        from apps.traffic.models import DriverLedgerEntry
        import calendar
        month_end = datetime.date(obj.year, obj.month, calendar.monthrange(obj.year, obj.month)[1])
        entries = DriverLedgerEntry.objects.filter(
            driver__user=obj.driver,
            status='open',
            violation__violation_date__lte=month_end,
        ).select_related('violation').order_by('-violation__violation_date')
        return [{
            'id': entry.id,
            'violation_number': entry.violation.violation_number,
            'violation_date': entry.violation.violation_date,
            'amount': entry.amount,
            'description': entry.description,
            'status': entry.status,
        } for entry in entries]

    def get_journeys(self, obj):
        from apps.journeys.serializers import LegSerializer
        from apps.journeys.models import Journey

        journeys = Journey.objects.filter(
            driver=obj.driver,
            status__in=['completed', 'on_way']
        ).distinct().select_related(
            'driver', 'branch', 'vehicle'
        ).prefetch_related('legs', 'fuel_transactions')

        month_journeys = []
        for journey in journeys:
            month_legs = []
            for leg in journey.legs.all():
                if leg.start_date:
                    leg_year = timezone.localtime(leg.start_date).year
                    leg_month = timezone.localtime(leg.start_date).month
                elif leg.leg_date:
                    leg_year = leg.leg_date.year
                    leg_month = leg.leg_date.month
                elif journey.start_date:
                    leg_year = timezone.localtime(journey.start_date).year
                    leg_month = timezone.localtime(journey.start_date).month
                else:
                    continue
                if leg_year == obj.year and leg_month == obj.month:
                    month_legs.append(leg)
            fuel_transactions = list(journey.fuel_transactions.all())
            month_fuel_transactions = [
                item for item in fuel_transactions
                if item.payment_date.year == obj.year and item.payment_date.month == obj.month
            ]
            if not month_legs and not month_fuel_transactions:
                continue

            journey_total_distance = sum(leg.distance_km for leg in month_legs)
            journey_total_salary = sum(leg.salary for leg in month_legs)
            journey_total_expenses = sum(leg.expenses for leg in month_legs)
            if fuel_transactions:
                journey_total_fuel_cost = sum(
                    item.total for item in month_fuel_transactions
                )
            else:
                journey_total_fuel_cost = sum(leg.fuel_cost for leg in month_legs)
            journey_total_custody = sum(leg.advance_amount for leg in month_legs)
            journey_total_nollon = sum(leg.nollon for leg in month_legs)
            journey_start = timezone.localtime(journey.start_date).date()
            journey_end = timezone.localtime(journey.end_date).date() if journey.end_date else journey_start
            month_nights = sum(
                1 for offset in range((journey_end - journey_start).days)
                if (journey_start + datetime.timedelta(days=offset)).year == obj.year and
                   (journey_start + datetime.timedelta(days=offset)).month == obj.month
            )
            journey_total_allowance = month_nights * journey.night_allowance_rate
            month_journeys.append({
                'journey_id': journey.pk,
                'journey_number': journey.journey_number,
                'driver_name': journey.driver.get_full_name() or journey.driver.username,
                'driver_username': journey.driver.username,
                'branch_name': journey.branch.name if journey.branch else None,
                'branch_id': journey.branch_id,
                'status': journey.get_status_display(),
                'start_date': journey.start_date,
                'end_date': journey.end_date,
                'total_distance': journey_total_distance,
                'total_salary': journey_total_salary,
                'total_expenses': journey_total_expenses,
                'total_fuel_cost': journey_total_fuel_cost,
                'total_custody': journey_total_custody,
                'total_nollon': journey_total_nollon,
                'nights_count': journey.nights_count,
                'night_allowance_rate': journey.night_allowance_rate,
                'night_allowance_total': journey_total_allowance,
                'legs': LegSerializer(month_legs, many=True).data
            })

        return month_journeys


class WorkerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = WorkerProfile
        fields = ['id', 'user', 'user_id', 'skills', 'certifications', 'hire_date', 'is_active']
        read_only_fields = ['id']


class EmployeeProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = EmployeeProfile
        fields = ['id', 'user', 'user_id', 'position', 'salary_grade', 'hire_date']
        read_only_fields = ['id']


class BranchManagerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = BranchManagerProfile
        fields = ['id', 'user', 'user_id', 'managed_branch']
        read_only_fields = ['id']


class UserStatusHistorySerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    changed_by = UserSerializer(read_only=True)

    class Meta:
        model = UserStatusHistory
        fields = ['id', 'user', 'previous_status', 'new_status', 'changed_by', 'notes', 'created_at']
        read_only_fields = ['id', 'created_at']
