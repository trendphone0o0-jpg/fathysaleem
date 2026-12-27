from rest_framework import serializers
from .models import (
    OilChange, Maintenance, MaintenanceCard, MaintenanceReport, ServiceCenter,
    MaintenanceTechnician, GarageTool, MaintenanceRequest, MaintenanceOrder, MaintenanceDiagnosis,
    MaintenanceLabor, MaintenanceExpense
    , AnnualInspection, MaintenanceTask, MaintenanceExecution,
    MONTHLY_INSPECTION_CHECKLIST, MONTHLY_INSPECTION_RESULTS,
    MonthlyInspectionPlan, MonthlyVehicleInspection,
)
from apps.spare_parts.models import SparePart, Warehouse
from apps.spare_parts.services import create_maintenance_usage
from apps.settings.models import OilType
from django.db import transaction
from django.db.models import Q
from decimal import Decimal


class GarageToolSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.name', read_only=True)
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = GarageTool
        fields = [
            'id', 'branch', 'branch_name', 'name', 'category', 'description',
            'unit', 'quantity', 'min_stock_level', 'is_low_stock', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'branch_name', 'is_low_stock', 'created_at', 'updated_at']
        extra_kwargs = {
            'category': {'required': False, 'allow_blank': True},
            'description': {'required': False, 'allow_blank': True},
            'unit': {'required': False, 'allow_blank': False},
            'quantity': {'required': False, 'min_value': 0},
            'min_stock_level': {'required': False, 'min_value': 0},
            'is_active': {'required': False},
        }

    def get_is_low_stock(self, obj):
        return obj.quantity <= obj.min_stock_level


class ServiceCenterSerializer(serializers.ModelSerializer):
    specialization_display = serializers.CharField(source='get_specialization_display', read_only=True)
    
    class Meta:
        model = ServiceCenter
        fields = ['id', 'name', 'contact_person', 'phone', 'specialization', 'specialization_display', 'location', 'hourly_rate', 'is_approved', 'notes']


class MaintenanceTechnicianSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    
    class Meta:
        model = MaintenanceTechnician
        fields = ['id', 'user', 'user_id', 'user_name', 'specialization', 'daily_wage', 'hourly_rate', 'is_available', 'experience_years', 'notes']


class OilChangeSerializer(serializers.ModelSerializer):
    odometer_at_change = serializers.IntegerField(min_value=0)
    liters = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=0, required=False)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    oil_type_name = serializers.CharField(source='oil_type.name', read_only=True)

    def validate(self, attrs):
        oil_type = attrs.get('oil_type', getattr(self.instance, 'oil_type', None))
        if oil_type and oil_type.change_interval_km <= 0:
            raise serializers.ValidationError({
                'oil_type': 'يجب تحديد فترة تغيير موجبة لنوع الزيت قبل تسجيل التغيير'
            })
        return attrs
    
    class Meta:
        model = OilChange
        fields = ['id', 'vehicle', 'vehicle_plate', 'oil_type', 'oil_type_name',
                 'change_date', 'odometer_at_change', 'liters', 'next_change_at_km', 
                 'cost', 'performed_by', 'maintenance', 'created_at']
        read_only_fields = ['id', 'maintenance', 'created_at', 'next_change_at_km']

class MaintenanceCardSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    printed_by_name = serializers.CharField(source='printed_by.username', read_only=True, allow_null=True)
    
    class Meta:
        model = MaintenanceCard
        fields = ['id', 'maintenance', 'vehicle', 'vehicle_plate',
                 'defect_type', 'defect_description', 'printed_at', 'is_printed',
                 'printed_by', 'printed_by_name', 'created_at', 'created_by', 'created_by_name']
        read_only_fields = ['id', 'printed_at', 'created_at']


class MaintenanceReportSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    service_location_display = serializers.CharField(source='get_service_location_display', read_only=True)
    responsibility_display = serializers.CharField(source='get_cost_responsibility_display', read_only=True)
    
    class Meta:
        model = MaintenanceReport
        fields = ['id', 'maintenance', 'vehicle', 'vehicle_plate', 'maintenance_type', 
                  'parts_cost', 'labor_cost', 'other_cost', 'total_cost', 
                  'performed_by', 'service_location', 'service_location_display',
                  'results_summary', 'parts_replaced', 'defects_fixed', 
                  'cost_responsibility', 'responsibility_display',
                  'is_completed', 'completed_at', 'notes', 'created_at', 'created_by', 'created_by_name']
        read_only_fields = ['id', 'created_at']


class FinishMaintenanceSerializer(serializers.Serializer):
    performed_by = serializers.CharField(max_length=100)
    oil_liters = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal('0.01'),
        required=False,
    )
    service_location = serializers.ChoiceField(choices=[('internal', 'ورشة الجراج'), ('external', 'ورشة خارجية'), ('service_center', 'مركز خدمة')])
    service_center = serializers.PrimaryKeyRelatedField(queryset=ServiceCenter.objects.all(), required=False, allow_null=True)
    results_summary = serializers.CharField()
    parts_replaced = serializers.CharField(required=False, allow_blank=True, default='')
    defects_fixed = serializers.CharField(required=False, allow_blank=True, default='')
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    cost_responsibility = serializers.ChoiceField(choices=[('driver', 'السائق'), ('garage', 'الجراج')], required=False, default='garage')
    labor_cost = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), required=False, default=Decimal('0'))
    other_cost = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), required=False, default=Decimal('0'))


class MaintenancePartIssueSerializer(serializers.Serializer):
    spare_part = serializers.PrimaryKeyRelatedField(queryset=SparePart.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    quantity_used = serializers.IntegerField(min_value=1)
    source_type = serializers.ChoiceField(
        choices=[('new', 'قطعة جديدة من المخزن'), ('refurbished', 'قطعة معاد تأهيلها')],
        required=False,
        default='new',
    )


class MaintenanceSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    vehicle_info = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    type_display = serializers.CharField(source='get_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    location_display = serializers.CharField(source='get_maintenance_location_display', read_only=True)
    technician_name = serializers.CharField(source='assigned_technician.user.get_full_name', read_only=True, allow_null=True)
    service_center_name = serializers.CharField(source='service_center.name', read_only=True, allow_null=True)
    responsibility_display = serializers.CharField(source='get_cost_responsibility_display', read_only=True)
    parts = MaintenancePartIssueSerializer(many=True, required=False, write_only=True)
    odometer_at_change = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    oil_liters = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    
    class Meta:
        model = Maintenance
        fields = ['id', 'vehicle', 'vehicle_plate', 'vehicle_info', 
                  'maintenance_location', 'location_display', 'type', 'type_display', 'description',
                  'oil_type', 'odometer_at_change', 'oil_liters',
                  'assigned_technician', 'technician_name', 'technician_hours',
                  'service_center', 'service_center_name',
                  'start_date', 'expected_end_date', 'actual_end_date',
                  'parts_cost', 'labor_cost', 'other_cost', 'total_cost',
                  'status', 'status_display', 'cost_responsibility', 'responsibility_display',
                  'notes', 'created_by', 'created_by_name', 'created_at', 'updated_at', 'parts']
        read_only_fields = ['id', 'total_cost', 'status', 'created_by', 'created_at', 'updated_at']

    def validate(self, attrs):
        if self.instance is None:
            vehicle = attrs['vehicle']
            if vehicle.status in {'in_journey', 'retired'}:
                raise serializers.ValidationError({'vehicle': 'لا يمكن بدء صيانة لمركبة في رحلة أو خارج الخدمة'})
        maintenance_type = attrs.get('type', getattr(self.instance, 'type', None))
        oil_type = attrs.get('oil_type', getattr(self.instance, 'oil_type', None))
        odometer = attrs.get('odometer_at_change', getattr(self.instance, 'odometer_at_change', None))
        if maintenance_type == 'oil_change':
            if not oil_type:
                raise serializers.ValidationError({'oil_type': 'اختر نوع الزيت لتسجيل تغيير الزيت'})
            if oil_type.change_interval_km <= 0:
                raise serializers.ValidationError({'oil_type': 'فترة تغيير الزيت يجب أن تكون أكبر من صفر'})
            if odometer is None:
                raise serializers.ValidationError({'odometer_at_change': 'أدخل قراءة العداد عند تغيير الزيت'})
            oil_liters = attrs.get('oil_liters', getattr(self.instance, 'oil_liters', None))
            if oil_liters is not None and oil_liters <= 0:
                raise serializers.ValidationError({'oil_liters': 'يجب أن تكون كمية الزيت أكبر من صفر'})
        return attrs
    
    def create(self, validated_data):
        parts = validated_data.pop('parts', [])
        with transaction.atomic():
            vehicle = validated_data['vehicle']
            vehicle = type(vehicle).objects.select_for_update().get(pk=vehicle.pk)
            if vehicle.status in {'in_journey', 'retired'}:
                raise serializers.ValidationError({'vehicle': 'لا يمكن بدء صيانة لمركبة في رحلة أو خارج الخدمة'})
            validated_data['vehicle'] = vehicle
            validated_data['status'] = 'in_progress'
            maintenance = super().create(validated_data)
            vehicle.status = 'maintenance'
            vehicle.save(update_fields=['status', 'updated_at'])
            user = self.context['request'].user
            for part in parts:
                unit_cost = part['spare_part'].unit_price
                quantity = part['quantity_used']
                create_maintenance_usage({
                    **part,
                    'maintenance': maintenance,
                    'unit_cost': unit_cost,
                    'total_cost': (Decimal(quantity) * unit_cost).quantize(Decimal('0.01')),
                    'movement_type': 'used',
                    'destination_location': 'vehicle',
                }, user)
            maintenance.refresh_from_db()
        return maintenance

    def update(self, instance, validated_data):
        validated_data.pop('parts', None)
        return super().update(instance, validated_data)

    def get_vehicle_info(self, obj):
        return {
            'plate_number': obj.vehicle.plate_number,
            'make': obj.vehicle.make,
            'model': obj.vehicle.model,
            'status': obj.vehicle.status
        }

class MaintenanceRequestSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    reported_by = serializers.PrimaryKeyRelatedField(read_only=True)
    reported_by_name = serializers.CharField(source='reported_by.username', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    request_type_display = serializers.CharField(source='get_request_type_display', read_only=True)

    class Meta:
        model = MaintenanceRequest
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'request_type', 'request_type_display',
            'issue_summary', 'issue_description', 'reported_by', 'reported_by_name',
            'priority', 'priority_display', 'status', 'status_display', 'approved_by',
            'maintenance', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate(self, attrs):
        status_value = attrs.get('status', getattr(self.instance, 'status', None))
        if status_value == 'completed':
            maintenance = attrs.get('maintenance', getattr(self.instance, 'maintenance', None))
            if not maintenance or maintenance.status != 'completed':
                raise serializers.ValidationError({'status': 'لا يمكن إكمال الطلب قبل إنهاء سجل الصيانة'})
        return attrs


class MaintenanceOrderSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    request_summary = serializers.CharField(source='request.issue_summary', read_only=True, allow_null=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    estimated_cost = serializers.SerializerMethodField()

    def get_estimated_cost(self, obj):
        if obj.maintenance_id:
            from apps.spare_parts.models import MaintenanceSparePartUsage
            from django.db.models import Sum
            from decimal import Decimal
            parts_cost = MaintenanceSparePartUsage.objects.filter(
                maintenance=obj.maintenance,
            ).exclude(movement_type='returned_to_stock').aggregate(
                total=Sum('total_cost')
            )['total'] or Decimal('0')
            labor_cost = obj.maintenance.labor_cost or Decimal('0')
            other_cost = obj.maintenance.other_cost or Decimal('0')
            return parts_cost + labor_cost + other_cost
        return obj.estimated_cost

    class Meta:
        model = MaintenanceOrder
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'request', 'request_summary', 'maintenance',
            'order_number', 'title', 'status', 'status_display', 'estimated_cost',
            'approved_by', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']

    def validate(self, attrs):
        status_value = attrs.get('status', getattr(self.instance, 'status', None))
        if status_value in {'completed', 'closed'}:
            maintenance = attrs.get('maintenance', getattr(self.instance, 'maintenance', None))
            if not maintenance or maintenance.status != 'completed':
                raise serializers.ValidationError({'status': 'لا يمكن إغلاق أمر الصيانة قبل إنهاء سجل الصيانة'})
            from apps.spare_parts.models import MaintenanceSparePartUsage

            unresolved_replacements = MaintenanceSparePartUsage.objects.filter(
                maintenance=maintenance,
                is_replacement=True,
            ).filter(
                Q(replaced_unit__isnull=True)
                | Q(removed_part__isnull=True)
                | Q(removed_part__status='awaiting_inspection')
                | Q(removed_part__part_units__isnull=True)
            )
            if unresolved_replacements.exists():
                raise serializers.ValidationError({
                    'status': 'لا يمكن إغلاق أمر الصيانة قبل تحديد مصير كل قطعة قديمة مستبدلة'
                })
        return attrs


class MaintenanceDiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceDiagnosis
        fields = ['id', 'maintenance', 'diagnosis_summary', 'root_cause', 'recommended_action', 'technician', 'diagnosed_at']
        read_only_fields = ['id', 'diagnosed_at']


class MaintenanceLaborSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceLabor
        fields = ['id', 'maintenance', 'technician', 'description', 'hours', 'hourly_rate', 'cost', 'created_at']
        read_only_fields = ['id', 'cost', 'created_at']


class MaintenanceExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceExpense
        fields = ['id', 'maintenance', 'expense_type', 'description', 'amount', 'vendor', 'invoice_reference', 'created_at']
        read_only_fields = ['id', 'created_at']


class AnnualInspectionSerializer(serializers.ModelSerializer):
    result_display = serializers.CharField(source='get_result_display', read_only=True)
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    inspector_name = serializers.CharField(source='inspector.username', read_only=True)

    class Meta:
        model = AnnualInspection
        fields = ['id', 'inspection_number', 'vehicle', 'vehicle_plate', 'inspector', 'inspector_name',
                  'inspection_type', 'inspection_date', 'expiry_date', 'odometer', 'result',
                  'result_display', 'inspection_center', 'notes', 'document', 'maintenance_request', 'created_at']
        read_only_fields = ['id', 'inspector', 'created_at']


class MonthlyInspectionPlanSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_number', read_only=True)
    checklist = serializers.SerializerMethodField()

    class Meta:
        model = MonthlyInspectionPlan
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'selection_mode', 'selected_items',
            'checklist', 'next_due_date', 'is_active', 'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']

    def get_checklist(self, obj):
        labels = dict(MONTHLY_INSPECTION_CHECKLIST)
        return [{'key': key, 'label': labels[key]} for key in obj.checklist]

    def validate(self, attrs):
        mode = attrs.get('selection_mode', getattr(self.instance, 'selection_mode', 'all'))
        selected = attrs.get('selected_items', getattr(self.instance, 'selected_items', []))
        allowed = {key for key, _ in MONTHLY_INSPECTION_CHECKLIST}
        if mode == 'selected' and not selected:
            raise serializers.ValidationError({'selected_items': 'حدد بند فحص واحداً على الأقل'})
        unknown = set(selected) - allowed
        if unknown:
            raise serializers.ValidationError({'selected_items': f'بنود فحص غير معروفة: {", ".join(sorted(unknown))}'})
        return attrs


class MonthlyVehicleInspectionSerializer(serializers.ModelSerializer):
    plan_id = serializers.PrimaryKeyRelatedField(
        source='plan', queryset=MonthlyInspectionPlan.objects.select_related('vehicle'),
        write_only=True,
    )
    vehicle_plate = serializers.CharField(source='plan.vehicle.plate_number', read_only=True)
    inspector_name = serializers.CharField(source='inspector.username', read_only=True)

    class Meta:
        model = MonthlyVehicleInspection
        fields = [
            'id', 'plan', 'plan_id', 'vehicle_plate', 'due_date', 'inspection_date',
            'results', 'notes', 'inspector', 'inspector_name', 'created_at',
        ]
        read_only_fields = ['id', 'plan', 'due_date', 'inspection_date', 'inspector', 'created_at']

    def validate_results(self, results):
        if not isinstance(results, list) or not results:
            raise serializers.ValidationError('سجل نتيجة لكل بند فحص مطلوب')
        allowed_items = dict(MONTHLY_INSPECTION_CHECKLIST)
        allowed_results = {key for key, _ in MONTHLY_INSPECTION_RESULTS}
        items = [result.get('item') for result in results if isinstance(result, dict)]
        if len(items) != len(results) or len(set(items)) != len(items):
            raise serializers.ValidationError('بنود الفحص يجب أن تكون صالحة وغير مكررة')
        for result in results:
            if result.get('item') not in allowed_items:
                raise serializers.ValidationError('يتضمن الفحص بنداً غير معروف')
            if result.get('result') not in allowed_results:
                raise serializers.ValidationError('اختر نتيجة صالحة لكل بند')
            result['label'] = allowed_items[result['item']]
        return results

    def validate(self, attrs):
        plan = attrs['plan']
        results = attrs['results']
        required_items = set(plan.checklist)
        submitted_items = {result['item'] for result in results}
        if submitted_items != required_items:
            raise serializers.ValidationError({
                'results': 'يجب تسجيل نتيجة لكل بند محدد في خطة فحص هذه المركبة فقط'
            })
        return attrs


class MaintenanceTaskSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    worker_name = serializers.CharField(source='worker.user.username', read_only=True, allow_null=True)

    class Meta:
        model = MaintenanceTask
        fields = ['id', 'maintenance_order', 'description', 'status', 'status_display', 'worker',
                  'worker_name', 'labor_cost', 'completed_at', 'notes']
        read_only_fields = ['id', 'completed_at']


class MaintenanceExecutionSerializer(serializers.ModelSerializer):
    execution_type_display = serializers.CharField(source='get_execution_type_display', read_only=True)
    service_center_name = serializers.CharField(source='service_center.name', read_only=True, allow_null=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = MaintenanceExecution
        fields = ['id', 'maintenance_order', 'execution_type', 'execution_type_display',
                  'service_center', 'service_center_name', 'external_worker_name', 'start_date',
                  'end_date', 'cost', 'notes', 'created_by', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']

    def validate(self, attrs):
        execution_type = attrs.get('execution_type')
        if execution_type == 'external_service_center' and not attrs.get('service_center'):
            raise serializers.ValidationError({'service_center': 'مركز الخدمة مطلوب'})
        if execution_type == 'external_worker' and not attrs.get('external_worker_name'):
            raise serializers.ValidationError({'external_worker_name': 'اسم العامل الخارجي مطلوب'})
        return attrs
