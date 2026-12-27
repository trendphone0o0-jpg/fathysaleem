from rest_framework import viewsets, permissions, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from django.db.models import Count, Q
from django.utils import timezone
from .models import Alert, AlertLog
from .serializers import AlertSerializer, AlertLogSerializer


class AlertViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة التنبيهات"""
    queryset = Alert.objects.select_related('vehicle', 'driver', 'acknowledged_by').all()
    serializer_class = AlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['alert_type', 'priority', 'status', 'vehicle', 'driver']
    search_fields = ['title', 'description']
    ordering_fields = ['-priority', '-created_at']
    
    @action(detail=False, methods=['get'])
    def active(self, request):
        """التنبيهات النشطة"""
        from apps.maintenance.services import sync_monthly_inspection_alerts

        sync_monthly_inspection_alerts()
        alerts = self.get_queryset().filter(status='active').order_by('-priority', '-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def urgent(self, request):
        """التنبيهات العاجلة"""
        alerts = self.get_queryset().filter(
            priority='urgent',
            status__in=['active', 'acknowledged']
        ).order_by('-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_type(self, request):
        """التنبيهات حسب النوع"""
        alert_type = request.query_params.get('type')
        if not alert_type:
            return Response({'error': 'type مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        alerts = self.get_queryset().filter(alert_type=alert_type).order_by('-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        """التنبيهات غير المقروءة"""
        alerts = self.get_queryset().filter(is_read=False).order_by('-priority', '-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """تحديد التنبيه كمقروء"""
        alert = self.get_object()
        alert.is_read = True
        alert.save()
        return Response(self.get_serializer(alert).data)
    
    @action(detail=True, methods=['post'])
    def acknowledge(self, request, pk=None):
        """الإقرار بالتنبيه"""
        alert = self.get_object()
        alert.status = 'acknowledged'
        alert.acknowledged_at = timezone.now()
        alert.acknowledged_by = request.user
        alert.save()
        return Response(self.get_serializer(alert).data)
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """حل التنبيه"""
        alert = self.get_object()
        alert.status = 'resolved'
        alert.save()
        
        # نقل إلى السجل
        AlertLog.objects.create(
            alert_type=alert.alert_type,
            priority=alert.priority,
            vehicle=alert.vehicle,
            driver=alert.driver,
            title=alert.title,
            description=alert.description,
            action_taken=request.data.get('action_taken', ''),
            resolved_by=request.user
        )
        
        return Response(self.get_serializer(alert).data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """إحصائيات التنبيهات"""
        stats = {
            'total': Alert.objects.count(),
            'active': Alert.objects.filter(status='active').count(),
            'acknowledged': Alert.objects.filter(status='acknowledged').count(),
            'resolved': Alert.objects.filter(status='resolved').count(),
            'by_priority': Alert.objects.values('priority').annotate(count=Count('id')),
            'by_type': Alert.objects.values('alert_type').annotate(count=Count('id')),
            'unread': Alert.objects.filter(is_read=False).count(),
            'urgent_active': Alert.objects.filter(priority='urgent', status='active').count(),
        }
        return Response(stats)
    
    @action(detail=False, methods=['get'])
    def vehicle_alerts(self, request):
        """تنبيهات السيارة"""
        vehicle_id = request.query_params.get('vehicle_id')
        if not vehicle_id:
            return Response({'error': 'vehicle_id مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        alerts = self.get_queryset().filter(vehicle_id=vehicle_id).order_by('-priority', '-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def driver_alerts(self, request):
        """تنبيهات السائق"""
        driver_id = request.query_params.get('driver_id')
        if not driver_id:
            return Response({'error': 'driver_id مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        alerts = self.get_queryset().filter(driver_id=driver_id).order_by('-priority', '-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)


class AlertLogViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet لسجل التنبيهات (للقراءة فقط)"""
    queryset = AlertLog.objects.select_related('vehicle', 'driver', 'resolved_by').all()
    serializer_class = AlertLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['alert_type', 'priority', 'vehicle', 'driver']
    search_fields = ['title', 'description']
    ordering_fields = ['-created_at']


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def alerts_center_dashboard(request):
    """لوحة معلومات مركز التنبيهات"""
    from apps.maintenance.services import sync_monthly_inspection_alerts

    sync_monthly_inspection_alerts()
    
    # التنبيهات النشطة حسب الأولوية
    by_priority = {
        'urgent': Alert.objects.filter(priority='urgent', status='active').count(),
        'high': Alert.objects.filter(priority='high', status='active').count(),
        'medium': Alert.objects.filter(priority='medium', status='active').count(),
        'low': Alert.objects.filter(priority='low', status='active').count(),
    }
    
    # التنبيهات حسب النوع
    by_type = {}
    for choice in Alert.ALERT_TYPE_CHOICES:
        count = Alert.objects.filter(alert_type=choice[0], status='active').count()
        if count > 0:
            by_type[choice[1]] = count
    
    # التنبيهات المعلقة (لم تُقرأ)
    pending = Alert.objects.filter(status='active', is_read=False).count()
    
    # أكثر السيارات مشاكل
    problematic_vehicles = Alert.objects.filter(
        status='active',
        vehicle__isnull=False
    ).values('vehicle__plate_number').annotate(
        alert_count=Count('id')
    ).order_by('-alert_count')[:10]
    
    # أكثر السائقين مشاكل
    problematic_drivers = Alert.objects.filter(
        status='active',
        driver__isnull=False
    ).values('driver__user__first_name').annotate(
        alert_count=Count('id')
    ).order_by('-alert_count')[:5]
    
    # آخر التنبيهات
    recent = Alert.objects.filter(status='active').order_by('-created_at')[:5]
    recent_serializer = AlertSerializer(recent, many=True)
    
    return Response({
        'total_active': Alert.objects.filter(status='active').count(),
        'by_priority': by_priority,
        'by_type': by_type,
        'pending': pending,
        'problematic_vehicles': list(problematic_vehicles),
        'problematic_drivers': list(problematic_drivers),
        'recent_alerts': recent_serializer.data
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def bulk_acknowledge_alerts(request):
    """الإقرار بمجموعة من التنبيهات"""
    alert_ids = request.data.get('alert_ids', [])
    
    if not alert_ids:
        return Response({'error': 'alert_ids مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
    
    alerts = Alert.objects.filter(id__in=alert_ids, status='active')
    updated = alerts.update(
        status='acknowledged',
        acknowledged_at=timezone.now(),
        acknowledged_by=request.user
    )
    
    return Response({
        'updated': updated,
        'message': f'تم الإقرار بـ {updated} تنبيهات'
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def bulk_mark_read_alerts(request):
    """تحديد مجموعة من التنبيهات كمقروءة"""
    alert_ids = request.data.get('alert_ids', [])
    
    if not alert_ids:
        return Response({'error': 'alert_ids مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
    
    updated = Alert.objects.filter(id__in=alert_ids, is_read=False).update(is_read=True)
    
    return Response({
        'updated': updated,
        'message': f'تم تحديد {updated} تنبيهات كمقروءة'
    })
