from rest_framework import viewsets, permissions, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta
from .models import RentalShop, RentalContract, RentalPayment, RentalAlert
from .serializers import RentalShopSerializer, RentalContractSerializer, RentalPaymentSerializer, RentalAlertSerializer
from apps.reports.export_utils import export_csv, export_pdf, export_xlsx


class RentalShopViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة المحلات المؤجرة"""
    queryset = RentalShop.objects.all()
    serializer_class = RentalShopSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'location']
    search_fields = ['name', 'location', 'shop_number']
    ordering_fields = ['name', 'location', 'area_sqm']
    
    @action(detail=True, methods=['get'])
    def active_contract(self, request, pk=None):
        """الحصول على العقد النشط للمحل"""
        shop = self.get_object()
        active = shop.active_contract
        if active:
            return Response(RentalContractSerializer(active).data)
        return Response({'message': 'لا يوجد عقد نشط'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=True, methods=['get'])
    def contracts_history(self, request, pk=None):
        """تاريخ العقود للمحل"""
        shop = self.get_object()
        contracts = shop.contracts.all().order_by('-start_date')
        serializer = RentalContractSerializer(contracts, many=True)
        return Response(serializer.data)


class RentalContractViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة عقود الإيجار"""
    queryset = RentalContract.objects.select_related('rental_shop').all()
    serializer_class = RentalContractSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'is_active', 'rental_shop']
    search_fields = ['tenant_name', 'tenant_phone', 'rental_shop__name']
    ordering_fields = ['start_date', 'end_date', 'rent_amount']
    
    def perform_update(self, serializer):
        """تحديث العقد وتحديث الحالة تلقائياً"""
        instance = serializer.save()
        # سيتم استدعاء save() في النموذج الذي يحدّث الحالة
        return instance

    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        contract = self.get_object()
        export_format = str(request.query_params.get('format') or 'pdf').lower()
        headers = ['رقم العقد', 'المحل', 'المستأجر', 'الهاتف', 'الهوية', 'بداية العقد', 'نهاية العقد', 'الإيجار الشهري', 'الضمان', 'الحالة']
        row = [
            contract.id,
            contract.rental_shop.name,
            contract.tenant_name,
            contract.tenant_phone,
            contract.tenant_id_number,
            contract.start_date.strftime('%Y-%m-%d'),
            contract.end_date.strftime('%Y-%m-%d'),
            contract.rent_amount,
            contract.deposit_amount,
            contract.get_status_display(),
        ]
        title = f"عقد_ايجار_{contract.id}_{contract.tenant_name}"
        if export_format == 'xlsx':
            return export_xlsx(title, headers, [row])
        if export_format == 'csv':
            return export_csv(title, headers, [row])
        return export_pdf(title, headers, [row])
    
    @action(detail=False, methods=['get'])
    def active(self, request):
        """العقود النشطة الحالية"""
        today = timezone.now().date()
        active_contracts = self.get_queryset().filter(
            start_date__lte=today,
            end_date__gte=today,
            is_active=True
        )
        serializer = self.get_serializer(active_contracts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        """العقود التي تنتهي قريباً (خلال 30 يوم)"""
        today = timezone.now().date()
        contracts = self.get_queryset().filter(
            end_date__range=[today, today + timedelta(days=30)],
            is_active=True
        ).order_by('end_date')
        serializer = self.get_serializer(contracts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expired(self, request):
        """العقود المنتهية"""
        today = timezone.now().date()
        expired_contracts = self.get_queryset().filter(
            end_date__lt=today,
            status='expired'
        ).order_by('-end_date')
        serializer = self.get_serializer(expired_contracts, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def payments_history(self, request, pk=None):
        """سجل الدفعات للعقد"""
        contract = self.get_object()
        payments = contract.payments.all().order_by('-payment_date')
        serializer = RentalPaymentSerializer(payments, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def revenue_report(self, request):
        """تقرير الإيرادات من الإيجار"""
        month = request.query_params.get('month', timezone.now().month)
        year = request.query_params.get('year', timezone.now().year)
        
        payments = RentalPayment.objects.filter(
            payment_date__month=month,
            payment_date__year=year,
            status='completed'
        ).aggregate(
            total_revenue=Sum('amount'),
            total_payments=Count('id')
        )
        
        if not str(month).isdigit() or not str(year).isdigit():
            return Response({'detail': 'الشهر والسنة غير صحيحين'}, status=status.HTTP_400_BAD_REQUEST)
        month_number = int(month)
        year_number = int(year)
        if month_number < 1 or month_number > 12:
            return Response({'detail': 'الشهر يجب أن يكون بين 1 و12'}, status=status.HTTP_400_BAD_REQUEST)
        import calendar
        month_start = timezone.datetime(year_number, month_number, 1).date()
        month_end = timezone.datetime(year_number, month_number, calendar.monthrange(year_number, month_number)[1]).date()
        contracts = RentalContract.objects.filter(
            start_date__lte=month_end,
            end_date__gte=month_start,
            is_active=True,
        ).count()
        
        return Response({
            'month': month,
            'year': year,
            'total_revenue': payments['total_revenue'] or 0,
            'total_payments': payments['total_payments'] or 0,
            'active_contracts': contracts
        })


class RentalPaymentViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة دفعات الإيجار"""
    queryset = RentalPayment.objects.select_related('rental_contract', 'created_by').all()
    serializer_class = RentalPaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'payment_method', 'rental_contract']
    search_fields = ['reference_number', 'rental_contract__tenant_name']
    ordering_fields = ['payment_date', 'amount']
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """الدفعات المعلقة"""
        payments = self.get_queryset().filter(status='pending')
        serializer = self.get_serializer(payments, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """إحصائيات الدفعات"""
        stats = {
            'total_payments': RentalPayment.objects.count(),
            'completed': RentalPayment.objects.filter(status='completed').count(),
            'pending': RentalPayment.objects.filter(status='pending').count(),
            'failed': RentalPayment.objects.filter(status='failed').count(),
            'total_amount': RentalPayment.objects.aggregate(Sum('amount'))['amount__sum'] or 0,
            'by_method': RentalPayment.objects.values('payment_method').annotate(
                count=Count('id'),
                total=Sum('amount')
            )
        }
        return Response(stats)


class RentalAlertViewSet(viewsets.ModelViewSet):
    """ViewSet لتنبيهات الإيجار"""
    queryset = RentalAlert.objects.select_related('rental_contract').all()
    serializer_class = RentalAlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['alert_type', 'is_read', 'rental_contract']
    ordering_fields = ['alert_date', '-alert_date']
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        """التنبيهات غير المقروءة"""
        alerts = self.get_queryset().filter(is_read=False)
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """تحديد التنبيه كمقروء"""
        alert = self.get_object()
        alert.is_read = True
        alert.save()
        return Response(self.get_serializer(alert).data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def rental_dashboard(request):
    """لوحة معلومات المحلات المؤجرة"""
    today = timezone.now().date()
    thirty_days_later = today + timedelta(days=30)
    
    # المحلات النشطة
    active_shops = RentalShop.objects.filter(status='active').count()
    
    # العقود النشطة
    active_contracts = RentalContract.objects.filter(
        start_date__lte=today,
        end_date__gte=today,
        is_active=True
    ).count()
    
    # العقود التي تنتهي قريباً
    expiring_contracts = RentalContract.objects.filter(
        end_date__range=[today, thirty_days_later],
        is_active=True
    ).count()
    
    # إجمالي الإيرادات الشهرية
    monthly_revenue = RentalPayment.objects.filter(
        payment_date__month=today.month,
        payment_date__year=today.year,
        status='completed'
    ).aggregate(Sum('amount'))['amount__sum'] or 0
    
    # الدفعات المتأخرة (من فترة الشهر الماضي لم تُدفع)
    overdue_payments = RentalPayment.objects.filter(status='pending').count()
    
    # أعلى المحلات إيراداً
    top_shops = RentalPayment.objects.filter(
        status='completed',
        payment_date__month=today.month,
        payment_date__year=today.year,
    ).values('rental_contract__rental_shop__name').annotate(
        total_rent=Sum('amount'),
        payment_count=Count('id')
    ).order_by('-total_rent')[:5]
    
    return Response({
        'active_shops': active_shops,
        'active_contracts': active_contracts,
        'expiring_contracts_soon': expiring_contracts,
        'monthly_revenue': float(monthly_revenue),
        'overdue_count': overdue_payments,
        'top_shops': list(top_shops)
    })
