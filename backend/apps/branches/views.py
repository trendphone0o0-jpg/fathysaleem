import uuid
from decimal import Decimal

from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404
from .models import Branch, CustodyTransaction, CustodyAlert, BranchPhoneNumber
from .serializers import (
    AddCustodySerializer, WithdrawCustodySerializer, BranchSerializer, CustodyTransactionSerializer,
    CustodyAlertSerializer, BranchPhoneNumberSerializer,
)

class BranchPhoneNumberViewSet(viewsets.ModelViewSet):
    """ViewSet for managing branch phone numbers"""
    serializer_class = BranchPhoneNumberSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        branch_id = self.request.query_params.get('branch_id')
        if branch_id:
            return BranchPhoneNumber.objects.filter(branch_id=branch_id)
        return BranchPhoneNumber.objects.all()
    
    @action(detail=False, methods=['post'])
    def add_phone(self, request):
        """Add a new phone number for a branch"""
        branch_id = request.data.get('branch_id')
        phone_number = request.data.get('phone_number')
        phone_type = request.data.get('phone_type', 'primary')
        
        try:
            branch = Branch.objects.get(id=branch_id)
        except Branch.DoesNotExist:
            return Response({'error': 'الفرع غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        
        phone_obj = BranchPhoneNumber.objects.create(
            branch=branch,
            phone_number=phone_number,
            phone_type=phone_type
        )
        serializer = self.get_serializer(phone_obj)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['delete'])
    def delete_phone(self, request, pk=None):
        """Delete a phone number"""
        phone = self.get_object()
        phone.delete()
        return Response({'message': 'تم حذف رقم الهاتف بنجاح'})

class BranchListCreateView(generics.ListCreateAPIView):
    queryset = Branch.objects.all().order_by('id')
    serializer_class = BranchSerializer
    permission_classes = [permissions.IsAuthenticated]

class BranchDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [permissions.IsAuthenticated]

class CustodyTransactionListView(generics.ListAPIView):
    """عرض عمليات العهدة لفرع محدد"""
    serializer_class = CustodyTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        branch_id = self.kwargs.get('branch_id')
        return CustodyTransaction.objects.filter(branch_id=branch_id).order_by('-created_at')


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def add_branch_custody(request, branch_id):
    """Add funds to a branch custody balance and record the ledger transaction."""
    serializer = AddCustodySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    branch = get_object_or_404(Branch, pk=branch_id)

    from .services import post_custody

    posting = post_custody(
        branch=branch,
        amount=serializer.validated_data['amount'],
        journey_number='MANUAL',
        transaction_type='add',
        source_key=f'branch:{branch.pk}:manual-add:{uuid.uuid4()}',
        notes=serializer.validated_data.get('notes', ''),
        actor=request.user,
        subject=branch,
        source='branch.custody.manual_add',
    )
    return Response(CustodyTransactionSerializer(posting).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def withdraw_branch_custody(request, branch_id):
    """Issue branch funds to a driver and record the matching payroll advance."""
    if request.user.role not in ('manager', 'staff'):
        raise permissions.PermissionDenied('سحب عهدة الفرع للسائقين متاح للإدارة فقط')

    serializer = WithdrawCustodySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    from apps.authentication.models import User
    from apps.journeys.models import Advance
    from .services import post_custody

    driver = get_object_or_404(
        User,
        pk=serializer.validated_data['driver_id'],
        role='driver',
        is_active=True,
    )

    with transaction.atomic():
        branch = get_object_or_404(Branch.objects.select_for_update(), pk=branch_id)
        amount = serializer.validated_data['amount']
        remaining = Decimal(str(branch.remaining_custody))
        if amount > remaining:
            return Response(
                {'amount': [f'المبلغ يتجاوز عهدة الفرع المتاحة ({remaining:.2f} ج.م)']},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reason = serializer.validated_data.get('reason', '').strip() or 'سحب عهدة للسائق من الفرع'
        advance = Advance.objects.create(
            journey=None,
            driver=driver,
            branch=branch,
            amount=amount,
            reason=reason,
            request_status='approved',
            is_deducted=False,
            given_by=request.user,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
        posting = post_custody(
            branch=branch,
            amount=amount,
            journey_number=f'ADV-{advance.pk}',
            transaction_type='deduct',
            source_key=f'branch:{branch.pk}:driver-advance:{advance.pk}',
            notes=reason,
            actor=request.user,
            driver=driver,
            subject=branch,
            source='branch.custody.driver_advance',
        )

    from apps.journeys.serializers import AdvanceSerializer
    return Response({
        'advance': AdvanceSerializer(advance).data,
        'transaction': CustodyTransactionSerializer(posting).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def headquarters_view(request):
    try:
        headquarters = Branch.get_headquarters()
        serializer = BranchSerializer(headquarters)
        return Response(serializer.data)
    except Branch.DoesNotExist:
        return Response({'error': 'لم يتم تحديد المقر الرئيسي'}, status=404)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def branch_custody_status(request, branch_id):
    """الحصول على حالة العهدة لفرع محدد"""
    try:
        branch = Branch.objects.get(id=branch_id)
        total_custody = Decimal(str(branch.funded_custody))
        remaining_custody = Decimal(str(branch.remaining_custody))
        used_custody = total_custody - remaining_custody
        percentage_used = float((used_custody / total_custody) * Decimal('100')) if total_custody > 0 else 0.0
        return Response({
            'branch_id': branch.id,
            'branch_name': branch.name,
            'total_custody': float(total_custody),
            'used_custody': float(used_custody),
            'remaining_custody': float(remaining_custody),
            'percentage_used': percentage_used,
        })
    except Branch.DoesNotExist:
        return Response({'error': 'الفرع غير موجود'}, status=404)


class CustodyAlertListView(generics.ListAPIView):
    """عرض التنبيهات"""
    serializer_class = CustodyAlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        branch_id = self.kwargs.get('branch_id')
        if branch_id:
            return CustodyAlert.objects.filter(branch_id=branch_id).order_by('-created_at')
        return CustodyAlert.objects.all().order_by('-created_at')


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def acknowledge_alert(request, alert_id):
    """تأكيد التنبيه"""
    try:
        alert = CustodyAlert.objects.get(id=alert_id)
        alert.is_acknowledged = True
        alert.acknowledged_at = timezone.now()
        alert.acknowledged_by = request.user.username
        alert.save()
        return Response(CustodyAlertSerializer(alert).data)
    except CustodyAlert.DoesNotExist:
        return Response({'error': 'التنبيه غير موجود'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def custody_statistics(request, branch_id):
    """الحصول على إحصائيات العهدة"""
    try:
        branch = Branch.objects.get(id=branch_id)
        
        # حساب الإحصائيات
        total_transactions = branch.custody_transactions.count()
        total_deducted = branch.custody_transactions.filter(
            transaction_type='deduct'
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_refunded = branch.custody_transactions.filter(
            transaction_type='refund'
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_added = branch.custody_transactions.filter(
            transaction_type='add'
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        # حساب التنبيهات
        total_alerts = branch.custody_alerts.count()
        unacknowledged_alerts = branch.custody_alerts.filter(is_acknowledged=False).count()
        critical_alerts = branch.custody_alerts.filter(alert_type='critical', is_acknowledged=False).count()
        
        total_custody = Decimal(str(branch.funded_custody))
        remaining_custody = Decimal(str(branch.remaining_custody))
        used_custody = total_custody - remaining_custody
        usage_percentage = round(float((used_custody / total_custody) * Decimal('100')) if total_custody else Decimal('0'), 2)

        return Response({
            'branch': {
                'id': branch.id,
                'name': branch.name,
                'code': branch.code,
            },
            'custody': {
                'total': float(total_custody),
                'remaining': float(remaining_custody),
                'used': float(used_custody),
                'usage_percentage': usage_percentage,
                'alert_threshold': branch.custody_alert_threshold,
            },
            'transactions': {
                'total': total_transactions,
                'deducted': float(total_deducted),
                'refunded': float(total_refunded),
                'added': float(total_added),
            },
            'alerts': {
                'total': total_alerts,
                'unacknowledged': unacknowledged_alerts,
                'critical': critical_alerts,
            }
        })
    except Branch.DoesNotExist:
        return Response({'error': 'الفرع غير موجود'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def all_branches_summary(request):
    """الحصول على ملخص جميع الفروع"""
    branches = Branch.objects.all()
    
    summary = []
    for branch in branches:
        summary.append({
            'id': branch.id,
            'name': branch.name,
            'code': branch.code,
            'total_custody': float(branch.funded_custody),
            'remaining_custody': float(branch.remaining_custody),
            'usage_percentage': round(branch.usage_percentage, 2),
            'unacknowledged_alerts': branch.custody_alerts.filter(is_acknowledged=False).count(),
            'critical_alerts': branch.custody_alerts.filter(alert_type='critical', is_acknowledged=False).count(),
        })
    
    return Response({
        'total_branches': len(summary),
        'branches': summary,
        'timestamp': timezone.now()
    })
