from rest_framework import viewsets, permissions, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Count, Sum, Q
from django.utils import timezone
from .models import TrafficViolation, TrafficDocument, DriverLedgerEntry, InsurancePolicy, Accident, InsuranceClaim
from .serializers import TrafficViolationSerializer, TrafficDocumentSerializer, DriverLedgerEntrySerializer, InsurancePolicySerializer, AccidentSerializer, InsuranceClaimSerializer


class TrafficViolationViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة المخالفات المرورية"""
    queryset = TrafficViolation.objects.select_related('vehicle', 'driver', 'trailer', 'journey', 'created_by').all()
    serializer_class = TrafficViolationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['violation_type', 'status', 'responsibility', 'vehicle', 'driver', 'trailer', 'journey']
    search_fields = ['violation_number', 'vehicle__plate_number', 'driver__user__first_name', 'location']
    ordering_fields = ['violation_date', 'amount', 'status']
    
    def perform_create(self, serializer):
        violation = serializer.save(created_by=self.request.user)
        if violation.driver_amount and violation.driver:
            DriverLedgerEntry.objects.create(
                driver=violation.driver,
                violation=violation,
                amount=violation.driver_amount,
                description=f'تحميل مخالفة {violation.violation_number}',
                created_by=self.request.user,
            )

    def perform_update(self, serializer):
        violation = serializer.save()
        open_entries = violation.ledger_entries.filter(status='open')
        if violation.driver_amount and violation.driver:
            entry = open_entries.order_by('-created_at').first()
            if entry:
                entry.amount = violation.driver_amount
                entry.description = f'تحميل مخالفة {violation.violation_number}'
                entry.save(update_fields=['amount', 'description'])
            else:
                reversed_entries = violation.ledger_entries.filter(status='reversed')
                if reversed_entries.exists():
                    entry = violation.ledger_entries.filter(status='reversed').order_by('-created_at').first()
                    entry.status = 'open'
                    entry.settled_at = None
                    entry.amount = violation.driver_amount
                    entry.description = f'تحميل مخالفة {violation.violation_number}'
                    entry.save(update_fields=['status', 'settled_at', 'amount', 'description'])
                else:
                    DriverLedgerEntry.objects.create(
                        driver=violation.driver,
                        violation=violation,
                        amount=violation.driver_amount,
                        description=f'تحميل مخالفة {violation.violation_number}',
                        created_by=self.request.user,
                    )
        elif open_entries.exists():
            open_entries.update(
                status='reversed',
                notes='تم عكس القيد بعد تغيير مسؤولية المخالفة',
            )
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """المخالفات المعلقة"""
        violations = self.get_queryset().filter(status='pending')
        serializer = self.get_serializer(violations, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """إحصائيات المخالفات"""
        stats = {
            'total': TrafficViolation.objects.count(),
            'pending': TrafficViolation.objects.filter(status='pending').count(),
            'paid': TrafficViolation.objects.filter(status='paid').count(),
            'appealed': TrafficViolation.objects.filter(status='appealed').count(),
            'total_amount': TrafficViolation.objects.aggregate(Sum('amount'))['amount__sum'] or 0,
            'unpaid_amount': TrafficViolation.objects.filter(status='pending').aggregate(Sum('amount'))['amount__sum'] or 0,
            'by_type': TrafficViolation.objects.values('violation_type').annotate(count=Count('id')),
            'by_responsibility': TrafficViolation.objects.values('responsibility').annotate(
                count=Count('id'),
                total_amount=Sum('amount')
            ),
            'by_vehicle': TrafficViolation.objects.values('vehicle__plate_number').annotate(
                count=Count('id'),
                total_amount=Sum('amount')
            )[:10]
        }
        return Response(stats)
    
    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        """تحديد المخالفة كمدفوعة"""
        violation = self.get_object()
        violation.status = 'paid'
        violation.payment_date = timezone.now().date()
        violation.payment_method = request.data.get('payment_method', '')
        violation.save()
        if violation.driver:
            violation.ledger_entries.filter(status='open').update(
                status='settled',
                settled_at=timezone.now(),
                notes=request.data.get('notes', 'تمت تسوية المخالفة كمخالفة مدفوعة'),
            )
        return Response(self.get_serializer(violation).data)

    @action(detail=True, methods=['post'])
    def appeal(self, request, pk=None):
        """استئناف المخالفة"""
        violation = self.get_object()
        violation.status = 'appealed'
        violation.save()
        return Response(self.get_serializer(violation).data)


class DriverLedgerEntryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DriverLedgerEntry.objects.select_related('driver__user', 'violation', 'created_by').all()
    serializer_class = DriverLedgerEntrySerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['driver', 'status', 'violation']

    @action(detail=False, methods=['get'])
    def open(self, request):
        entries = self.get_queryset().filter(status='open')
        return Response(self.get_serializer(entries, many=True).data)

    @action(detail=True, methods=['post'])
    def settle(self, request, pk=None):
        entry = self.get_object()
        if entry.status != 'open':
            return Response({'detail': 'القيد ليس مفتوحًا'}, status=status.HTTP_400_BAD_REQUEST)
        entry.status = 'settled'
        entry.settled_at = timezone.now()
        entry.notes = request.data.get('notes', entry.notes)
        entry.save(update_fields=['status', 'settled_at', 'notes'])
        return Response(self.get_serializer(entry).data)


class InsurancePolicyViewSet(viewsets.ModelViewSet):
    queryset = InsurancePolicy.objects.select_related('vehicle', 'trailer', 'created_by').all()
    serializer_class = InsurancePolicySerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'trailer', 'status', 'policy_type']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class AccidentViewSet(viewsets.ModelViewSet):
    queryset = Accident.objects.select_related('vehicle', 'trailer', 'driver', 'journey', 'insurance_policy', 'maintenance_order', 'created_by').all()
    serializer_class = AccidentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['vehicle', 'trailer', 'driver', 'status', 'insurance_policy']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class InsuranceClaimViewSet(viewsets.ModelViewSet):
    queryset = InsuranceClaim.objects.select_related('accident', 'insurance_policy', 'created_by').all()
    serializer_class = InsuranceClaimSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'insurance_policy', 'accident']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        claim = self.get_object()
        if claim.status != 'draft':
            return Response({'detail': 'المطالبة ليست مسودة'}, status=status.HTTP_400_BAD_REQUEST)
        claim.status = 'submitted'
        claim.submitted_at = timezone.now()
        claim.save(update_fields=['status', 'submitted_at'])
        return Response(self.get_serializer(claim).data)
    


class TrafficDocumentViewSet(viewsets.ModelViewSet):
    """ViewSet لأوراق المرور والرخص"""
    queryset = TrafficDocument.objects.select_related('vehicle', 'driver').all()
    serializer_class = TrafficDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['document_type', 'status', 'vehicle', 'driver']
    search_fields = ['document_number', 'vehicle__plate_number', 'driver__user__first_name']
    ordering_fields = ['expiry_date', 'issue_date', 'status']
    
    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        """الوثائق التي تنتهي قريباً"""
        today = timezone.now().date()
        documents = self.get_queryset().filter(
            status__in=['valid', 'expiring_soon'],
            expiry_date__lte=today + timezone.timedelta(days=30)
        ).order_by('expiry_date')
        
        serializer = self.get_serializer(documents, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expired(self, request):
        """الوثائق المنتهية"""
        documents = self.get_queryset().filter(status='expired')
        serializer = self.get_serializer(documents, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_vehicle(self, request):
        """جميع وثائق المرور لسيارة معينة"""
        vehicle_id = request.query_params.get('vehicle_id')
        if not vehicle_id:
            return Response({'error': 'vehicle_id مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        documents = self.get_queryset().filter(vehicle_id=vehicle_id)
        serializer = self.get_serializer(documents, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_driver(self, request):
        """جميع وثائق المرور للسائق"""
        driver_id = request.query_params.get('driver_id')
        if not driver_id:
            return Response({'error': 'driver_id مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        documents = self.get_queryset().filter(driver_id=driver_id)
        serializer = self.get_serializer(documents, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """إحصائيات أوراق المرور"""
        today = timezone.now().date()
        
        stats = {
            'total': TrafficDocument.objects.count(),
            'valid': TrafficDocument.objects.filter(status='valid').count(),
            'expiring_soon': TrafficDocument.objects.filter(status='expiring_soon').count(),
            'expired': TrafficDocument.objects.filter(status='expired').count(),
            'by_type': TrafficDocument.objects.values('document_type').annotate(count=Count('id')),
            'vehicles_with_expired': TrafficDocument.objects.filter(
                status='expired',
                vehicle__isnull=False
            ).values('vehicle__plate_number').annotate(count=Count('id')),
            'drivers_with_expired': TrafficDocument.objects.filter(
                status='expired',
                driver__isnull=False
            ).values('driver__user__first_name').annotate(count=Count('id'))
        }
        return Response(stats)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def traffic_alerts_dashboard(request):
    """لوحة معلومات تنبيهات المرور"""
    today = timezone.now().date()
    thirty_days_later = today + timezone.timedelta(days=30)
    
    # وثائق تنتهي في الشهر القادم
    expiring_documents = TrafficDocument.objects.filter(
        expiry_date__range=[today, thirty_days_later],
        status='valid'
    ).count()
    
    # وثائق منتهية الصلاحية
    expired_documents = TrafficDocument.objects.filter(
        status='expired'
    ).count()
    
    # مخالفات معلقة
    pending_violations = TrafficViolation.objects.filter(
        status='pending'
    ).count()
    
    # إجمالي المخالفات المعلقة
    pending_amount = TrafficViolation.objects.filter(
        status='pending'
    ).aggregate(Sum('amount'))['amount__sum'] or 0
    
    # السيارات مع مشاكل
    problematic_vehicles = TrafficDocument.objects.filter(
        status__in=['expired', 'expiring_soon'],
        vehicle__isnull=False
    ).values('vehicle__plate_number').annotate(
        violations_count=Count('vehicle__violations'),
        expired_docs=Count('id', filter=Q(status='expired'))
    )[:10]
    
    return Response({
        'expiring_documents_soon': expiring_documents,
        'expired_documents': expired_documents,
        'pending_violations': pending_violations,
        'pending_violations_amount': float(pending_amount),
        'problematic_vehicles': list(problematic_vehicles)
    })
