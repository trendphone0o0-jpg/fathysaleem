from decimal import Decimal, InvalidOperation
from rest_framework import generics, viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, F
from .models import SystemSettings, OilType, OilTopUp, VehicleOilLevel
from .serializers import (
    SystemSettingsSerializer,
    OilTypeSerializer,
    OilTopUpSerializer,
    VehicleOilLevelSerializer,
)


def _apply_oil_top_up(top_up):
    level, created = VehicleOilLevel.objects.select_for_update().get_or_create(
        vehicle=top_up.vehicle,
        oil_type=top_up.oil_type,
    )
    if not created and top_up.odometer_at_refill < level.last_refill_odometer:
        raise ValidationError({
            'odometer_at_refill': 'قراءة العداد أقل من آخر قراءة مسجلة لهذا الزيت'
        })

    remaining_liters = level.estimated_remaining_liters if not created else Decimal('0')
    level.current_liters = remaining_liters + top_up.liters
    level.last_refill_date = top_up.refill_date
    level.last_refill_amount = top_up.liters
    level.last_refill_odometer = top_up.odometer_at_refill
    level.save()
    return level


class SystemSettingsViewSet(viewsets.ModelViewSet):
    """إدارة إعدادات النظام"""
    serializer_class = SystemSettingsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SystemSettings.objects.all()

    def update(self, request, *args, **kwargs):
        """تحديث الإعدادات"""
        instance = SystemSettings.get_settings()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(updated_by=request.user)
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class OilTypeViewSet(viewsets.ModelViewSet):
    """إدارة أنواع الزيوت"""
    queryset = OilType.objects.filter(is_active=True)
    serializer_class = OilTypeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save()

    def perform_update(self, serializer):
        serializer.save()


class VehicleOilLevelViewSet(viewsets.ModelViewSet):
    """إدارة مستويات الزيوت للسيارات"""
    serializer_class = VehicleOilLevelSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = VehicleOilLevel.objects.select_related('vehicle', 'oil_type')
        
        # تصفية حسب السيارة
        vehicle_id = self.request.query_params.get('vehicle_id')
        if vehicle_id:
            queryset = queryset.filter(vehicle_id=vehicle_id)
        
        # تصفية حسب نوع الزيت
        oil_type_id = self.request.query_params.get('oil_type_id')
        if oil_type_id:
            queryset = queryset.filter(oil_type_id=oil_type_id)
        
        # عرض التنبيهات فقط
        alerts_only = self.request.query_params.get('alerts_only')
        if alerts_only:
            queryset = queryset.filter(
                Q(current_liters__lt=F('oil_type__warning_threshold_liters')) |
                Q(current_liters__lt=F('oil_type__min_required_liters'))
            )
        
        return queryset.order_by('vehicle__plate_number', 'oil_type__name')


class OilTopUpListCreateView(generics.ListCreateAPIView):
    serializer_class = OilTopUpSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = OilTopUp.objects.select_related('vehicle', 'oil_type').all()
        vehicle_id = self.request.query_params.get('vehicle')
        if vehicle_id:
            queryset = queryset.filter(vehicle_id=vehicle_id)
        return queryset

    def perform_create(self, serializer):
        with transaction.atomic():
            top_up = serializer.save()
            _apply_oil_top_up(top_up)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def get_oil_alerts(request):
    """الحصول على تنبيهات الزيوت الحرجة"""
    try:
        # جلب جميع مستويات الزيوت مع العلاقات
        alerts = VehicleOilLevel.objects.select_related(
            'vehicle', 'oil_type'
        ).filter(
            Q(current_liters__lt=F('oil_type__min_required_liters')) |
            Q(current_liters__lt=F('oil_type__warning_threshold_liters'))
        )
        
        serializer = VehicleOilLevelSerializer(alerts, many=True)
        
        # تصنيف التنبيهات
        critical_alerts = [a for a in alerts if a.is_critical]
        warning_alerts = [a for a in alerts if a.is_below_warning and not a.is_critical]
        
        return Response({
            'total': alerts.count(),
            'critical_count': len(critical_alerts),
            'warning_count': len(warning_alerts),
            'alerts': serializer.data
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response(
            {'error': str(e), 'details': 'فشل في جلب التنبيهات'},
            status=status.HTTP_400_BAD_REQUEST
        )


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def refill_oil(request, vehicle_id, oil_type_id=None):
    """تعبئة الزيت للسيارة"""
    try:
        from django.utils import timezone
        from apps.vehicles.models import Vehicle

        vehicle = Vehicle.objects.select_related('oil_type').get(id=vehicle_id)
        oil_type_id = oil_type_id or request.data.get('oil_type_id') or vehicle.oil_type_id
        if not oil_type_id:
            return Response(
                {'error': 'لم يتم تحديد نوع الزيت لهذه السيارة'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            amount = Decimal(str(request.data.get('amount', '0')))
            odometer = int(request.data.get('odometer', vehicle.current_mileage))
        except (InvalidOperation, TypeError, ValueError):
            return Response({'error': 'الكمية أو قراءة العداد غير صالحة'}, status=status.HTTP_400_BAD_REQUEST)
        if amount <= 0 or odometer < 0:
            return Response({'error': 'أدخل كمية زيت وقراءة عداد صحيحتين'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            vehicle = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
            oil_type = OilType.objects.get(pk=oil_type_id)
            top_up = OilTopUp.objects.create(
                vehicle=vehicle,
                oil_type=oil_type,
                odometer_at_refill=odometer,
                liters=amount,
                cost=Decimal(str(request.data.get('cost', '0') or '0')),
                performed_by=request.data.get('performed_by', ''),
                invoice_number=request.data.get('invoice_number', ''),
                notes=request.data.get('notes', ''),
            )
            oil_level = _apply_oil_top_up(top_up)
        
        serializer = VehicleOilLevelSerializer(oil_level)
        return Response(serializer.data)
    except VehicleOilLevel.DoesNotExist:
        return Response(
            {'error': 'مستوى الزيت غير موجود'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Vehicle.DoesNotExist:
        return Response(
            {'error': 'السيارة غير موجودة'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
