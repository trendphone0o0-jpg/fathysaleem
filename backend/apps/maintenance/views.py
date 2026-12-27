from decimal import Decimal
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from django.db.models import Max, Sum, Count, Q
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from apps.reports.export_utils import export_csv, export_pdf, export_xlsx
from .models import (
    OilChange, Maintenance, MaintenanceCard, MaintenanceReport,
    ServiceCenter, MaintenanceTechnician, GarageTool, MaintenanceRequest, MaintenanceOrder,
    MaintenanceDiagnosis, MaintenanceLabor, MaintenanceExpense
    , AnnualInspection, MaintenanceTask, MaintenanceExecution,
    MonthlyInspectionPlan, MonthlyVehicleInspection, MONTHLY_INSPECTION_CHECKLIST,
)
from .serializers import (
    OilChangeSerializer, MaintenanceSerializer,
    MaintenanceCardSerializer, MaintenanceReportSerializer, FinishMaintenanceSerializer, ServiceCenterSerializer,
    MaintenanceTechnicianSerializer, GarageToolSerializer, MaintenanceRequestSerializer,
    MaintenanceOrderSerializer, MaintenanceDiagnosisSerializer,
    MaintenanceLaborSerializer, MaintenanceExpenseSerializer
    , AnnualInspectionSerializer, MaintenanceTaskSerializer, MaintenanceExecutionSerializer,
    MonthlyInspectionPlanSerializer, MonthlyVehicleInspectionSerializer,
)
from apps.settings.models import OilTopUp, OilType
from apps.settings.serializers import OilTypeSerializer
from apps.spare_parts.models import MaintenanceSparePartUsage
from apps.spare_parts.serializers import MaintenanceSparePartUsageSerializer
from apps.vehicles.models import Vehicle

class OilTypeListCreateView(generics.ListCreateAPIView):
    queryset = OilType.objects.all()
    serializer_class = OilTypeSerializer
    permission_classes = [permissions.IsAuthenticated]

class OilTypeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = OilType.objects.all()
    serializer_class = OilTypeSerializer
    permission_classes = [permissions.IsAuthenticated]

class OilChangeListCreateView(generics.ListCreateAPIView):
    queryset = OilChange.objects.select_related('vehicle', 'oil_type').all()
    serializer_class = OilChangeSerializer
    permission_classes = [permissions.IsAuthenticated]

class OilChangeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = OilChange.objects.select_related('vehicle', 'oil_type').all()
    serializer_class = OilChangeSerializer
    permission_classes = [permissions.IsAuthenticated]

class MaintenanceListCreateView(generics.ListCreateAPIView):
    queryset = Maintenance.objects.select_related('vehicle', 'created_by').all()
    serializer_class = MaintenanceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        with transaction.atomic():
            maintenance = serializer.save(created_by=self.request.user)
            ensure_maintenance_order(maintenance)

class MaintenanceDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Maintenance.objects.select_related('vehicle', 'created_by').all()
    serializer_class = MaintenanceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_destroy(self, instance):
        if instance.status in {'in_progress', 'completed'}:
            raise ValidationError({'detail': 'لا يمكن حذف صيانة جارية أو تمت تسويتها؛ استخدم الإلغاء أو احتفظ بالسجل'})
        if (
            instance.spare_parts_used.exists()
            or MaintenanceOrder.objects.filter(maintenance=instance).exists()
            or MaintenanceRequest.objects.filter(maintenance=instance).exists()
            or MaintenanceReport.objects.filter(maintenance=instance).exists()
            or MaintenanceCard.objects.filter(maintenance=instance).exists()
            or instance.diagnoses.exists()
            or instance.labor_entries.exists()
            or instance.expenses.exists()
        ):
            raise ValidationError({'detail': 'لا يمكن حذف سجل صيانة مرتبط بحركات مخزون أو مستندات؛ احتفظ بالأثر المحاسبي'})
        super().perform_destroy(instance)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def start_maintenance(request, maintenance_id):
    with transaction.atomic():
        maintenance = get_object_or_404(
            Maintenance.objects.select_for_update().select_related('vehicle'),
            id=maintenance_id,
        )
        if maintenance.status != 'pending':
            return Response({'detail': 'يمكن بدء الصيانة المعلقة فقط'}, status=status.HTTP_400_BAD_REQUEST)
        if maintenance.vehicle.status in {'in_journey', 'retired'}:
            return Response({'detail': 'لا يمكن بدء صيانة لمركبة في رحلة أو خارج الخدمة'}, status=status.HTTP_400_BAD_REQUEST)
        order = MaintenanceOrder.objects.select_for_update().filter(
            maintenance=maintenance
        ).first()
        if order and order.status in {'completed', 'closed', 'cancelled'}:
            return Response({'detail': 'لا يمكن بدء صيانة مرتبطة بأمر مغلق أو ملغى'}, status=status.HTTP_400_BAD_REQUEST)

        maintenance.status = 'in_progress'
        maintenance.save(update_fields=['status', 'updated_at'])
        maintenance.vehicle.status = 'maintenance'
        maintenance.vehicle.save(update_fields=['status', 'updated_at'])
        if order:
            order.status = 'in_progress'
            order.save(update_fields=['status', 'updated_at'])
        from apps.vehicles.models import VehicleStatusHistory
        VehicleStatusHistory.objects.create(
            vehicle=maintenance.vehicle,
            status='maintenance',
            changed_by=request.user,
            notes=f'دخول المركبة في صيانة #{maintenance.id}',
        )
        MaintenanceRequest.objects.filter(
            maintenance=maintenance,
            status__in=['submitted', 'approved'],
        ).update(status='in_progress', updated_at=timezone.now())

    return Response(MaintenanceSerializer(maintenance).data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def cancel_maintenance(request, maintenance_id):
    with transaction.atomic():
        maintenance = get_object_or_404(
            Maintenance.objects.select_for_update().select_related('vehicle'),
            id=maintenance_id,
        )
        if maintenance.status in {'completed', 'cancelled'}:
            return Response({'detail': 'لا يمكن إلغاء صيانة مكتملة أو ملغاة'}, status=status.HTTP_400_BAD_REQUEST)

        unresolved_replacements = maintenance.spare_parts_used.filter(is_replacement=True).filter(
            Q(removed_part__isnull=True)
            | Q(removed_part__status='awaiting_inspection')
        ).distinct()
        resolved_replacements = maintenance.spare_parts_used.filter(
            is_replacement=True,
        ).exclude(removed_part__isnull=True).exclude(
            removed_part__status='awaiting_inspection'
        )
        if unresolved_replacements.exists():
            return Response({'detail': 'لا يمكن إلغاء الصيانة قبل تحديد مصير القطعة المستبدلة'}, status=status.HTTP_400_BAD_REQUEST)

        from apps.spare_parts.services import delete_maintenance_usage
        from apps.spare_parts.models import MaterialRequest

        for usage in list(maintenance.spare_parts_used.all().order_by('id')):
            if usage.is_replacement and resolved_replacements.filter(pk=usage.pk).exists():
                continue
            delete_maintenance_usage(usage, request.user)

        maintenance.status = 'cancelled'
        maintenance.save(update_fields=['status', 'updated_at'])
        other_active_maintenance = Maintenance.objects.filter(
            vehicle=maintenance.vehicle,
            status='in_progress',
        ).exclude(pk=maintenance.pk).exists()
        if not other_active_maintenance and maintenance.vehicle.status == 'maintenance':
            maintenance.vehicle.status = 'in_garage'
            maintenance.vehicle.save(update_fields=['status', 'updated_at'])
        MaintenanceOrder.objects.filter(maintenance=maintenance).exclude(
            status__in=['completed', 'closed', 'cancelled']
        ).update(status='cancelled', updated_at=timezone.now())
        MaintenanceRequest.objects.filter(maintenance=maintenance).exclude(
            status__in=['completed', 'cancelled']
        ).update(status='cancelled', updated_at=timezone.now())

        MaterialRequest.objects.filter(
            maintenance_order__maintenance=maintenance,
            status__in=['draft', 'submitted', 'approved'],
        ).update(status='cancelled', updated_at=timezone.now())

    return Response(MaintenanceSerializer(maintenance).data)


class MaintenanceCardListCreateView(generics.ListCreateAPIView):
    serializer_class = MaintenanceCardSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return MaintenanceCard.objects.select_related('maintenance', 'vehicle', 'created_by', 'printed_by').all()


class MaintenanceCardDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = MaintenanceCard.objects.select_related('maintenance', 'vehicle', 'created_by', 'printed_by').all()
    serializer_class = MaintenanceCardSerializer
    permission_classes = [permissions.IsAuthenticated]


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def export_maintenance_card(request, card_id):
    try:
        card = MaintenanceCard.objects.select_related('maintenance', 'vehicle', 'created_by', 'printed_by').get(id=card_id)
    except MaintenanceCard.DoesNotExist:
        return Response({'error': 'كارت الصيانة غير موجود'}, status=status.HTTP_404_NOT_FOUND)

    export_format = str(request.query_params.get('format') or 'pdf').lower()
    headers = ['رقم الكارت', 'المركبة', 'نوع العطل', 'الوصف', 'حالة الصيانة', 'تاريخ الإنشاء', 'تمت الطباعة']
    row = [
        card.id,
        card.vehicle.plate_number,
        card.defect_type,
        card.defect_description,
        card.maintenance.get_status_display(),
        card.created_at.strftime('%Y-%m-%d'),
        'نعم' if card.is_printed else 'لا',
    ]
    title = f"كارت_صيانة_{card.id}_{card.vehicle.plate_number}"
    if export_format == 'xlsx':
        return export_xlsx(title, headers, [row])
    if export_format == 'csv':
        return export_csv(title, headers, [row])
    return export_pdf(title, headers, [row])


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def print_maintenance_card(request, card_id):
    """طباعة كارت الصيانة"""
    try:
        card = MaintenanceCard.objects.get(id=card_id)
        
        if card.is_printed:
            return Response(
                {'error': 'كارت الصيانة مطبوع بالفعل'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # تحديث حالة الطباعة
        card.is_printed = True
        card.printed_at = timezone.now()
        card.printed_by = request.user
        card.save()
        
        return Response(
            MaintenanceCardSerializer(card).data,
            status=status.HTTP_200_OK
        )
    except MaintenanceCard.DoesNotExist:
        return Response(
            {'error': 'كارت الصيانة غير موجود'},
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_maintenance_cards(request, vehicle_id):
    """الحصول على جميع كارتات الصيانة لسيارة معينة"""
    cards = MaintenanceCard.objects.filter(
        vehicle_id=vehicle_id
    ).select_related('maintenance', 'created_by', 'printed_by').order_by('-created_at')
    
    return Response(
        MaintenanceCardSerializer(cards, many=True).data
    )

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_maintenance_history(request, vehicle_id):
    oil_changes = OilChange.objects.filter(vehicle_id=vehicle_id).select_related('oil_type')
    maintenance_records = Maintenance.objects.filter(vehicle_id=vehicle_id).select_related('created_by')
    
    return Response({
        'oil_changes': OilChangeSerializer(oil_changes, many=True).data,
        'maintenance_records': MaintenanceSerializer(maintenance_records, many=True).data
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_oil_consumption(request):
    vehicle_id = request.query_params.get('vehicle')
    if not vehicle_id or not vehicle_id.isdigit():
        return Response(
            {'vehicle': 'حدد مركبة برقم صحيح'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    changes = OilChange.objects.filter(
        vehicle_id=vehicle_id,
    ).select_related('oil_type').order_by('oil_type_id', 'change_date', 'pk')
    top_ups = list(OilTopUp.objects.filter(
        vehicle_id=vehicle_id,
    ).select_related('oil_type').order_by('odometer_at_refill', 'refill_date', 'pk'))
    previous_by_oil_type = {}
    results = []
    for change in changes:
        previous = previous_by_oil_type.get(change.oil_type_id)
        previous_by_oil_type[change.oil_type_id] = change
        if previous is None:
            continue

        distance = change.odometer_at_change - previous.odometer_at_change
        if distance <= 0:
            continue

        recorded_top_ups = [
            item for item in top_ups
            if item.oil_type_id == change.oil_type_id
            and previous.odometer_at_change < item.odometer_at_refill <= change.odometer_at_change
            and previous.change_date < item.refill_date <= change.change_date
        ]
        actual_liters = sum(
            (item.liters for item in recorded_top_ups),
            Decimal('0'),
        )
        expected_liters = (
            Decimal(distance) * change.oil_type.consumption_rate_per_1000_km / Decimal('1000')
        )
        variance = actual_liters - expected_liters
        results.append({
            'oil_type_id': change.oil_type_id,
            'oil_type_name': change.oil_type.name,
            'from_change_date': previous.change_date,
            'to_change_date': change.change_date,
            'from_odometer': previous.odometer_at_change,
            'to_odometer': change.odometer_at_change,
            'distance_km': distance,
            'recorded_top_up_count': len(recorded_top_ups),
            'recorded_top_up_liters': actual_liters,
            'expected_consumption_liters': expected_liters,
            'variance_liters': variance,
            'variance_percent': (
                variance * Decimal('100') / expected_liters
                if expected_liters > 0 else None
            ),
        })

    return Response(results)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def maintenance_spare_parts(request, maintenance_id):
    """الحصول على قطع الغيار المستخدمة في صيانة معينة"""
    usages = MaintenanceSparePartUsage.objects.filter(maintenance_id=maintenance_id)
    serializer = MaintenanceSparePartUsageSerializer(usages, many=True)
    return Response(serializer.data)

OIL_CHANGE_WARNING_DISTANCE_KM = 500


def _latest_oil_changes_by_vehicle():
    latest_oil_changes = {}
    oil_changes = OilChange.objects.select_related(
        'vehicle', 'vehicle__branch', 'oil_type'
    ).order_by('vehicle_id', '-change_date', '-pk')
    for oil_change in oil_changes:
        latest_oil_changes.setdefault(oil_change.vehicle_id, oil_change)
    return latest_oil_changes


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def upcoming_oil_changes(request):
    result = []
    for oil_change in _latest_oil_changes_by_vehicle().values():
        vehicle = oil_change.vehicle
        next_change = oil_change.next_change_at_km
        km_until_change = next_change - vehicle.current_mileage
        if km_until_change <= OIL_CHANGE_WARNING_DISTANCE_KM:
            result.append({
                'vehicle_id': vehicle.id,
                'plate_number': vehicle.plate_number,
                'current_mileage': vehicle.current_mileage,
                'next_change_at': next_change,
                'km_until_change': km_until_change,
                'branch': vehicle.branch.name
            })

    return Response(sorted(result, key=lambda item: item['plate_number']))


# ===== ViewSets للـ Models الجديدة =====

class ServiceCenterViewSet(viewsets.ModelViewSet):
    """ViewSet لمراكز الخدمة"""
    queryset = ServiceCenter.objects.all()
    serializer_class = ServiceCenterSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['specialization', 'is_approved']
    search_fields = ['name', 'contact_person', 'phone']
    ordering_fields = ['name', 'hourly_rate']


class GarageToolViewSet(viewsets.ModelViewSet):
    queryset = GarageTool.objects.select_related('branch').all()
    serializer_class = GarageToolSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['branch', 'is_active', 'category']
    search_fields = ['name', 'category', 'description', 'branch__name']
    ordering_fields = ['name', 'quantity', 'min_stock_level', 'created_at']


class MaintenanceTechnicianViewSet(viewsets.ModelViewSet):
    """ViewSet لفنيي الصيانة"""
    queryset = MaintenanceTechnician.objects.select_related('user').all()
    serializer_class = MaintenanceTechnicianSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['specialization', 'is_available']
    search_fields = ['user__first_name', 'user__last_name', 'specialization']
    ordering_fields = ['daily_wage', 'hourly_rate']


class MaintenanceRequestViewSet(viewsets.ModelViewSet):
    """طلبات الصيانة الأولية"""
    queryset = MaintenanceRequest.objects.select_related('vehicle', 'reported_by', 'approved_by', 'maintenance').all()
    serializer_class = MaintenanceRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'request_type', 'priority', 'status']
    search_fields = ['issue_summary', 'issue_description', 'vehicle__plate_number']
    ordering_fields = ['created_at', 'priority']

    def perform_create(self, serializer):
        serializer.save(reported_by=self.request.user)

    def perform_update(self, serializer):
        if serializer.validated_data.get('status') == 'approved':
            serializer.save(approved_by=self.request.user)
        else:
            serializer.save()


class MaintenanceOrderViewSet(viewsets.ModelViewSet):
    """أوامر الصيانة المعتمدة"""
    queryset = MaintenanceOrder.objects.select_related('vehicle', 'request', 'maintenance', 'created_by', 'approved_by').all()
    serializer_class = MaintenanceOrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'status']
    search_fields = ['order_number', 'title', 'vehicle__plate_number']
    ordering_fields = ['created_at', 'estimated_cost']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        new_status = serializer.validated_data.get('status')
        if new_status == 'approved':
            raise ValidationError({
                'status': 'اعتماد أمر الصيانة يتم فقط من نموذج تسوية وإنهاء الصيانة عند الخروج'
            })
        if new_status in {'completed', 'closed'}:
            instance = serializer.instance
            maintenance = instance.maintenance
            if maintenance:
                unresolved = maintenance.spare_parts_used.filter(is_replacement=True).filter(
                    Q(removed_part__isnull=True)
                    | Q(removed_part__status='awaiting_inspection')
                ).distinct()
                if unresolved.exists():
                    raise ValidationError({
                        'status': 'لا يمكن إغلاق أمر الصيانة قبل تحديد مصير كل قطعة قديمة مستبدلة'
                    })
        serializer.save()


class MaintenanceDiagnosisViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceDiagnosis.objects.select_related('maintenance', 'technician').all()
    serializer_class = MaintenanceDiagnosisSerializer
    permission_classes = [permissions.IsAuthenticated]


class MaintenanceLaborViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceLabor.objects.select_related('maintenance', 'technician').all()
    serializer_class = MaintenanceLaborSerializer
    permission_classes = [permissions.IsAuthenticated]


class MaintenanceExpenseViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceExpense.objects.select_related('maintenance').all()
    serializer_class = MaintenanceExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]


class AnnualInspectionViewSet(viewsets.ModelViewSet):
    queryset = AnnualInspection.objects.select_related('vehicle', 'inspector', 'maintenance_request').all()
    serializer_class = AnnualInspectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'result', 'inspection_type']
    search_fields = ['inspection_number', 'vehicle__plate_number', 'inspection_center']

    def perform_create(self, serializer):
        serializer.save(inspector=self.request.user)


def ensure_maintenance_order(maintenance):
    existing = MaintenanceOrder.objects.filter(maintenance=maintenance).first()
    if existing:
        return existing

    base_number = f'MNT-{maintenance.pk:06d}'
    order_number = base_number
    suffix = 1
    while MaintenanceOrder.objects.filter(order_number=order_number).exists():
        order_number = f'{base_number}-{suffix}'
        suffix += 1

    status_map = {
        'pending': 'draft',
        'in_progress': 'in_progress',
        'completed': 'completed',
        'cancelled': 'cancelled',
    }
    return MaintenanceOrder.objects.create(
        vehicle=maintenance.vehicle,
        maintenance=maintenance,
        order_number=order_number,
        title=f'{maintenance.get_type_display()} - {maintenance.vehicle.plate_number}',
        status=status_map[maintenance.status],
        estimated_cost=maintenance.total_cost,
        created_by=maintenance.created_by,
    )


class MonthlyInspectionPlanViewSet(viewsets.ModelViewSet):
    serializer_class = MonthlyInspectionPlanSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'selection_mode', 'is_active']
    search_fields = ['vehicle__plate_number', 'vehicle__make', 'vehicle__model']
    ordering_fields = ['next_due_date', 'vehicle__plate_number']

    def get_queryset(self):
        return MonthlyInspectionPlan.objects.select_related('vehicle').exclude(
            vehicle__status='retired',
        )

    def list(self, request, *args, **kwargs):
        from .services import sync_monthly_inspection_alerts

        sync_monthly_inspection_alerts()
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=['get'])
    def checklist(self, request):
        return Response([
            {'key': key, 'label': label}
            for key, label in MONTHLY_INSPECTION_CHECKLIST
        ])


class MonthlyVehicleInspectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MonthlyVehicleInspection.objects.select_related(
        'plan__vehicle', 'inspector',
    ).all()
    serializer_class = MonthlyVehicleInspectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['plan', 'plan__vehicle']
    ordering_fields = ['inspection_date', 'due_date', 'created_at']

    def create(self, request, *args, **kwargs):
        from django.db import IntegrityError
        from rest_framework.exceptions import ValidationError
        from apps.alerts.models import Alert
        from .models import next_month_date

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = serializer.validated_data['plan']

        with transaction.atomic():
            plan = MonthlyInspectionPlan.objects.select_for_update().select_related('vehicle').get(pk=plan.pk)
            today = timezone.localdate()
            if not plan.is_active:
                raise ValidationError({'plan_id': 'خطة الفحص غير نشطة'})
            if plan.next_due_date > today:
                raise ValidationError({'plan_id': f'الفحص القادم مستحق في {plan.next_due_date}'})
            try:
                inspection = MonthlyVehicleInspection.objects.create(
                    plan=plan,
                    due_date=plan.next_due_date,
                    inspection_date=today,
                    results=serializer.validated_data['results'],
                    notes=serializer.validated_data.get('notes', ''),
                    inspector=request.user,
                )
            except IntegrityError as error:
                raise ValidationError({'plan_id': 'تم تسجيل فحص هذا الموعد بالفعل'}) from error

            plan.next_due_date = next_month_date(today)
            plan.save(update_fields=['next_due_date', 'updated_at'])
            Alert.objects.filter(
                alert_type='monthly_inspection_due',
                related_model='monthly_inspection_plan',
                related_id=plan.pk,
                status__in=['active', 'acknowledged'],
            ).update(status='resolved', updated_at=timezone.now())

        return Response(self.get_serializer(inspection).data, status=status.HTTP_201_CREATED)


class MaintenanceTaskViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceTask.objects.select_related('maintenance_order', 'worker__user').all()
    serializer_class = MaintenanceTaskSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['maintenance_order', 'status', 'worker']


class MaintenanceExecutionViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceExecution.objects.select_related('maintenance_order', 'service_center', 'created_by').all()
    serializer_class = MaintenanceExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['maintenance_order', 'execution_type', 'service_center']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class MaintenanceReportViewSet(viewsets.ModelViewSet):
    """ViewSet لتقارير الصيانة"""
    queryset = MaintenanceReport.objects.select_related('vehicle', 'maintenance', 'created_by').all()
    serializer_class = MaintenanceReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['service_location', 'cost_responsibility', 'is_completed', 'vehicle']
    search_fields = ['vehicle__plate_number', 'maintenance_type', 'results_summary']
    ordering_fields = ['total_cost', 'created_at', 'completed_at']
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """إحصائيات الصيانة"""
        from django.db.models import Avg, Sum, Count
        
        stats = {
            'total_maintenance': MaintenanceReport.objects.count(),
            'total_cost': MaintenanceReport.objects.aggregate(Sum('total_cost'))['total_cost__sum'] or 0,
            'average_cost': MaintenanceReport.objects.aggregate(Avg('total_cost'))['total_cost__avg'] or 0,
            'by_location': MaintenanceReport.objects.values('service_location').annotate(
                count=Count('id'),
                total=Sum('total_cost')
            ),
            'by_responsibility': MaintenanceReport.objects.values('cost_responsibility').annotate(
                count=Count('id'),
                total=Sum('total_cost')
            ),
            'by_vehicle': MaintenanceReport.objects.values('vehicle__plate_number').annotate(
                count=Count('id'),
                total=Sum('total_cost')
            )[:10]
        }
        return Response(stats)
    
    @action(detail=True, methods=['post'])
    def mark_completed(self, request, pk=None):
        """تحديد التقرير كمكتمل"""
        report = self.get_object()
        report.is_completed = True
        report.completed_at = timezone.now()
        report.save()
        return Response(MaintenanceReportSerializer(report).data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def finish_maintenance(request, maintenance_id):
    """إنهاء صيانة وإعداد تقرير نهائي مشابه لهدف إنهاء الرحلة."""
    serializer = FinishMaintenanceSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    payload = serializer.validated_data

    with transaction.atomic():
        maintenance = get_object_or_404(
            Maintenance.objects.select_for_update().select_related(
                'vehicle', 'service_center', 'assigned_technician', 'created_by'
            ),
            id=maintenance_id,
        )
        if maintenance.status in {'completed', 'cancelled'}:
            return Response({'error': 'لا يمكن إنهاء صيانة مكتملة أو ملغاة'}, status=status.HTTP_400_BAD_REQUEST)
        if maintenance.type == 'oil_change' and payload.get('oil_liters') is None:
            return Response(
                {'oil_liters': 'أدخل كمية الزيت المستخدمة لإكمال سجل تغيير الزيت'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        unresolved_replacements = MaintenanceSparePartUsage.objects.filter(
            maintenance=maintenance,
            is_replacement=True,
        ).filter(
            Q(replaced_unit__isnull=True)
            | Q(removed_part__isnull=True)
            | Q(removed_part__status='awaiting_inspection')
            | Q(removed_part__part_units__isnull=True)
        ).distinct()
        if unresolved_replacements.exists():
            return Response(
                {'error': 'لا يمكن اعتماد الصيانة قبل تسجيل القطعة القديمة وتحديد إعادتها لمخزن الصيانة أو للهالك'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        maintenance.status = 'completed'
        maintenance.actual_end_date = timezone.now()
        maintenance.maintenance_location = payload['service_location']
        maintenance.labor_cost = payload.get('labor_cost', maintenance.labor_cost)
        maintenance.other_cost = payload.get('other_cost', maintenance.other_cost)
        parts_cost = MaintenanceSparePartUsage.objects.filter(
            maintenance=maintenance,
        ).exclude(movement_type='returned_to_stock').aggregate(
            total=Sum('total_cost')
        )['total'] or Decimal('0')
        maintenance.parts_cost = parts_cost
        maintenance.calculate_total_cost()
        if maintenance.type == 'oil_change':
            maintenance.oil_liters = payload['oil_liters']
        if 'service_center' in payload:
            maintenance.service_center = payload['service_center']
        update_fields = [
            'status', 'actual_end_date', 'maintenance_location',
            'parts_cost', 'labor_cost', 'other_cost', 'total_cost', 'updated_at',
        ]
        if maintenance.type == 'oil_change':
            update_fields.append('oil_liters')
        if 'service_center' in payload:
            update_fields.append('service_center')
        maintenance.save(update_fields=update_fields)

        vehicle = maintenance.vehicle
        if not Maintenance.objects.filter(
            vehicle=vehicle,
            status='in_progress',
        ).exclude(pk=maintenance.pk).exists():
            if vehicle.status == 'maintenance':
                vehicle.status = 'in_garage'
                vehicle.save(update_fields=['status', 'updated_at'])
                from apps.vehicles.models import VehicleStatusHistory
                VehicleStatusHistory.objects.create(
                    vehicle=vehicle,
                    status='in_garage',
                    changed_by=request.user,
                    notes=f'خروج المركبة من الصيانة وتسوية التقرير #{maintenance.id}',
                )
        MaintenanceOrder.objects.filter(maintenance=maintenance).update(
            status='completed',
            estimated_cost=maintenance.total_cost,
            updated_at=timezone.now(),
        )
        MaintenanceRequest.objects.filter(maintenance=maintenance).exclude(
            status='cancelled'
        ).update(status='completed', updated_at=timezone.now())

        if maintenance.type == 'oil_change' and maintenance.oil_type:
            OilChange.objects.update_or_create(
                maintenance=maintenance,
                defaults={
                    'vehicle': vehicle,
                    'oil_type': maintenance.oil_type,
                    'change_date': maintenance.actual_end_date,
                    'odometer_at_change': maintenance.odometer_at_change,
                    'liters': maintenance.oil_liters,
                    'cost': maintenance.total_cost,
                    'performed_by': payload['performed_by'],
                },
            )
            from apps.settings.models import VehicleOilLevel

            oil_level, _ = VehicleOilLevel.objects.select_for_update().get_or_create(
                vehicle=vehicle,
                oil_type=maintenance.oil_type,
            )
            oil_level.current_liters = maintenance.oil_liters
            oil_level.last_refill_date = maintenance.actual_end_date
            oil_level.last_refill_amount = maintenance.oil_liters
            oil_level.last_refill_odometer = maintenance.odometer_at_change
            oil_level.save()

        removed_parts = maintenance.removed_parts.select_related(
            'spare_part', 'return_warehouse', 'service_center'
        ).all()
        replacement_outcomes = []
        for removed in removed_parts:
            part_name = removed.spare_part.name
            if removed.status == 'scrapped':
                outcome = 'هالك'
            elif removed.status in {'reconditioning', 'reconditioned'}:
                outcome = 'إصلاح/تجديد'
            elif removed.status == 'returned_to_stock':
                outcome = f'عودة للمخزن{(": " + removed.return_warehouse.name) if removed.return_warehouse else ""}'
            elif removed.status == 'installed_after_repair':
                outcome = 'إعادة تركيب'
            else:
                outcome = 'بانتظار الفحص'
            replacement_outcomes.append(f'{part_name} × {removed.quantity}: {outcome}')
        replacement_summary = '؛ '.join(replacement_outcomes)
        reported_parts = payload.get('parts_replaced', '').strip()
        if replacement_summary:
            reported_parts = f'{reported_parts} — مصير القطع المستبدلة: {replacement_summary}' if reported_parts else replacement_summary

        maintenance_report = MaintenanceReport.objects.filter(maintenance=maintenance).first()
        if maintenance_report:
            maintenance_report.maintenance_type = maintenance.type
            maintenance_report.parts_cost = maintenance.parts_cost
            maintenance_report.labor_cost = maintenance.labor_cost
            maintenance_report.other_cost = maintenance.other_cost
            maintenance_report.total_cost = maintenance.total_cost
            maintenance_report.performed_by = payload['performed_by']
            maintenance_report.service_location = payload['service_location']
            maintenance_report.results_summary = payload['results_summary']
            maintenance_report.parts_replaced = reported_parts or maintenance_report.parts_replaced
            maintenance_report.defects_fixed = payload.get('defects_fixed', maintenance_report.defects_fixed)
            maintenance_report.notes = payload.get('notes', maintenance_report.notes)
            maintenance_report.cost_responsibility = payload.get('cost_responsibility', maintenance_report.cost_responsibility)
            maintenance_report.is_completed = True
            maintenance_report.completed_at = timezone.now()
            maintenance_report.save()
        else:
            maintenance_report = MaintenanceReport.objects.create(
                maintenance=maintenance,
                vehicle=maintenance.vehicle,
                maintenance_type=maintenance.type,
                parts_cost=maintenance.parts_cost,
                labor_cost=maintenance.labor_cost,
                other_cost=maintenance.other_cost,
                total_cost=maintenance.total_cost,
                performed_by=payload['performed_by'],
                service_location=payload['service_location'],
                results_summary=payload['results_summary'],
                parts_replaced=replacement_summary or payload.get('parts_replaced', ''),
                defects_fixed=payload.get('defects_fixed', ''),
                notes=payload.get('notes', ''),
                cost_responsibility=payload.get('cost_responsibility', 'garage'),
                is_completed=True,
                completed_at=timezone.now(),
                created_by=request.user,
            )

    return Response({
        'maintenance': MaintenanceSerializer(maintenance).data,
        'report': MaintenanceReportSerializer(maintenance_report).data,
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def maintenance_dashboard(request):
    """لوحة معلومات الصيانة"""
    today = timezone.now().date()
    
    # العمليات المعلقة
    pending = Maintenance.objects.filter(status='pending').count()
    in_progress = Maintenance.objects.filter(status='in_progress').count()
    open_requests = MaintenanceRequest.objects.filter(status__in=['submitted', 'approved', 'in_progress']).count()
    open_orders = MaintenanceOrder.objects.filter(status__in=['draft', 'approved', 'waiting_parts', 'in_progress']).count()
    
    # التكاليف هذا الشهر
    this_month_cost = MaintenanceReport.objects.filter(
        created_at__year=today.year,
        created_at__month=today.month
    ).aggregate(Sum('total_cost'))['total_cost__sum'] or 0
    
    # المركبات قيد الصيانة
    vehicles_in_maintenance = Maintenance.objects.filter(
        status='in_progress'
    ).values('vehicle__plate_number', 'vehicle__id', 'type', 'start_date').distinct()
    
    # أنواع الصيانة الأكثر شيوعاً
    top_maintenance_types = Maintenance.objects.values('type').annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    # فنيو الصيانة المشغولون
    busy_technicians = Maintenance.objects.filter(
        status='in_progress',
        assigned_technician__isnull=False
    ).values('assigned_technician__user__first_name', 'assigned_technician__specialization').annotate(
        count=Count('id')
    )

    latest_oil_changes = _latest_oil_changes_by_vehicle()

    health_attention = []
    health_counts = {'urgent': 0, 'soon': 0, 'healthy': 0}
    active_vehicles = Vehicle.objects.exclude(status='retired').order_by('plate_number')
    active_maintenance_vehicle_ids = set(
        Maintenance.objects.filter(status__in=['pending', 'in_progress']).values_list('vehicle_id', flat=True)
    )

    for vehicle in active_vehicles:
        latest_oil = latest_oil_changes.get(vehicle.id)
        reasons = []
        km_until_change = None
        next_change_at_km = None
        if latest_oil and latest_oil.next_change_at_km:
            next_change_at_km = latest_oil.next_change_at_km
            km_until_change = next_change_at_km - vehicle.current_mileage
            if km_until_change < 0:
                reasons.append('تغيير الزيت متجاوز')
            elif km_until_change <= 500:
                reasons.append('موعد تغيير الزيت قريب')

        if vehicle.condition_status == 'poor':
            reasons.append('حالة السيارة سيئة')
        elif vehicle.condition_status == 'fair':
            reasons.append('حالة السيارة متوسطة')
        if vehicle.id in active_maintenance_vehicle_ids:
            reasons.append('لديها صيانة مفتوحة')

        urgent = (km_until_change is not None and km_until_change <= 0) or vehicle.condition_status == 'poor' or vehicle.id in active_maintenance_vehicle_ids
        soon = bool(reasons) and not urgent
        level = 'urgent' if urgent else 'soon' if soon else 'healthy'
        health_counts[level] += 1
        if level != 'healthy':
            health_attention.append({
                'vehicle_id': vehicle.id,
                'plate_number': vehicle.plate_number,
                'make': vehicle.make,
                'model': vehicle.model,
                'status': level,
                'reasons': reasons,
                'current_mileage': vehicle.current_mileage,
                'next_change_at_km': next_change_at_km,
                'km_until_change': km_until_change,
                'condition_status': vehicle.condition_status,
                'vehicle_status': vehicle.status,
            })

    health_attention.sort(key=lambda item: 0 if item['status'] == 'urgent' else 1)
    
    return Response({
        'pending_maintenance': pending,
        'in_progress_maintenance': in_progress,
        'open_requests': open_requests,
        'open_orders': open_orders,
        'this_month_cost': float(this_month_cost),
        'vehicles_in_maintenance': list(vehicles_in_maintenance),
        'top_maintenance_types': list(top_maintenance_types),
        'busy_technicians': list(busy_technicians),
        'health_summary': {
            **health_counts,
            'vehicles_needing_attention': health_attention,
        },
    })
