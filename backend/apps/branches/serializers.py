from decimal import Decimal
import re

from rest_framework import serializers
from .models import (
    Branch, BranchBankAccount, BranchContact, BranchPhoneNumber,
    CustodyTransaction, CustodyAlert,
)
from django.db import transaction


class AddCustodySerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01'),
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class WithdrawCustodySerializer(serializers.Serializer):
    driver_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01'),
    )
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)


class BranchPhoneNumberSerializer(serializers.ModelSerializer):
    phone_type_display = serializers.CharField(source='get_phone_type_display', read_only=True)
    
    class Meta:
        model = BranchPhoneNumber
        fields = ['id', 'phone_number', 'phone_type', 'phone_type_display', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class BranchContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = BranchContact
        fields = ['id', 'name', 'job_title']
        read_only_fields = ['id']
        extra_kwargs = {'job_title': {'required': False, 'allow_blank': True}}


class BranchBankAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = BranchBankAccount
        fields = ['id', 'bank_name', 'account_number']
        read_only_fields = ['id']
        extra_kwargs = {'bank_name': {'required': False, 'allow_blank': True}}


class CustodyTransactionSerializer(serializers.ModelSerializer):
    transaction_type_display = serializers.CharField(source='get_transaction_type_display', read_only=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    driver_name = serializers.CharField(source='driver.username', read_only=True, allow_null=True)
    branch_remaining_custody = serializers.SerializerMethodField()
    
    class Meta:
        model = CustodyTransaction
        fields = ['id', 'branch', 'branch_name', 'amount', 'journey_number',
                  'transaction_type', 'transaction_type_display', 'driver', 'driver_name',
                  'branch_remaining_custody', 'notes', 'created_at', 'created_by']
        read_only_fields = ['id', 'created_at']

    def get_branch_remaining_custody(self, obj):
        return float(obj.branch.remaining_custody)


class CustodyAlertSerializer(serializers.ModelSerializer):
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    
    class Meta:
        model = CustodyAlert
        fields = ['id', 'branch', 'alert_type', 'alert_type_display', 'remaining_custody', 
                  'percentage_used', 'is_acknowledged', 'acknowledged_at', 'acknowledged_by', 'created_at']
        read_only_fields = ['id', 'created_at']


class BranchSerializer(serializers.ModelSerializer):
    funded_custody = serializers.SerializerMethodField()
    remaining_custody = serializers.SerializerMethodField()
    usage_percentage = serializers.SerializerMethodField()
    custody_transactions = CustodyTransactionSerializer(many=True, read_only=True)
    custody_alerts = CustodyAlertSerializer(many=True, read_only=True)
    phone_numbers = BranchPhoneNumberSerializer(many=True, required=False)
    contacts = BranchContactSerializer(many=True, required=False)
    bank_accounts = BranchBankAccountSerializer(many=True, required=False)
    
    class Meta:
        model = Branch
        fields = ['id', 'name', 'image', 'code', 'address', 'phone', 'phone_numbers',
                  'contacts', 'bank_accounts', 'is_headquarters',
                  'total_custody', 'funded_custody',
                  'custody_alert_threshold', 'remaining_custody', 'usage_percentage', 
                  'custody_transactions', 'custody_alerts', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at', 'custody_transactions', 'custody_alerts']

    def to_internal_value(self, data):
        data = data.copy()
        for field in ('phone_numbers', 'contacts', 'bank_accounts'):
            value = data.get(field)
            if isinstance(value, str):
                import json
                try:
                    data[field] = json.loads(value)
                except json.JSONDecodeError as error:
                    raise serializers.ValidationError({field: 'صيغة القائمة غير صالحة'}) from error
        return super().to_internal_value(data)

    @staticmethod
    def _replace_related(instance, related_name, related_model, records):
        if records is None:
            return
        getattr(instance, related_name).all().delete()
        related_model.objects.bulk_create([
            related_model(branch=instance, **record) for record in records
        ])

    def create(self, validated_data):
        phones = validated_data.pop('phone_numbers', None)
        contacts = validated_data.pop('contacts', None)
        bank_accounts = validated_data.pop('bank_accounts', None)
        if phones:
            validated_data['phone'] = phones[0]['phone_number']
        with transaction.atomic():
            branch = Branch.objects.create(**validated_data)
            self._replace_related(branch, 'phone_numbers', BranchPhoneNumber, phones)
            self._replace_related(branch, 'contacts', BranchContact, contacts)
            self._replace_related(branch, 'bank_accounts', BranchBankAccount, bank_accounts)
        return branch

    def update(self, instance, validated_data):
        phones = validated_data.pop('phone_numbers', None)
        contacts = validated_data.pop('contacts', None)
        bank_accounts = validated_data.pop('bank_accounts', None)
        if phones is not None:
            validated_data['phone'] = phones[0]['phone_number'] if phones else None
        with transaction.atomic():
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            self._replace_related(instance, 'phone_numbers', BranchPhoneNumber, phones)
            self._replace_related(instance, 'contacts', BranchContact, contacts)
            self._replace_related(instance, 'bank_accounts', BranchBankAccount, bank_accounts)
        return instance
    
    def validate_phone(self, value):
        if value and not re.fullmatch(r'\d{11}', value):
            raise serializers.ValidationError('يجب أن يكون الهاتف 11 رقم')
        return value
    
    def get_remaining_custody(self, obj):
        """حساب الرصيد المتبقي من العهدة"""
        return float(obj.remaining_custody)

    def get_funded_custody(self, obj):
        return float(obj.funded_custody)
    
    def get_usage_percentage(self, obj):
        """حساب نسبة الاستخدام"""
        return round(float(obj.usage_percentage), 2)
