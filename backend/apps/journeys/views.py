import datetime
from decimal import Decimal

from rest_framework import generics, permissions, status, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db import transaction, models
from django.db.models import Sum
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.shortcuts import get_object_or_404
from .models import (
    Journey, Leg, TripCard, Advance, Expense, FuelStation, FuelTransaction,
    FuelStationPayment, JourneySettlement, AuditLog,
)
from .serializers import (
    JourneySerializer, CreateJourneySerializer, EndJourneySerializer,
    LegSerializer, TripCardSerializer, AdvanceSerializer, ExpenseSerializer, FuelTransactionSerializer,
    FuelStationSerializer, FuelStationPaymentSerializer, JourneySettlementSerializer
)
from .fuel_accounting import apply_station_credit_to_transaction


from apps.vehicles.models import Vehicle, VehicleStatusHistory, Trailer
from apps.authentication.models import User, DriverProfile
from apps.companies.models import Company, Route
from apps.branches.models import Branch
from apps.settings.models import SystemSettings
from apps.reports.export_utils import export_csv, export_pdf, export_xlsx


def _normalize_vehicle_status(vehicle_status):
    """Map legacy journey status values to the canonical vehicle status."""
    return 'maintenance' if vehicle_status == 'in_maintenance' else vehicle_status


def _update_vehicle_mileage_from_journey(journey):
    """تحديث عداد السيارة بناءً على المسافة الإجمالية للرحلات الفرعية."""
    vehicle = journey.vehicle
    total_distance = journey.legs.aggregate(total=Sum('distance_km'))['total'] or 0
    if total_distance:
        vehicle.current_mileage += int(total_distance)
        vehicle.save()


def _get_close_datetime(journey, close_date):
    start_date = timezone.localtime(journey.start_date).date()
    if close_date < start_date:
        raise serializers.ValidationError({'close_date': 'تاريخ الإغلاق لا يمكن أن يسبق تاريخ بداية الجولة'})
    if close_date > timezone.localdate():
        raise serializers.ValidationError({'close_date': 'تاريخ الإغلاق لا يمكن أن يكون في المستقبل'})
    return timezone.make_aware(datetime.datetime.combine(close_date, datetime.time.max))


def _create_custody_settlement_artifacts(*, journey, actor, request, source):
    settlement, _ = JourneySettlement.objects.get_or_create(journey=journey)
    settlement.recalculate()
    settlement.save(update_fields=[
        'driver_salary', 'night_allowance', 'custody_issued',
        'approved_expenses', 'custody_remaining', 'advances',
        'fuel_cost', 'driver_due', 'driver_debit', 'updated_at',
    ])

    if settlement.driver_due > 0 or settlement.driver_debit > 0:
        from apps.reports.models import Notification

        result_label = 'مستحق للسائق' if settlement.driver_due > 0 else 'رصيد على السائق'
        managers = User.objects.filter(
            is_active=True,
            role='manager',
            branch_manager_profile__managed_branch_id=journey.branch_id,
        )
        for manager in managers:
            Notification.objects.get_or_create(
                user=manager,
                notification_type='journey_custody_settlement_due',
                entity_type='journey',
                entity_id=journey.pk,
                defaults={
                    'title': f'تسوية عهدة غير متوازنة: {journey.journey_number}',
                    'message': (
                        f'{result_label}. '
                        f'للسائق: {settlement.driver_due:.2f} ج.م، '
                        f'على السائق: {settlement.driver_debit:.2f} ج.م.'
                    ),
                    'priority': 'high',
                },
            )

    from django.contrib.contenttypes.models import ContentType
    from apps.reports.models import AuditLog, EntityDocument, EntityTimelineEvent
    journey_content_type = ContentType.objects.get_for_model(journey)
    receipt, _ = EntityDocument.objects.get_or_create(
        document_number=f'CUSTODY-SETTLED-{journey.pk}',
        defaults={
            'title': f'Custody settlement receipt - {journey.journey_number}',
            'document_type': 'receipt',
            'content_type': journey_content_type,
            'object_id': journey.pk,
            'issued_at': journey.end_date.date(),
            'uploaded_by': actor,
            'notes': (
                f'Issued amount: {journey.total_custody:.2f}; '
                f'Settled amount: {journey.total_advance_remaining:.2f}; '
                f'Driver due amount: {journey.custody_refund:.2f}'
            ),
        },
    )
    EntityTimelineEvent.objects.get_or_create(
        event_type='custody.settled',
        content_type=journey_content_type,
        object_id=journey.pk,
        defaults={
            'title': f'Custody settled for journey {journey.journey_number}',
            'description': f'Custody settlement recorded for {journey.driver.username}',
            'occurred_at': journey.end_date,
            'actor': actor,
            'metadata': {
                'event_id': f'custody-settled-{journey.pk}',
                'source': source,
                'branch_id': journey.branch_id,
                'journey_id': journey.pk,
                'journey_number': journey.journey_number,
                'driver_id': journey.driver_id,
                'issued_amount': f'{journey.total_custody:.2f}',
                'settled_amount': f'{journey.total_advance_remaining:.2f}',
                'driver_due_amount': f'{journey.custody_refund:.2f}',
                'settlement_status': 'settled',
                'document_id': receipt.pk,
                'document_number': receipt.document_number,
            },
        },
    )
    from apps.reports.services import record_audit
    if not AuditLog.objects.filter(
        entity_type='journey.custody_settlement',
        entity_id=journey.pk,
    ).exists():
        record_audit(
            user=actor,
            action='approve',
            entity_type='journey.custody_settlement',
            entity_id=journey.pk,
            new_values={
                'journey_number': journey.journey_number,
                'document_id': receipt.pk,
                'document_number': receipt.document_number,
                'issued_amount': f'{journey.total_custody:.2f}',
                'settled_amount': f'{journey.total_advance_remaining:.2f}',
                'driver_due_amount': f'{journey.custody_refund:.2f}',
            },
            request=request,
        )
    return receipt

class JourneyListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        queryset = Journey.objects.select_related('driver', 'vehicle', 'branch', 'created_by').prefetch_related('legs', 'advances')
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CreateJourneySerializer
        return JourneySerializer

class JourneyDetailView(generics.RetrieveUpdateAPIView):
    queryset = Journey.objects.select_related('driver', 'vehicle', 'branch', 'created_by').prefetch_related('legs', 'advances')
    serializer_class = JourneySerializer
    permission_classes = [permissions.IsAuthenticated]


class FuelTransactionListCreateView(generics.ListCreateAPIView):
    serializer_class = FuelTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return FuelTransaction.objects.select_related('vehicle', 'leg', 'created_by').filter(journey_id=self.kwargs['journey_id'])

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['journey'] = get_object_or_404(Journey, pk=self.kwargs['journey_id'])
        return context

    def perform_create(self, serializer):
        transaction_record = serializer.save()
        transaction_record.journey.recalculate_totals()
        if hasattr(transaction_record.journey, 'settlement'):
            transaction_record.journey.settlement.recalculate()
            transaction_record.journey.settlement.save()


class FuelStationListCreateView(generics.ListCreateAPIView):
    serializer_class = FuelStationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = FuelStation.objects.prefetch_related('fuel_transactions', 'payments').all()
        if self.request.query_params.get('active') == 'true':
            queryset = queryset.filter(is_active=True)
        station_type = self.request.query_params.get('station_type')
        if station_type in {'contracted', 'roadside'}:
            queryset = queryset.filter(station_type=station_type)
        return queryset


class FuelStationDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = FuelStationSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = FuelStation.objects.all()


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def fuel_station_ledger(request):
    station_id = request.query_params.get('station')
    if not station_id:
        return Response({'station': 'حدد محطة الوقود'}, status=status.HTTP_400_BAD_REQUEST)
    station = get_object_or_404(FuelStation, pk=station_id)
    period = request.query_params.get('period')
    if period:
        try:
            year, month = (int(value) for value in period.split('-', maxsplit=1))
            period_start = datetime.date(year, month, 1)
            if month == 12:
                period_end = datetime.date(year + 1, 1, 1)
            else:
                period_end = datetime.date(year, month + 1, 1)
        except (TypeError, ValueError):
            return Response(
                {'period': 'صيغة الفترة يجب أن تكون YYYY-MM'},
                status=status.HTTP_400_BAD_REQUEST,
            )
    else:
        today = timezone.localdate()
        period_start = datetime.date(today.year, today.month, 1)
        period_end = (
            datetime.date(today.year + 1, 1, 1)
            if today.month == 12
            else datetime.date(today.year, today.month + 1, 1)
        )

    transactions = FuelTransaction.objects.filter(station=station)
    payments = FuelStationPayment.objects.filter(station=station)
    period_transactions = transactions.filter(
        payment_date__gte=period_start,
        payment_date__lt=period_end,
    )
    period_payments = payments.filter(
        payment_date__gte=period_start,
        payment_date__lt=period_end,
    )

    opening_purchases = transactions.filter(
        payment_date__lt=period_start,
    ).aggregate(total=Sum('total'))['total'] or Decimal('0')
    opening_paid_at_purchase = transactions.filter(
        payment_date__lt=period_start,
    ).aggregate(total=Sum('amount_paid_at_purchase'))['total'] or Decimal('0')
    opening_station_payments = payments.filter(
        payment_date__lt=period_start,
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

    period_purchase_total = period_transactions.aggregate(total=Sum('total'))['total'] or Decimal('0')
    period_paid_at_purchase = period_transactions.aggregate(
        total=Sum('amount_paid_at_purchase'),
    )['total'] or Decimal('0')
    period_station_payments = period_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    opening_balance = opening_purchases - opening_paid_at_purchase - opening_station_payments
    deferred_purchases = period_purchase_total - period_paid_at_purchase
    closing_balance = opening_balance + deferred_purchases - period_station_payments

    return Response({
        'station': FuelStationSerializer(station).data,
        'period': period_start.strftime('%Y-%m'),
        'opening_balance': opening_balance,
        'period_purchases': period_purchase_total,
        'period_paid_at_purchase': period_paid_at_purchase,
        'period_deferred_purchases': deferred_purchases,
        'period_station_payments': period_station_payments,
        'closing_balance': closing_balance,
        'outstanding_balance': max(Decimal('0'), closing_balance),
        'credit_balance': max(Decimal('0'), -closing_balance),
        'transactions': FuelTransactionSerializer(
            period_transactions.select_related('journey', 'vehicle', 'station', 'created_by', 'leg')
            .prefetch_related('payment_allocations'),
            many=True,
        ).data,
        'payments': FuelStationPaymentSerializer(
            period_payments.select_related('station', 'created_by').prefetch_related('allocations'),
            many=True,
        ).data,
    })


class FuelStationPaymentListCreateView(generics.ListCreateAPIView):
    serializer_class = FuelStationPaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = FuelStationPayment.objects.select_related('station', 'created_by').all()
        station_id = self.request.query_params.get('station')
        if station_id:
            queryset = queryset.filter(station_id=station_id)
        start_value = self.request.query_params.get('start_date')
        end_value = self.request.query_params.get('end_date')
        start_date = parse_date(start_value) if start_value else None
        end_date = parse_date(end_value) if end_value else None
        if start_value and not start_date:
            raise serializers.ValidationError({'start_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'})
        if end_value and not end_date:
            raise serializers.ValidationError({'end_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'})
        if start_date:
            queryset = queryset.filter(payment_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(payment_date__lte=end_date)
        return queryset


class FuelAccountingTransactionListView(generics.ListAPIView):
    serializer_class = FuelTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = FuelTransaction.objects.select_related(
            'station', 'journey', 'vehicle', 'created_by',
        ).all()
        station_id = self.request.query_params.get('station')
        if station_id:
            queryset = queryset.filter(station_id=station_id)
        elif self.request.query_params.get('unassigned') == 'true':
            queryset = queryset.filter(station__isnull=True)
        start_value = self.request.query_params.get('start_date')
        end_value = self.request.query_params.get('end_date')
        start_date = parse_date(start_value) if start_value else None
        end_date = parse_date(end_value) if end_value else None
        if start_value and not start_date:
            raise serializers.ValidationError({'start_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'})
        if end_value and not end_date:
            raise serializers.ValidationError({'end_date': 'صيغة التاريخ يجب أن تكون YYYY-MM-DD'})
        if start_date:
            queryset = queryset.filter(payment_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(payment_date__lte=end_date)
        return queryset


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def assign_fuel_station(request, transaction_id):
    station_id = request.data.get('station')
    if not station_id:
        return Response({'station': 'حدد محطة الوقود'}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        fuel_transaction = get_object_or_404(
            FuelTransaction.objects.select_for_update(),
            pk=transaction_id,
        )
        station = get_object_or_404(
            FuelStation.objects.select_for_update(),
            pk=station_id,
            is_active=True,
        )
        fuel_transaction.station = station
        fuel_transaction.station_name = station.name
        fuel_transaction.save(update_fields=['station', 'station_name'])
        apply_station_credit_to_transaction(fuel_transaction)

    return Response(FuelTransactionSerializer(fuel_transaction).data)


@api_view(['GET', 'POST'])
@permission_classes([permissions.IsAuthenticated])
def journey_settlement(request, journey_id):
    journey = get_object_or_404(Journey.objects.select_related('driver'), pk=journey_id)
    settlement, created = JourneySettlement.objects.get_or_create(journey=journey)
    requested_status = request.data.get('status', 'approved') if request.method == 'POST' else None
    if request.method == 'POST' and requested_status not in ('approved', 'paid', 'carried_forward'):
        return Response({'error': 'حالة التسوية غير صالحة'}, status=status.HTTP_400_BAD_REQUEST)
    if settlement.status in ('paid', 'carried_forward') and request.method == 'POST':
        return Response({'error': 'لا يمكن تعديل تسوية نهائية'}, status=status.HTTP_400_BAD_REQUEST)
    if settlement.status == 'approved' and requested_status != 'paid' and request.method == 'POST':
        return Response({'error': 'التسوية معتمدة بالفعل'}, status=status.HTTP_400_BAD_REQUEST)

    settlement.recalculate()
    if request.method == 'POST':
        if journey.status not in ('completed', 'broken'):
            return Response(
                {'error': 'لا يمكن اعتماد التسوية قبل إنهاء أو إغلاق الجولة'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if requested_status == 'paid' and settlement.status != 'approved':
            return Response({'error': 'يجب اعتماد التسوية قبل تسجيل الدفع'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            if requested_status == 'approved' and settlement.status != 'approved' and settlement.custody_remaining > 0:
                from apps.branches.services import post_custody

                refundable_custody = settlement.custody_remaining
                for leg in journey.legs.select_related('branch').order_by('sequence_number'):
                    leg_remaining = max(
                        Decimal('0'),
                        leg.advance_amount - leg.expenses,
                    )
                    amount = min(leg_remaining, refundable_custody)
                    if amount <= 0:
                        continue
                    branch = leg.branch or journey.branch
                    post_custody(
                        branch=branch,
                        amount=amount,
                        journey_number=journey.journey_number,
                        transaction_type='refund',
                        source_key=f'journey:{journey.pk}:settlement:approved:leg:{leg.pk}:custody',
                        notes=f'رد باقي عهدة المشوار الفرعي {leg.sequence_number} - {journey.journey_number}',
                        actor=request.user,
                        journey=journey,
                        driver=journey.driver,
                        subject=journey,
                        source='journey.settlement.approved',
                    )
                    refundable_custody -= amount
            if requested_status == 'approved':
                settlement.approved_by = request.user
                settlement.approved_at = timezone.now()
            settlement.status = requested_status
            settlement.notes = request.data.get('notes', settlement.notes)
            settlement.save()
    else:
        settlement.save(update_fields=['driver_salary', 'night_allowance', 'custody_issued',
                                      'approved_expenses', 'custody_remaining', 'advances',
                                      'fuel_cost', 'driver_due', 'driver_debit', 'updated_at'])
    return Response(JourneySettlementSerializer(settlement).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def start_journey(request):
    serializer = CreateJourneySerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        try:
            # The serializer.create() method now handles all conversions and object fetching
            journey = serializer.save()
            
            # Update driver and vehicle status
            driver_profile = journey.driver.driver_profile
            driver_profile.status = 'on_journey'
            driver_profile.save()
            
            vehicle = journey.vehicle
            vehicle.status = 'in_journey'
            vehicle.save()
            
            # Refresh journey from database to ensure all data is properly loaded
            journey.refresh_from_db()

            # Audit log
            try:
                from .models import AuditLog
                AuditLog.objects.create(
                    user=request.user,
                    action='start_journey',
                    model_name='Journey',
                    object_id=journey.id,
                    data={'journey_number': journey.journey_number, 'driver': journey.driver.id}
                )
            except Exception:
                pass
            
            return Response(JourneySerializer(journey).data, status=status.HTTP_201_CREATED)
        except serializers.ValidationError as ve:
            return Response({'errors': ve.detail}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            import traceback
            print(f"Error: {e}")
            traceback.print_exc()
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def export_trip_card(request, journey_id):
    journey = Journey.objects.filter(pk=journey_id).select_related('driver', 'vehicle', 'branch').first()
    if not journey:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

    export_format = str(request.query_params.get('format') or 'pdf').lower()
    headers = ['رقم الجولة', 'السائق', 'السيارة', 'الفرع', 'الحالة', 'تاريخ البدء', 'المسافة', 'الراتب', 'المصروفات', 'العهدة']
    row = [
        journey.journey_number,
        journey.driver.get_full_name() or journey.driver.username,
        journey.vehicle.plate_number,
        getattr(journey.branch, 'name', '') if journey.branch else '',
        journey.get_status_display(),
        journey.start_date.strftime('%Y-%m-%d') if journey.start_date else '',
        journey.total_distance,
        journey.total_salaries,
        journey.total_expenses,
        journey.total_custody,
    ]
    title = f"كارت_الجولة_{journey.journey_number}"
    if export_format == 'xlsx':
        return export_xlsx(title, headers, [row])
    if export_format == 'csv':
        return export_csv(title, headers, [row])
    return export_pdf(title, headers, [row])


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def print_trip_card(request, journey_id):
    try:
        journey = Journey.objects.get(id=journey_id)
        trip_card = journey.tripcard
        
        if trip_card.is_printed:
            return Response({'error': 'تم طباعة الكارت بالفعل'}, status=status.HTTP_400_BAD_REQUEST)
        
        trip_card.is_printed = True
        trip_card.printed_at = timezone.now()
        trip_card.printed_by = request.user
        trip_card.save()
        
        return Response(TripCardSerializer(trip_card).data)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def return_trip_card(request, journey_id):
    try:
        journey = Journey.objects.get(id=journey_id)
        trip_card = journey.tripcard
        
        if trip_card.is_returned:
            return Response({'error': 'تم إرجاع الكارت بالفعل'}, status=status.HTTP_400_BAD_REQUEST)
        
        trip_card.is_returned = True
        trip_card.returned_at = timezone.now()
        trip_card.returned_by = request.user
        trip_card.driver_notes = request.data.get('driver_notes', '')
        trip_card.save()
        
        return Response(TripCardSerializer(trip_card).data)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def end_journey(request, journey_id):
    try:
        journey = Journey.objects.get(id=journey_id)
        
        if journey.status in ('completed', 'broken'):
            return Response({'error': 'لا يمكن إكمال جولة مكتملة أو مغلقة بالفعل'}, status=status.HTTP_400_BAD_REQUEST)

        legs = list(journey.legs.all())
        if not legs:
            return Response(
                {'expenses': ['لا يمكن إنهاء الرحلة قبل تسجيل مصروفات الرحلة الأساسية']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        unrecorded_legs = [leg.sequence_number for leg in legs if not leg.expenses_recorded]
        if unrecorded_legs:
            return Response(
                {
                    'expenses': [
                        'يجب تسجيل المصروفات لكل الرحلات، بما فيها الرحلة الأساسية. '
                        f'الرحلات غير المسجلة: {", ".join(map(str, unrecorded_legs))}'
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = EndJourneySerializer(data=request.data)
        if serializer.is_valid():
            try:
                close_datetime = _get_close_datetime(journey, serializer.validated_data['close_date'])
            except serializers.ValidationError as error:
                return Response(error.detail, status=status.HTTP_400_BAD_REQUEST)
            with transaction.atomic():
                # Update journey
                journey.status = 'completed'
                journey.end_date = close_datetime
                journey.final_expenses = sum((leg.expenses for leg in legs), Decimal('0.00'))
                journey.final_salary = journey.calculate_final_salary()  # Use model method
                journey.save()
                
                # خصم السولار من الفرع المرتبط بالرحلة الفرعية أو الأساسية
                fuel_by_branch = {}
                for leg in journey.legs.all():
                    target_branch = leg.branch or journey.branch
                    fuel_amount = leg.fuel_cost or 0
                    if fuel_amount > 0:
                        fuel_by_branch[target_branch.id] = fuel_by_branch.get(target_branch.id, 0) + fuel_amount

                for branch_id, fuel_amount in fuel_by_branch.items():
                    branch = Branch.objects.get(id=branch_id)
                    from apps.branches.services import post_custody
                    post_custody(
                        branch=branch,
                        amount=fuel_amount,
                        journey_number=journey.journey_number,
                        transaction_type='deduct',
                        source_key=f'journey:{journey.pk}:completed:fuel:branch:{branch_id}',
                        notes=f'سولار جولة {journey.journey_number} - الرحلة الفرعية/الأساسية - السائق: {journey.driver.username}',
                        actor=request.user,
                        journey=journey,
                        driver=journey.driver,
                        subject=journey,
                        source='journey.completed',
                    )
                
                # Update driver status
                driver_profile = journey.driver.driver_profile
                driver_profile.status = serializer.validated_data['driver_status']
                driver_profile.save()
                
                # Update vehicle status
                vehicle = journey.vehicle
                vehicle.status = _normalize_vehicle_status(serializer.validated_data['vehicle_status'])
                vehicle.save()

                # Update vehicle mileage from journey legs
                _update_vehicle_mileage_from_journey(journey)

                # Update driver monthly accounting for affected months
                try:
                    from apps.authentication.views import update_driver_accounting
                    months = set(
                        (leg.start_date.year, leg.start_date.month)
                        for leg in journey.legs.all()
                        if leg.start_date
                    )
                    for year, month in months:
                        update_driver_accounting(journey.driver, year, month)
                except Exception:
                    pass

                # Create vehicle status history
                from apps.vehicles.models import VehicleStatusHistory
                VehicleStatusHistory.objects.create(
                    vehicle=vehicle,
                    status=vehicle.status,
                    changed_by=request.user,
                    notes=f'إنهاء الجولة {journey.journey_number}'
                )

                # Create maintenance record if needed
                if vehicle.status == 'maintenance':
                    from apps.maintenance.models import Maintenance, MaintenanceCard
                    maintenance = Maintenance.objects.create(
                        vehicle=vehicle,
                        type='inspection',
                        description=serializer.validated_data.get('maintenance_notes', ''),
                        start_date=timezone.now(),
                        status='pending',
                        created_by=request.user
                    )
                    from apps.maintenance.views import ensure_maintenance_order
                    ensure_maintenance_order(maintenance)
                    
                    # Create maintenance card
                    MaintenanceCard.objects.create(
                        maintenance=maintenance,
                        vehicle=vehicle,
                        defect_type=serializer.validated_data.get('defect_type', ''),
                        defect_description=serializer.validated_data.get('maintenance_notes', ''),
                        created_by=request.user
                    )

                _create_custody_settlement_artifacts(
                    journey=journey,
                    actor=request.user,
                    request=request,
                    source='journey.completed',
                )
                
                return Response(JourneySerializer(journey).data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def close_journey(request, journey_id):
    try:
        journey = Journey.objects.get(id=journey_id)

        if journey.status in ('completed', 'broken'):
            return Response({'error': 'لا يمكن إغلاق الجولة لأنها مكتملة أو ملغاة بالفعل'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = EndJourneySerializer(data=request.data)
        if serializer.is_valid():
            try:
                close_datetime = _get_close_datetime(journey, serializer.validated_data['close_date'])
            except serializers.ValidationError as error:
                return Response(error.detail, status=status.HTTP_400_BAD_REQUEST)
            with transaction.atomic():
                journey.status = 'broken'
                journey.end_date = close_datetime
                # لا نعدل الراتب عند الإغلاق النهائي؛ الإغلاق يتعلق بحالة السائق والمركبة فقط
                journey.save()
                
                # خصم السولار من الفرع المرتبط بالرحلة الفرعية أو الأساسية
                fuel_by_branch = {}
                for leg in journey.legs.all():
                    target_branch = leg.branch or journey.branch
                    fuel_amount = leg.fuel_cost or 0
                    if fuel_amount > 0:
                        fuel_by_branch[target_branch.id] = fuel_by_branch.get(target_branch.id, 0) + fuel_amount

                for branch_id, fuel_amount in fuel_by_branch.items():
                    branch = Branch.objects.get(id=branch_id)
                    from apps.branches.services import post_custody
                    post_custody(
                        branch=branch,
                        amount=fuel_amount,
                        journey_number=journey.journey_number,
                        transaction_type='deduct',
                        source_key=f'journey:{journey.pk}:cancelled:fuel:branch:{branch_id}',
                        notes=f'سولار جولة ملغاة {journey.journey_number} - الرحلة الفرعية/الأساسية - السائق: {journey.driver.username}',
                        actor=request.user,
                        journey=journey,
                        driver=journey.driver,
                        subject=journey,
                        source='journey.cancelled',
                    )

                driver_profile = journey.driver.driver_profile
                driver_profile.status = serializer.validated_data['driver_status']
                driver_profile.save()

                vehicle = journey.vehicle
                vehicle.status = _normalize_vehicle_status(serializer.validated_data['vehicle_status'])
                vehicle.save()

                _create_custody_settlement_artifacts(
                    journey=journey,
                    actor=request.user,
                    request=request,
                    source='journey.cancelled',
                )

                # Update vehicle mileage from journey legs
                _update_vehicle_mileage_from_journey(journey)

                from apps.vehicles.models import VehicleStatusHistory
                VehicleStatusHistory.objects.create(
                    vehicle=vehicle,
                    status=vehicle.status,
                    changed_by=request.user,
                    notes=f'إغلاق الجولة {journey.journey_number}'
                )
                
                # Create maintenance record if needed
                if vehicle.status == 'maintenance':
                    from apps.maintenance.models import Maintenance, MaintenanceCard
                    maintenance = Maintenance.objects.create(
                        vehicle=vehicle,
                        type='inspection',
                        description=serializer.validated_data.get('maintenance_notes', ''),
                        start_date=timezone.now(),
                        status='pending',
                        created_by=request.user
                    )
                    from apps.maintenance.views import ensure_maintenance_order
                    ensure_maintenance_order(maintenance)
                    
                    # Create maintenance card
                    MaintenanceCard.objects.create(
                        maintenance=maintenance,
                        vehicle=vehicle,
                        defect_type=serializer.validated_data.get('defect_type', ''),
                        defect_description=serializer.validated_data.get('maintenance_notes', ''),
                        created_by=request.user
                    )

                return Response(JourneySerializer(journey).data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def assign_resources(request, journey_id):
    """Assign driver / assistant_driver / trailer to an existing journey."""
    try:
        journey = Journey.objects.get(id=journey_id)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

    driver_present = 'driver' in request.data
    trailer_present = 'trailer' in request.data
    assistant_present = 'assistant_driver' in request.data

    driver_id = request.data.get('driver')
    trailer_id = request.data.get('trailer')

    try:
        with transaction.atomic():
            # assign driver when provided
            if driver_present and driver_id is not None:
                driver = User.objects.get(pk=driver_id)
                # check driver profile availability
                try:
                    dp = DriverProfile.objects.get(user=driver)
                    if not dp.is_available and journey.driver != driver:
                        return Response({'error': 'السائق غير متاح حالياً'}, status=status.HTTP_400_BAD_REQUEST)
                except DriverProfile.DoesNotExist:
                    return Response({'error': 'ملف السائق غير موجود'}, status=status.HTTP_400_BAD_REQUEST)

                # update previous driver status
                if journey.driver and journey.driver != driver:
                    try:
                        prev_dp = journey.driver.driver_profile
                        prev_dp.status = 'available'
                        prev_dp.save()
                    except Exception:
                        pass

                journey.driver = driver
                dp.status = 'on_journey'
                dp.save()

            # assign or unassign assistant_driver when provided
            if assistant_present:
                assistant_id = request.data.get('assistant_driver')
                if assistant_id in [None, '', False]:
                    # unassign assistant
                    if journey.assistant_driver:
                        try:
                            prev_assistant_dp = journey.assistant_driver.driver_profile
                            prev_assistant_dp.status = 'available'
                            prev_assistant_dp.save()
                        except Exception:
                            pass
                    journey.assistant_driver = None
                else:
                    assistant = User.objects.get(pk=assistant_id)
                    try:
                        ap = DriverProfile.objects.get(user=assistant)
                        if not ap.is_available and journey.assistant_driver != assistant:
                            return Response({'error': 'السائق المساعد غير متاح حالياً'}, status=status.HTTP_400_BAD_REQUEST)
                    except DriverProfile.DoesNotExist:
                        return Response({'error': 'ملف السائق المساعد غير موجود'}, status=status.HTTP_400_BAD_REQUEST)

                    # update previous assistant status
                    if journey.assistant_driver and journey.assistant_driver != assistant:
                        try:
                            prev_ap = journey.assistant_driver.driver_profile
                            prev_ap.status = 'available'
                            prev_ap.save()
                        except Exception:
                            pass

                    journey.assistant_driver = assistant
                    ap.status = 'on_journey'
                    ap.save()


            # assign or unassign trailer when provided
            if trailer_present:
                if trailer_id in [None, '', False]:
                    if journey.trailer:
                        old = journey.trailer
                        old.status = 'available'
                        old.save()
                    journey.trailer = None
                else:
                    trailer = Trailer.objects.get(pk=trailer_id)
                    if trailer.status != 'available' and journey.trailer != trailer:
                        return Response({'error': 'المقطورة غير متاحة حالياً'}, status=status.HTTP_400_BAD_REQUEST)
                    if journey.trailer and journey.trailer != trailer:
                        old = journey.trailer
                        old.status = 'available'
                        old.save()

                    journey.trailer = trailer
                    trailer.status = 'in_journey'
                    trailer.save()

            journey.save()

            # Audit assign action
            try:
                from .models import AuditLog
                AuditLog.objects.create(
                    user=request.user,
                    action='assign_resources',
                    model_name='Journey',
                    object_id=journey.id,
                    data={'driver': journey.driver.id if journey.driver else None, 'trailer': journey.trailer.id if journey.trailer else None}
                )
            except Exception:
                pass

            return Response(JourneySerializer(journey).data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def journey_totals(request, journey_id):
    """Get journey totals and summary for end journey report"""
    try:
        journey = Journey.objects.prefetch_related('legs', 'advances').get(id=journey_id)
        # Ensure cached totals are up-to-date before returning
        try:
            journey.recalculate_totals()
            journey.refresh_from_db()
        except Exception:
            pass
        
        data = {
            'journey_number': journey.journey_number,
            'driver_name': journey.driver.get_full_name() or journey.driver.username,
            'vehicle_plate': journey.vehicle.plate_number,
            'status': journey.get_status_display(),
            'start_date': journey.start_date,
            'end_date': journey.end_date,
            
            # Totals
            'total_distance': journey.legs.aggregate(Sum('distance_km'))['distance_km__sum'] or 0,
            'total_salaries': journey.total_salaries,
            'total_expenses': journey.total_expenses,
            'final_expenses': journey.final_expenses,
            'total_fuel_cost': journey.total_fuel_cost,
            'total_nollon': journey.total_nollon,
            'total_advances': journey.total_advances,
            'total_custody': journey.total_custody,
            'total_advance_remaining': journey.total_advance_remaining,
            'custody_refund': journey.custody_refund,
            
            # Driver compensation
            'nights_count': journey.nights_count,
            'night_allowance_rate': journey.night_allowance_rate,
            'night_allowance_total': journey.night_allowance_total,
            
            # Final calculation
            'calculated_final_salary': journey.calculate_final_salary(),
            
            # Legs details
            'legs': LegSerializer(journey.legs.all(), many=True).data
        }
        
        return Response(data)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def journey_report(request, journey_id):
    """Comprehensive journey report including leg breakdown and final salary calculation."""
    try:
        journey = Journey.objects.prefetch_related('legs', 'advances').get(id=journey_id)

        # Recalculate to ensure accuracy
        try:
            journey.recalculate_totals()
            journey.refresh_from_db()
        except Exception:
            pass

        payload = {
            'journey_number': journey.journey_number,
            'driver_name': journey.driver.get_full_name() or journey.driver.username,
            'vehicle_plate': journey.vehicle.plate_number,
            'status': journey.get_status_display(),
            'start_date': journey.start_date,
            'end_date': journey.end_date,
            'total_distance': journey.total_distance,
            'total_salaries': journey.total_salaries,
            'total_expenses': journey.total_expenses,
            'final_expenses': journey.final_expenses,
            'total_fuel_cost': journey.total_fuel_cost,
            'total_nollon': journey.total_nollon,
            'total_advances': journey.total_advances,
            'total_custody': journey.total_custody,
            'total_advance_remaining': journey.total_advance_remaining,
            'nights_count': journey.nights_count,
            'night_allowance_rate': journey.night_allowance_rate,
            'night_allowance_total': journey.night_allowance_total,
            'calculated_final_salary': journey.calculate_final_salary(),
            'legs': journey.legs.all()
        }

        from .serializers import JourneyTotalsSerializer
        serializer = JourneyTotalsSerializer(payload)
        return Response(serializer.data)
    except Journey.DoesNotExist:
        return Response({'error': 'الجولة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)


class LegListCreateView(generics.ListCreateAPIView):
    serializer_class = LegSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        journey_id = self.kwargs['journey_id']
        return Leg.objects.filter(journey_id=journey_id).select_related('company', 'route')
    
    def list(self, request, *args, **kwargs):
        """Override list to include companies and routes data"""
        response = super().list(request, *args, **kwargs)
        
        # Add simple companies and routes data
        companies_qs = Company.objects.all()
        routes_qs = Route.objects.all()
        
        companies_data = [{'id': c.id, 'name': c.name} for c in companies_qs]
        routes_data = [
            {
                'id': r.id, 
                'from_location': r.from_location,
                'to_location': r.to_location,
                'distance_km': r.distance_km,
                'fixed_salary': float(r.fixed_salary),
                'nollon': float(r.nollon),
                'company_id': r.company.id if r.company else None,
                'company_name': r.company.name if r.company else None
            } for r in routes_qs
        ]
        
        response.data = {
            'legs': response.data if isinstance(response.data, list) else response.data.get('results', []),
            'companies': companies_data,
            'routes': routes_data
        }
        return response
    
    def perform_create(self, serializer):
        journey_id = self.kwargs['journey_id']
        journey = Journey.objects.get(pk=journey_id)
        # Calculate next sequence number
        max_seq = Leg.objects.filter(journey_id=journey_id).aggregate(
            max_seq=models.Max('sequence_number')
        )['max_seq'] or 0
        next_sequence = max_seq + 1
        # Use a transaction to ensure leg creation and any side-effects are atomic
        with transaction.atomic():
                leg = serializer.save(
                    journey=journey,
                    sequence_number=next_sequence,
                    branch=serializer.validated_data['branch'],
                    leg_date=serializer.validated_data.get('leg_date') or journey.start_date.date(),
                    start_date=serializer.validated_data.get('start_date') or journey.start_date,
                )
                from apps.branches.services import adjust_leg_custody
                adjust_leg_custody(leg=leg, actor=self.request.user)
                # Recalculate totals and audit
                try:
                    journey = leg.journey
                    journey.recalculate_totals()
                except Exception:
                    pass

                try:
                    from .models import AuditLog
                    AuditLog.objects.create(
                        user=self.request.user,
                        action='create_leg',
                        model_name='Leg',
                        object_id=leg.id,
                        data={'journey_id': journey.id, 'sequence_number': leg.sequence_number}
                    )
                except Exception:
                    pass

class LegDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Leg.objects.select_related('company', 'route').all()
    serializer_class = LegSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_update(self, serializer):
        previous_leg = self.get_object()
        previous_amount = previous_leg.advance_amount
        previous_branch_id = previous_leg.branch_id or previous_leg.journey.branch_id
        with transaction.atomic():
            leg = serializer.save()
            from apps.branches.services import adjust_leg_custody
            adjust_leg_custody(
                leg=leg,
                previous_amount=previous_amount,
                previous_branch=previous_branch_id,
                actor=self.request.user,
            )

    def perform_destroy(self, instance):
        with transaction.atomic():
            from apps.branches.services import adjust_leg_custody
            adjust_leg_custody(
                leg=instance,
                previous_amount=instance.advance_amount,
                target_amount=instance.expenses,
                actor=self.request.user,
            )
            instance.delete()


class LegExpensesSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal('0.00'),
    )
    scale_expenses = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal('0.00'),
        required=False,
    )


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def correct_leg(request, journey_id, leg_id):
    if request.user.role != 'manager':
        return Response({'detail': 'تصحيح الرحلة الفرعية متاح للمدير فقط'}, status=status.HTTP_403_FORBIDDEN)

    reason = (request.data.get('reason') or '').strip()
    if not reason:
        return Response({'reason': ['سبب التصحيح مطلوب']}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        leg = get_object_or_404(Leg.objects.select_for_update(), pk=leg_id, journey_id=journey_id)
        journey = leg.journey
        before = {
            'leg_date': leg.leg_date.isoformat() if leg.leg_date else None,
            'start_date': leg.start_date.isoformat() if leg.start_date else None,
            'from_location': leg.from_location,
            'to_location': leg.to_location,
            'advance_amount': str(leg.advance_amount),
            'expenses': str(leg.expenses),
            'branch_id': leg.branch_id,
            'distance_km': leg.distance_km,
            'salary': str(leg.salary),
            'nollon': str(leg.nollon),
        }

        if 'branch' in request.data:
            leg.branch_id = int(request.data.get('branch'))
        if 'leg_date' in request.data:
            corrected_leg_date = parse_date(str(request.data.get('leg_date')))
            if corrected_leg_date:
                leg.leg_date = corrected_leg_date
        if 'start_date' in request.data:
            corrected_start_date = parse_datetime(str(request.data.get('start_date')))
            if corrected_start_date:
                if timezone.is_naive(corrected_start_date):
                    corrected_start_date = timezone.make_aware(corrected_start_date)
                leg.start_date = corrected_start_date
        if 'from_location' in request.data:
            leg.from_location = (request.data.get('from_location') or '').strip()
        if 'to_location' in request.data:
            leg.to_location = (request.data.get('to_location') or '').strip()
        if not leg.from_location or not leg.to_location:
            raise serializers.ValidationError({'from_location': ['من وإلى لا يمكن أن يكونا فارغين']})
        if 'distance_km' in request.data:
            leg.distance_km = int(request.data.get('distance_km') or 0)
        if 'salary' in request.data:
            leg.salary = Decimal(str(request.data.get('salary') or 0))
        if 'nollon' in request.data:
            leg.nollon = Decimal(str(request.data.get('nollon') or 0))
        if 'advance_amount' in request.data:
            leg.advance_amount = Decimal(str(request.data.get('advance_amount') or 0))
        if 'expenses' in request.data:
            leg.expenses = Decimal(str(request.data.get('expenses') or 0))
            leg.expenses_recorded = True
        leg.save()

        from apps.branches.services import adjust_leg_custody
        adjust_leg_custody(
            leg=leg,
            previous_amount=Decimal(before['advance_amount']),
            previous_branch=before['branch_id'],
            actor=request.user,
        )
        journey.recalculate_totals()

        AuditLog.objects.create(
            user=request.user,
            action='correct_leg',
            model_name='Leg',
            object_id=leg.pk,
            data={'reason': reason, 'before': before, 'after': {
                'leg_date': leg.leg_date.isoformat() if leg.leg_date else None,
                'start_date': leg.start_date.isoformat() if leg.start_date else None,
                'from_location': leg.from_location,
                'to_location': leg.to_location,
                'advance_amount': str(leg.advance_amount),
                'expenses': str(leg.expenses),
                'branch_id': leg.branch_id,
                'distance_km': leg.distance_km,
                'salary': str(leg.salary),
                'nollon': str(leg.nollon),
            }},
        )

    return Response(LegSerializer(leg).data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def record_leg_expenses(request, journey_id, leg_id):
    journey = get_object_or_404(Journey, pk=journey_id)
    if journey.status not in ('created', 'on_way'):
        return Response(
            {'expenses': ['لا يمكن تعديل مصروفات رحلة منتهية أو ملغاة']},
            status=status.HTTP_400_BAD_REQUEST,
        )

    leg = get_object_or_404(Leg, pk=leg_id, journey=journey)
    serializer = LegExpensesSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    leg.scale_expenses = serializer.validated_data.get('scale_expenses', leg.scale_expenses)
    leg.expenses = serializer.validated_data['amount'] + leg.scale_expenses
    leg.expenses_recorded = True
    leg.save(update_fields=['expenses', 'scale_expenses', 'expenses_recorded'])
    return Response(LegSerializer(leg).data, status=status.HTTP_200_OK)


class AdvanceListCreateView(generics.ListCreateAPIView):
    serializer_class = AdvanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        journey_id = self.kwargs['journey_id']
        return Advance.objects.filter(journey_id=journey_id).select_related('driver', 'given_by')
    
    def perform_create(self, serializer):
        journey_id = self.kwargs['journey_id']
        journey = Journey.objects.get(id=journey_id)
        driver = serializer.validated_data.get('driver', journey.driver)
        with transaction.atomic():
            advance = serializer.save(
                journey_id=journey_id,
                given_by=self.request.user,
                driver=driver,
                branch=serializer.validated_data.get('branch') or journey.branch,
                request_status='approved',
                reviewed_by=self.request.user,
                reviewed_at=timezone.now(),
            )
            from apps.branches.services import issue_advance_custody
            issue_advance_custody(advance=advance, actor=self.request.user)


class DriverAdvanceListCreateView(generics.ListCreateAPIView):
    serializer_class = AdvanceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Advance.objects.select_related('driver', 'given_by', 'branch', 'reviewed_by', 'journey')
        if self.request.user.role == 'driver':
            return queryset.filter(driver=self.request.user)
        if self.request.user.role in ('manager', 'staff'):
            return queryset
        return queryset.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == 'driver':
            maximum = SystemSettings.get_settings().max_advance
            amount = serializer.validated_data['amount']
            if amount > maximum:
                raise serializers.ValidationError({'amount': f'الحد الأقصى للسلفة الطارئة هو {maximum}'})
            serializer.save(
                journey=None,
                driver=user,
                branch=None,
                given_by=user,
                request_status='pending',
                is_deducted=False,
            )
            return

        if user.role not in ('manager', 'staff'):
            raise permissions.PermissionDenied('ليس لديك صلاحية إنشاء السلف')
        branch = serializer.validated_data.get('branch')
        if branch is None:
            raise serializers.ValidationError({'branch': 'حدد الفرع الذي سيصرف السلفة'})
        with transaction.atomic():
            advance = serializer.save(
                journey=None,
                given_by=user,
                request_status='approved',
                reviewed_by=user,
                reviewed_at=timezone.now(),
            )
            from apps.branches.services import issue_advance_custody
            issue_advance_custody(advance=advance, actor=user)


class AdvanceDecisionView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role not in ('manager', 'staff'):
            raise permissions.PermissionDenied('اعتماد السلفة متاح للإدارة فقط')
        advance = get_object_or_404(Advance, pk=pk)
        if advance.request_status != 'pending':
            raise serializers.ValidationError({'request_status': 'تمت معالجة هذا الطلب مسبقاً'})

        decision = request.data.get('decision')
        if decision not in ('approved', 'rejected'):
            raise serializers.ValidationError({'decision': 'اختر قبول أو رفض الطلب'})

        with transaction.atomic():
            if decision == 'approved':
                branch_id = request.data.get('branch') or advance.branch_id
                if branch_id is None and advance.journey_id:
                    branch_id = advance.journey.branch_id
                if branch_id is None:
                    raise serializers.ValidationError({'branch': 'حدد الفرع الذي سيصرف السلفة'})
                advance.branch = get_object_or_404(Branch, pk=branch_id)
            advance.request_status = decision
            advance.reviewed_by = request.user
            advance.reviewed_at = timezone.now()
            advance.save(update_fields=['branch', 'request_status', 'reviewed_by', 'reviewed_at'])
            if decision == 'approved':
                from apps.branches.services import issue_advance_custody
                issue_advance_custody(advance=advance, actor=request.user)
        return Response(AdvanceSerializer(advance).data)

class ExpenseListCreateView(generics.ListCreateAPIView):
    serializer_class = ExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        leg_id = self.kwargs['leg_id']
        return Expense.objects.filter(leg_id=leg_id).select_related('created_by')
    
    def perform_create(self, serializer):
        leg_id = self.kwargs['leg_id']
        serializer.save(leg_id=leg_id, created_by=self.request.user)
