from rest_framework import generics, permissions, status, viewsets, filters
from rest_framework.decorators import action
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from datetime import timedelta
import json
from .models import Report, ReportDefinition, ReportExecution, EntityDocument, EntityDocumentVersion, EntityTimelineEvent, EntityComplianceRecord, AuditLog, Notification
from .serializers import ReportSerializer, ReportDefinitionSerializer, ReportExecutionSerializer, EntityDocumentSerializer, EntityDocumentVersionSerializer, EntityTimelineEventSerializer, EntityComplianceRecordSerializer, AuditLogSerializer, NotificationSerializer
from django_filters.rest_framework import DjangoFilterBackend
from django.contrib.contenttypes.models import ContentType
from apps.journeys.models import Journey, Leg
from apps.authentication.models import DriverProfile
from apps.vehicles.models import Vehicle
from apps.spare_parts.models import StockAlert
from apps.branches.models import Branch, CustodyTransaction
from .export_utils import export_csv, export_pdf, export_xlsx


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def export_report(request):
    payload = request.data or {}
    title = str(payload.get('title') or 'تقرير')
    headers = payload.get('headers') or []
    rows = payload.get('rows') or []
    export_format = str(payload.get('format') or 'xlsx').lower()
    normalized_rows = [
        [row.get(header) if isinstance(row, dict) else '' for header in headers]
        for row in rows
    ]
    if export_format == 'pdf':
        return export_pdf(title, headers, normalized_rows)
    if export_format == 'csv':
        return export_csv(title, headers, normalized_rows)
    return export_xlsx(title, headers, normalized_rows)

class ReportListCreateView(generics.ListCreateAPIView):
    queryset = Report.objects.select_related('generated_by').all()
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]


class ReportDefinitionViewSet(viewsets.ModelViewSet):
    queryset = ReportDefinition.objects.select_related('created_by').all()
    serializer_class = ReportDefinitionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['report_type', 'status']
    search_fields = ['name', 'code', 'description']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def execute(self, request, pk=None):
        definition = self.get_object()
        if definition.status != 'active':
            return Response({'detail': 'لا يمكن تشغيل تقرير مؤرشف'}, status=status.HTTP_400_BAD_REQUEST)
        filters_snapshot = request.data.get('filters', definition.filters)
        output_format = request.data.get('output_format', 'json')
        if output_format not in dict(ReportExecution.FORMAT_CHOICES):
            return Response({'detail': 'صيغة الإخراج غير مدعومة'}, status=status.HTTP_400_BAD_REQUEST)
        execution = ReportExecution.objects.create(
            definition=definition,
            executed_by=request.user,
            filters_snapshot=filters_snapshot,
            output_format=output_format,
            status='completed',
            result_snapshot={
                'report_type': definition.report_type,
                'filters': filters_snapshot,
                'columns': definition.columns,
                'grouping': definition.grouping,
                'sorting': definition.sorting,
            },
            completed_at=timezone.now(),
        )
        return Response(ReportExecutionSerializer(execution).data, status=status.HTTP_201_CREATED)


class ReportExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ReportExecution.objects.select_related('definition', 'executed_by').all()
    serializer_class = ReportExecutionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['definition', 'executed_by', 'status', 'output_format']


class EntityDocumentViewSet(viewsets.ModelViewSet):
    queryset = EntityDocument.objects.select_related('content_type', 'uploaded_by').all()
    serializer_class = EntityDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['document_type', 'content_type', 'object_id']
    search_fields = ['title', 'document_number']

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

    @action(detail=False, methods=['get'])
    def expiring(self, request):
        horizon = timezone.now().date() + timedelta(days=int(request.query_params.get('days', 30)))
        documents = self.get_queryset().filter(expires_at__isnull=False, expires_at__lte=horizon)
        return Response(self.get_serializer(documents, many=True).data)


class EntityDocumentVersionViewSet(viewsets.ModelViewSet):
    queryset = EntityDocumentVersion.objects.select_related('document', 'created_by', 'approved_by').all()
    serializer_class = EntityDocumentVersionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['document', 'status']

    def perform_create(self, serializer):
        document_id = serializer.validated_data['document'].id
        latest = EntityDocumentVersion.objects.filter(document_id=document_id).order_by('-version').first()
        serializer.save(created_by=self.request.user, version=(latest.version + 1 if latest else 1))

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        with transaction.atomic():
            version = self.get_object()
            if version.status == 'approved':
                return Response({'detail': 'الإصدار معتمد بالفعل'}, status=status.HTTP_400_BAD_REQUEST)
            EntityDocumentVersion.objects.filter(document=version.document).exclude(pk=version.pk).exclude(status='superseded').update(status='superseded')
            version.status = 'approved'
            version.approved_by = request.user
            version.approved_at = timezone.now()
            version.save(update_fields=['status', 'approved_by', 'approved_at'])
        return Response(self.get_serializer(version).data)


class EntityTimelineEventViewSet(viewsets.ModelViewSet):
    queryset = EntityTimelineEvent.objects.select_related('content_type', 'actor').all()
    serializer_class = EntityTimelineEventSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['event_type', 'content_type', 'object_id']

    def perform_create(self, serializer):
        serializer.save(actor=self.request.user)


class EntityComplianceRecordViewSet(viewsets.ModelViewSet):
    queryset = EntityComplianceRecord.objects.select_related('content_type', 'checked_by', 'reference_document').all()
    serializer_class = EntityComplianceRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'content_type', 'object_id', 'requirement_code']
    search_fields = ['title', 'requirement_code']

    def perform_create(self, serializer):
        serializer.save(checked_by=self.request.user)

    @action(detail=False, methods=['get'])
    def due(self, request):
        records = self.get_queryset().filter(status__in=['due_soon', 'expired'])
        return Response(self.get_serializer(records, many=True).data)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related('user').all()
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['user', 'action', 'entity_type', 'entity_id']
    search_fields = ['entity_type', 'device']


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['notification_type', 'priority', 'read_at']

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).all()

    @action(detail=False, methods=['get'])
    def unread(self, request):
        return Response(self.get_serializer(self.get_queryset().filter(read_at__isnull=True), many=True).data)

    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.read_at = timezone.now()
        notification.save(update_fields=['read_at'])
        return Response(self.get_serializer(notification).data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def entity_overview(request):
    """حزمة E7 الأساسية لكيان واحد عبر كل الوحدات."""
    entity_type = request.query_params.get('entity_type', '').lower()
    object_id = request.query_params.get('object_id')
    if not entity_type or not object_id:
        return Response({'detail': 'entity_type و object_id مطلوبان'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        content_type = ContentType.objects.get(model=entity_type)
        entity = content_type.get_object_for_this_type(pk=object_id)
    except (ContentType.DoesNotExist, content_type.model_class().DoesNotExist if 'content_type' in locals() else Exception):
        return Response({'detail': 'الكيان غير موجود'}, status=status.HTTP_404_NOT_FOUND)

    documents = EntityDocument.objects.filter(content_type=content_type, object_id=object_id)
    events = EntityTimelineEvent.objects.filter(content_type=content_type, object_id=object_id)
    compliance = EntityComplianceRecord.objects.filter(content_type=content_type, object_id=object_id)
    response_data = {
        'entity': {
            'type': content_type.model,
            'id': entity.pk,
            'label': str(entity),
        },
        'profile': {'available': True},
        'operations': {'available': True},
        'finance': {'available': True},
        'documents': EntityDocumentSerializer(documents, many=True).data,
        'timeline': EntityTimelineEventSerializer(events, many=True).data,
        'reports': {'available': True},
        'compliance': EntityComplianceRecordSerializer(compliance, many=True).data,
    }

    if isinstance(entity, Journey):
        settlement_event = events.filter(event_type='custody.settled').first()
        receipt = documents.filter(document_type='receipt').first()
        audit_logs = AuditLog.objects.filter(
            entity_type='journey.custody_settlement',
            entity_id=entity.pk,
        )
        response_data['custody_settlement'] = {
            'journey_status': entity.status,
            'event': EntityTimelineEventSerializer(settlement_event).data if settlement_event else None,
            'receipt': EntityDocumentSerializer(receipt).data if receipt else None,
            'audit': AuditLogSerializer(audit_logs, many=True).data,
        }

    return Response(response_data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def control_center_dashboard(request):
    """لوحة التحكم المركزية لمؤشرات التقارير والتنبيهات والتدقيق."""
    now = timezone.now()
    last_24h = now - timedelta(hours=24)

    total_reports = ReportDefinition.objects.filter(status='active').count()
    total_documents = EntityDocument.objects.count()
    unread_notifications = Notification.objects.filter(user=request.user, read_at__isnull=True).count()
    audit_events_24h = AuditLog.objects.filter(created_at__gte=last_24h).count()
    expiring_documents = EntityDocument.objects.filter(
        expires_at__isnull=False,
        expires_at__lte=(now.date() + timedelta(days=30))
    ).count()

    recent_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    recent_audit = AuditLog.objects.filter(user=request.user).order_by('-created_at')[:5]

    return Response({
        'kpis': {
            'total_reports': total_reports,
            'total_documents': total_documents,
            'unread_notifications': unread_notifications,
            'audit_events_24h': audit_events_24h,
            'expiring_documents': expiring_documents,
        },
        'recent_notifications': NotificationSerializer(recent_notifications, many=True).data,
        'recent_audit': AuditLogSerializer(recent_audit, many=True).data,
        'summary': {
            'generated_by_user': request.user.username,
            'as_of': now.isoformat(),
        },
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def journey_summary_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    status_filter = request.query_params.get('status')
    
    journeys = Journey.objects.all()
    
    if start_date:
        journeys = journeys.filter(start_date__gte=start_date)
    if end_date:
        journeys = journeys.filter(start_date__lte=end_date)
    if status_filter:
        journeys = journeys.filter(status=status_filter)
    
    total_journeys = journeys.count()
    completed_journeys = journeys.filter(status='completed').count()
    total_distance = journeys.aggregate(total=Sum('total_distance'))['total'] or 0
    total_fuel_cost = journeys.aggregate(total=Sum('total_fuel_cost'))['total'] or 0
    total_salaries = sum(journey.total_salaries for journey in journeys)
    
    return Response({
        'total_journeys': total_journeys,
        'completed_journeys': completed_journeys,
        'completion_rate': (completed_journeys / total_journeys * 100) if total_journeys > 0 else 0,
        'total_distance': total_distance,
        'total_fuel_cost': total_fuel_cost,
        'total_salaries': total_salaries,
        'average_distance_per_journey': total_distance / total_journeys if total_journeys > 0 else 0,
    })

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def driver_performance_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    journeys = Journey.objects.filter(status='completed')
    
    if start_date:
        journeys = journeys.filter(start_date__gte=start_date)
    if end_date:
        journeys = journeys.filter(start_date__lte=end_date)
    
    driver_stats = {}
    for journey in journeys:
        driver_id = journey.driver.id
        if driver_id not in driver_stats:
            driver_stats[driver_id] = {
                'driver_name': journey.driver.username,
                'total_journeys': 0,
                'total_distance': 0,
                'total_salary': 0,
                'total_fuel_cost': 0,
                'total_expenses': 0,
                'average_salary_per_journey': 0,
            }
        
        stats = driver_stats[driver_id]
        stats['total_journeys'] += 1
        stats['total_distance'] += journey.total_distance
        stats['total_salary'] += journey.total_salaries
        stats['total_fuel_cost'] += journey.total_fuel_cost
        stats['total_expenses'] += journey.total_expenses
        
        if stats['total_journeys'] > 0:
            stats['average_salary_per_journey'] = stats['total_salary'] / stats['total_journeys']
    
    return Response(list(driver_stats.values()))

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_usage_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    journeys = Journey.objects.filter(status='completed').select_related(
        'vehicle',
    ).prefetch_related('legs')
    
    if start_date:
        journeys = journeys.filter(start_date__gte=start_date)
    if end_date:
        journeys = journeys.filter(start_date__lte=end_date)
    
    vehicle_stats = {}
    for journey in journeys:
        vehicle_id = journey.vehicle.id
        if vehicle_id not in vehicle_stats:
            vehicle_stats[vehicle_id] = {
                'vehicle_plate': journey.vehicle.plate_number,
                'vehicle_make': journey.vehicle.make,
                'vehicle_model': journey.vehicle.model,
                'total_journeys': 0,
                'total_distance': 0,
                'measured_distance': 0,
                'total_fuel_cost': 0,
                'total_fuel_liters': Decimal('0'),
                'fuel_efficiency': 0,
                'fuel_liters_per_100km': 0,
            }
        
        stats = vehicle_stats[vehicle_id]
        stats['total_journeys'] += 1
        stats['total_distance'] += journey.total_distance
        stats['total_fuel_cost'] += journey.total_fuel_cost
        measured_legs = [
            leg for leg in journey.legs.all()
            if leg.distance_km > 0 and leg.fuel_liters > 0
        ]
        stats['measured_distance'] += sum(leg.distance_km for leg in measured_legs)
        stats['total_fuel_liters'] += sum(
            (leg.fuel_liters for leg in measured_legs),
            Decimal('0'),
        )

    for stats in vehicle_stats.values():
        if stats['total_fuel_liters'] > 0 and stats['measured_distance'] > 0:
            stats['fuel_efficiency'] = float(
                Decimal(stats['measured_distance']) / stats['total_fuel_liters']
            )
            stats['fuel_liters_per_100km'] = float(
                stats['total_fuel_liters'] * Decimal('100') / Decimal(stats['measured_distance'])
            )

    return Response(list(vehicle_stats.values()))


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def route_fuel_efficiency_report(request):
    legs = Leg.objects.select_related(
        'route',
        'company',
        'journey__vehicle',
        'journey__driver',
    ).filter(
        journey__status='completed',
        route__isnull=False,
        journey__vehicle__isnull=False,
        journey__driver__isnull=False,
        distance_km__gt=0,
        fuel_liters__gt=0,
    )

    start_value = request.query_params.get('start_date')
    end_value = request.query_params.get('end_date')
    start_date = parse_date(start_value) if start_value else None
    end_date = parse_date(end_value) if end_value else None
    if start_value and not start_date:
        return Response(
            {'start_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if end_value and not end_date:
        return Response(
            {'end_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if start_date:
        legs = legs.filter(leg_date__gte=start_date)
    if end_date:
        legs = legs.filter(leg_date__lte=end_date)

    for query_param, field in (
        ('route', 'route_id'),
        ('vehicle', 'journey__vehicle_id'),
        ('driver', 'journey__driver_id'),
    ):
        value = request.query_params.get(query_param)
        if value:
            if not value.isdigit():
                return Response(
                    {query_param: 'يجب أن تكون القيمة رقمًا صحيحًا'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            legs = legs.filter(**{field: value})

    grouped = {}
    for leg in legs:
        journey = leg.journey
        key = (leg.route_id, journey.vehicle_id, journey.driver_id)
        row = grouped.setdefault(key, {
            'route_id': leg.route_id,
            'route_name': f'{leg.route.from_location} → {leg.route.to_location}',
            'company_name': leg.company.name if leg.company_id else '',
            'vehicle_id': journey.vehicle_id,
            'vehicle_plate': journey.vehicle.plate_number,
            'vehicle_make': journey.vehicle.make,
            'vehicle_model': journey.vehicle.model,
            'driver_id': journey.driver_id,
            'driver_name': journey.driver.get_full_name() or journey.driver.username,
            'journey_ids': set(),
            'leg_count': 0,
            'total_distance': 0,
            'total_fuel_liters': Decimal('0'),
        })
        row['journey_ids'].add(journey.id)
        row['leg_count'] += 1
        row['total_distance'] += leg.distance_km
        row['total_fuel_liters'] += leg.fuel_liters

    results = []
    for row in grouped.values():
        liters = row.pop('total_fuel_liters')
        distance = row['total_distance']
        row['journey_count'] = len(row.pop('journey_ids'))
        row['total_fuel_liters'] = float(liters)
        row['km_per_liter'] = float(Decimal(distance) / liters)
        row['liters_per_100km'] = float(liters * Decimal('100') / Decimal(distance))
        results.append(row)

    return Response(sorted(
        results,
        key=lambda item: (
            item['route_name'],
            item['vehicle_plate'],
            item['driver_name'],
        ),
    ))


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_maintenance_cost_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    filters = Q()

    for parameter, value in (('start_date', start_date), ('end_date', end_date)):
        if value and not parse_date(value):
            return Response(
                {'detail': f'صيغة {parameter} غير صحيحة؛ استخدم YYYY-MM-DD'},
                status=status.HTTP_400_BAD_REQUEST,
            )
    if start_date and end_date and start_date > end_date:
        return Response(
            {'detail': 'تاريخ البداية يجب أن يسبق أو يساوي تاريخ النهاية'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if start_date:
        filters &= Q(maintenance_records__start_date__date__gte=start_date)
    if end_date:
        filters &= Q(maintenance_records__start_date__date__lte=end_date)

    vehicles = Vehicle.objects.select_related('branch')
    branch_id = request.query_params.get('branch_id')
    if branch_id:
        if not branch_id.isdigit():
            return Response(
                {'detail': 'رقم الفرع غير صحيح'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        vehicles = vehicles.filter(branch_id=branch_id)
    vehicles = vehicles.annotate(
        maintenance_count=Count('maintenance_records', filter=filters),
        total_maintenance_cost=Sum('maintenance_records__total_cost', filter=filters),
        parts_cost=Sum('maintenance_records__parts_cost', filter=filters),
        labor_cost=Sum('maintenance_records__labor_cost', filter=filters),
        other_cost=Sum('maintenance_records__other_cost', filter=filters),
    ).order_by('-total_maintenance_cost', 'plate_number')

    return Response([
        {
            'vehicle_id': vehicle.id,
            'vehicle_plate': vehicle.plate_number,
            'vehicle_make': vehicle.make,
            'vehicle_model': vehicle.model,
            'vehicle_make': vehicle.make,
            'vehicle_model': vehicle.model,
            'branch_name': vehicle.branch.name,
            'maintenance_count': vehicle.maintenance_count,
            'parts_cost': vehicle.parts_cost or Decimal('0.00'),
            'labor_cost': vehicle.labor_cost or Decimal('0.00'),
            'other_cost': vehicle.other_cost or Decimal('0.00'),
            'total_maintenance_cost': vehicle.total_maintenance_cost or Decimal('0.00'),
        }
        for vehicle in vehicles
    ])


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def financial_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    journeys = Journey.objects.filter(status='completed')
    
    if start_date:
        journeys = journeys.filter(start_date__gte=start_date)
    if end_date:
        journeys = journeys.filter(start_date__lte=end_date)
    
    total_income = 0
    total_expenses = 0
    expense_breakdown = {
        'fuel': 0,
        'salaries': 0,
        'expenses': 0,
        'advances': 0,
        'night_allowance': 0,
        'maintenance': 0,
    }
    
    for journey in journeys:
        # Income from company trips (office gets the money)
        company_trips = journey.legs.filter(trip_type='company')
        for leg in company_trips:
            if leg.route:
                total_income += leg.route.fixed_salary
        
        # Expenses
        expense_breakdown['fuel'] += journey.total_fuel_cost
        expense_breakdown['salaries'] += journey.total_salaries
        expense_breakdown['expenses'] += journey.total_expenses
        expense_breakdown['advances'] += journey.total_advances
        expense_breakdown['night_allowance'] += journey.night_allowance_total
    
    rental_payments = RentalPayment.objects.filter(status='completed')
    if start_date:
        rental_payments = rental_payments.filter(payment_date__gte=start_date)
    if end_date:
        rental_payments = rental_payments.filter(payment_date__lte=end_date)
    rental_income = rental_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_income = Decimal(str(total_income or 0)) + Decimal(str(rental_income))

    maintenance_records = Maintenance.objects.filter(status='completed')
    if start_date:
        maintenance_records = maintenance_records.filter(actual_end_date__date__gte=start_date)
    if end_date:
        maintenance_records = maintenance_records.filter(actual_end_date__date__lte=end_date)
    expense_breakdown['maintenance'] = maintenance_records.aggregate(total=Sum('total_cost'))['total'] or Decimal('0.00')

    total_expenses = sum(Decimal(str(value or 0)) for value in expense_breakdown.values())
    net_profit = total_income - total_expenses
    
    return Response({
        'total_income': total_income,
        'rental_income': rental_income,
        'maintenance_expenses': expense_breakdown['maintenance'],
        'total_expenses': total_expenses,
        'net_profit': net_profit,
        'expense_breakdown': expense_breakdown,
        'profit_margin': (net_profit / total_income * 100) if total_income > 0 else 0,
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def branch_custody_report(request):
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    branch_id = request.query_params.get('branch_id')

    if not start_date or not end_date:
        return Response(
            {'detail': 'يجب تحديد تاريخ البداية والنهاية'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    from django.utils.dateparse import parse_date
    start = parse_date(start_date)
    end = parse_date(end_date)
    if start is None or end is None:
        return Response(
            {'detail': 'صيغة التاريخ غير صحيحة، استخدم YYYY-MM-DD'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if start > end:
        return Response(
            {'detail': 'تاريخ البداية يجب ألا يتجاوز تاريخ النهاية'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    branches = Branch.objects.all().order_by('name')
    if branch_id:
        if not branch_id.isdigit():
            return Response({'branch_id': ['معرّف الفرع غير صحيح']}, status=status.HTTP_400_BAD_REQUEST)
        branches = branches.filter(pk=branch_id)
        if not branches.exists():
            return Response({'branch_id': ['الفرع غير موجود']}, status=status.HTTP_404_NOT_FOUND)

    transactions = CustodyTransaction.objects.filter(
        branch__in=branches,
        created_at__date__gte=start,
        created_at__date__lte=end,
    ).select_related('branch', 'driver').order_by('-created_at', '-id')

    per_branch = {
        branch.pk: {
            'branch_id': branch.pk,
            'branch_name': branch.name,
            'branch_code': branch.code,
            'additions': Decimal('0'),
            'withdrawals': Decimal('0'),
            'refunds': Decimal('0'),
            'transaction_count': 0,
        }
        for branch in branches
    }
    total_additions = Decimal('0')
    total_withdrawals = Decimal('0')
    total_refunds = Decimal('0')
    for posting in transactions:
        summary = per_branch[posting.branch_id]
        summary['transaction_count'] += 1
        if posting.transaction_type == 'add':
            summary['additions'] += posting.amount
            total_additions += posting.amount
        elif posting.transaction_type == 'deduct':
            summary['withdrawals'] += posting.amount
            total_withdrawals += posting.amount
        elif posting.transaction_type == 'refund':
            summary['refunds'] += posting.amount
            total_refunds += posting.amount

    branch_summaries = [
        {
            **summary,
            'additions': str(summary['additions']),
            'withdrawals': str(summary['withdrawals']),
            'refunds': str(summary['refunds']),
            'net_change': str(summary['additions'] + summary['refunds'] - summary['withdrawals']),
        }
        for summary in per_branch.values()
    ]

    from apps.branches.serializers import CustodyTransactionSerializer
    return Response({
        'start_date': start.isoformat(),
        'end_date': end.isoformat(),
        'summary': {
            'additions': str(total_additions),
            'withdrawals': str(total_withdrawals),
            'refunds': str(total_refunds),
            'net_change': str(total_additions + total_refunds - total_withdrawals),
            'transaction_count': transactions.count(),
        },
        'branches': branch_summaries,
        'transactions': CustodyTransactionSerializer(transactions, many=True).data,
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def dashboard_stats(request):
    # Get counts for dashboard
    active_journeys = Journey.objects.filter(status='on_way').count()
    available_drivers = DriverProfile.objects.filter(status='available').count()
    available_vehicles = Vehicle.objects.filter(status='in_garage').count()
    
    # Get recent journeys
    recent_journeys = Journey.objects.order_by('-created_at')[:5]
    recent_journeys_data = []
    for journey in recent_journeys:
        recent_journeys_data.append({
            'id': journey.id,
            'journey_number': journey.journey_number,
            'driver_name': journey.driver.username,
            'vehicle_plate': journey.vehicle.plate_number,
            'status': journey.status,
            'start_date': journey.start_date,
        })
    
    # Get upcoming maintenance
    from apps.maintenance.models import Maintenance
    pending_maintenance = Maintenance.objects.filter(status='pending').count()
    broken_vehicles = Vehicle.objects.filter(status='broken').count()
    in_maintenance_vehicles = Vehicle.objects.filter(status='in_maintenance').count()
    today = timezone.now()
    due_maintenance_vehicles = Maintenance.objects.filter(
        expected_end_date__isnull=False,
        expected_end_date__lte=today,
        status__in=['pending', 'in_progress']
    ).values('vehicle').distinct().count()
    critical_stock_alerts = StockAlert.objects.filter(is_acknowledged=False, alert_type__in=['critical', 'out_of_stock']).count()
    low_stock_alerts = StockAlert.objects.filter(is_acknowledged=False, alert_type='low').count()
    active_stock_alerts = StockAlert.objects.filter(is_acknowledged=False).count()
    today_distance = Journey.objects.filter(start_date__date=timezone.now().date()).aggregate(total=Sum('total_distance'))['total'] or 0
    today_salaries = sum(journey.total_salaries for journey in Journey.objects.filter(start_date__date=timezone.now().date()))
    
    return Response({
        'active_journeys': active_journeys,
        'available_drivers': available_drivers,
        'available_vehicles': available_vehicles,
        'pending_maintenance': pending_maintenance,
        'broken_vehicles': broken_vehicles,
        'in_maintenance_vehicles': in_maintenance_vehicles,
        'due_maintenance_vehicles': due_maintenance_vehicles,
        'critical_stock_alerts': critical_stock_alerts,
        'low_stock_alerts': low_stock_alerts,
        'active_stock_alerts': active_stock_alerts,
        'today_distance': today_distance,
        'today_salaries': today_salaries,
        'recent_journeys': recent_journeys_data,
    })
