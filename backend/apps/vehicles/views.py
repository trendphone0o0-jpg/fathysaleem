from rest_framework import generics, permissions, status, viewsets, serializers
from rest_framework.decorators import api_view, action, permission_classes
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Q, Count
from django.db.models import Sum
from django.utils import timezone
from apps.traffic.models import TrafficViolation, TrafficDocument
from apps.traffic.serializers import TrafficViolationSerializer, TrafficDocumentSerializer
from apps.maintenance.models import Maintenance
from apps.maintenance.serializers import MaintenanceSerializer
from apps.reports.models import EntityDocument, EntityTimelineEvent, EntityComplianceRecord
from apps.reports.serializers import EntityDocumentSerializer, EntityTimelineEventSerializer, EntityComplianceRecordSerializer
from .models import (
    Vehicle, VehicleStatusHistory, Trailer, VehicleLifecycleTimeline,
    TrailerPhoneNumber, TrailerMaintenanceLog, TrailerAssignment
)
from .serializers import (
    VehicleSerializer, VehicleStatusHistorySerializer, TrailerSerializer, 
    VehicleLifecycleTimelineSerializer, TrailerPhoneNumberSerializer, TrailerMaintenanceLogSerializer, TrailerAssignmentSerializer
)

class TrailerListCreateView(generics.ListCreateAPIView):
    queryset = Trailer.objects.select_related('branch').all()
    serializer_class = TrailerSerializer
    permission_classes = [permissions.IsAuthenticated]

class TrailerDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Trailer.objects.select_related('branch').all()
    serializer_class = TrailerSerializer
    permission_classes = [permissions.IsAuthenticated]

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def available_trailers(request):
    trailers = Trailer.objects.filter(status='available').select_related('branch')
    serializer = TrailerSerializer(trailers, many=True)
    return Response(serializer.data)

class VehicleListCreateView(generics.ListCreateAPIView):
    queryset = Vehicle.objects.select_related('branch', 'trailer').all()
    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated]

class VehicleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Vehicle.objects.select_related('branch', 'trailer').all()
    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated]

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def available_vehicles(request):
    """Return vehicles that are available for journeys"""
    # استبعد المركبات في الرحلات والصيانة فقط
    vehicles = Vehicle.objects.exclude(
        status__in=['in_journey', 'maintenance', 'retired']
    ).select_related('branch', 'trailer').order_by('plate_number')
    serializer = VehicleSerializer(vehicles, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicle_360(request, vehicle_id):
    """بطاقة السيارة الموحدة: التشغيل والصيانة والمرور والوثائق والتاريخ والتكلفة."""
    try:
        vehicle = Vehicle.objects.select_related('branch', 'trailer', 'responsible_person').get(pk=vehicle_id)
    except Vehicle.DoesNotExist:
        return Response({'detail': 'المركبة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

    from apps.journeys.models import Journey
    from apps.vehicles.serializers import TrailerSerializer
    from django.contrib.contenttypes.models import ContentType
    from apps.spare_parts.models import MaintenanceSparePartUsage, SparePartUnit
    from apps.spare_parts.serializers import SparePartUnitSerializer

    vehicle_type = ContentType.objects.get_for_model(Vehicle)
    maintenance = Maintenance.objects.filter(vehicle=vehicle).select_related('vehicle').order_by('-start_date')
    installed_units = SparePartUnit.objects.filter(
        vehicle=vehicle,
        status='installed',
    ).select_related('spare_part', 'category').order_by('category__name', 'spare_part__name')
    component_history = MaintenanceSparePartUsage.objects.filter(
        maintenance__vehicle=vehicle,
    ).select_related(
        'maintenance', 'spare_part', 'replaced_unit__spare_part',
    ).prefetch_related('part_units').order_by('-usage_date')[:50]
    journeys = Journey.objects.filter(vehicle=vehicle).select_related('driver', 'trailer').order_by('-start_date')
    violations = TrafficViolation.objects.filter(vehicle=vehicle).select_related('driver', 'created_by')
    traffic_documents = TrafficDocument.objects.filter(vehicle=vehicle)
    documents = EntityDocument.objects.filter(content_type=vehicle_type, object_id=vehicle.id)
    timeline = EntityTimelineEvent.objects.filter(content_type=vehicle_type, object_id=vehicle.id)
    compliance = EntityComplianceRecord.objects.filter(content_type=vehicle_type, object_id=vehicle.id)
    assignments = TrailerAssignment.objects.filter(vehicle=vehicle).select_related('trailer', 'assigned_by')

    return Response({
        'profile': VehicleSerializer(vehicle).data,
        'operations': {
            'journeys_count': journeys.count(),
            'active_journeys': journeys.filter(status='on_way').count(),
            'journeys': [
                {
                    'id': journey.id,
                    'journey_number': journey.journey_number,
                    'status': journey.status,
                    'start_date': journey.start_date,
                    'end_date': journey.end_date,
                    'driver_name': journey.driver.get_full_name() or journey.driver.username,
                    'trailer': journey.trailer.plate_number if journey.trailer else None,
                    'total_distance': journey.total_distance,
                }
                for journey in journeys[:20]
            ],
        },
        'maintenance': {
            'count': maintenance.count(),
            'open_count': maintenance.exclude(status__in=['completed', 'cancelled']).count(),
            'total_cost': maintenance.aggregate(total=Sum('total_cost'))['total'] or 0,
            'records': MaintenanceSerializer(maintenance[:20], many=True).data,
        },
        'components': {
            'installed': SparePartUnitSerializer(installed_units, many=True).data,
            'history': [
                {
                    'id': usage.id,
                    'maintenance_id': usage.maintenance_id,
                    'maintenance_type': usage.maintenance.get_type_display(),
                    'maintenance_status': usage.maintenance.get_status_display(),
                    'usage_date': usage.usage_date,
                    'spare_part_code': usage.spare_part.code,
                    'spare_part_name': usage.spare_part.name,
                    'quantity': usage.quantity_used,
                    'unit_cost': usage.unit_cost,
                    'total_cost': usage.total_cost,
                    'movement_type': usage.get_movement_type_display(),
                    'serial_numbers': [unit.serial_number for unit in usage.part_units.all()],
                    'replaced_serial_number': (
                        usage.replaced_unit.serial_number if usage.replaced_unit_id else None
                    ),
                    'notes': usage.notes,
                }
                for usage in component_history
            ],
        },
        'traffic': {
            'documents': TrafficDocumentSerializer(traffic_documents, many=True).data,
            'violations': TrafficViolationSerializer(violations, many=True).data,
            'unpaid_amount': violations.filter(status='pending').aggregate(total=Sum('amount'))['total'] or 0,
        },
        'documents': EntityDocumentSerializer(documents, many=True).data,
        'timeline': EntityTimelineEventSerializer(timeline[:50], many=True).data,
        'compliance': EntityComplianceRecordSerializer(compliance, many=True).data,
        'reports': {
            'maintenance_cost': maintenance.aggregate(total=Sum('total_cost'))['total'] or 0,
            'journey_distance': journeys.aggregate(total=Sum('total_distance'))['total'] or 0,
        },
        'trailer': TrailerSerializer(vehicle.trailer).data if vehicle.trailer else None,
        'trailer_assignments': TrailerAssignmentSerializer(assignments, many=True).data,
    })


class TrailerAssignmentViewSet(viewsets.ModelViewSet):
    queryset = TrailerAssignment.objects.select_related('vehicle', 'trailer', 'assigned_by').all()
    serializer_class = TrailerAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        vehicle_id = serializer.validated_data['vehicle'].id
        trailer_id = serializer.validated_data['trailer'].id
        with transaction.atomic():
            if TrailerAssignment.objects.filter(vehicle_id=vehicle_id, released_at__isnull=True).exists():
                raise serializers.ValidationError({'vehicle': 'السيارة مرتبطة بمقطورة نشطة بالفعل'})
            if TrailerAssignment.objects.filter(trailer_id=trailer_id, released_at__isnull=True).exists():
                raise serializers.ValidationError({'trailer': 'المقطورة مرتبطة بسيارة نشطة بالفعل'})
            assignment = serializer.save(assigned_by=self.request.user)
            assignment.vehicle.trailer = assignment.trailer
            assignment.vehicle.save(update_fields=['trailer', 'updated_at'])
            assignment.trailer.status = 'in_journey'
            assignment.trailer.save(update_fields=['status', 'updated_at'])

    @action(detail=True, methods=['post'])
    def release(self, request, pk=None):
        with transaction.atomic():
            assignment = self.get_object()
            if assignment.released_at:
                return Response({'detail': 'تم فك هذا الربط مسبقًا'}, status=status.HTTP_400_BAD_REQUEST)
            assignment.released_at = timezone.now()
            assignment.save(update_fields=['released_at'])
            if assignment.vehicle.trailer_id == assignment.trailer_id:
                assignment.vehicle.trailer = None
                assignment.vehicle.save(update_fields=['trailer', 'updated_at'])
            assignment.trailer.status = 'available'
            assignment.trailer.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(assignment).data)

@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def update_vehicle_status(request, vehicle_id):
    try:
        vehicle = Vehicle.objects.get(id=vehicle_id)
        new_status = request.data.get('status')
        notes = request.data.get('notes', '')
        
        valid_statuses = [choice[0] for choice in Vehicle.STATUS_CHOICES]
        if new_status not in valid_statuses:
            return Response({'error': 'الحالة غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
        
        with transaction.atomic():
            # Create status history record
            VehicleStatusHistory.objects.create(
                vehicle=vehicle,
                status=new_status,
                changed_by=request.user,
                notes=notes
            )
            
            # Update vehicle status
            vehicle.status = new_status
            vehicle.save()
        
        return Response({'message': 'تم تحديث حالة المركبة بنجاح'})
    except Vehicle.DoesNotExist:
        return Response({'error': 'المركبة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

class VehicleStatusHistoryListView(generics.ListAPIView):
    serializer_class = VehicleStatusHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        vehicle_id = self.kwargs['vehicle_id']
        return VehicleStatusHistory.objects.filter(vehicle_id=vehicle_id).select_related('vehicle', 'changed_by')

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def vehicles_by_lifecycle_status(request):
    """Get vehicles grouped by lifecycle status"""
    statuses = ['maintenance', 'pending_license', 'ready', 'active', 'retired']
    lifecycle_data = {}
    
    for status_choice in statuses:
        vehicles = Vehicle.objects.filter(status=status_choice).select_related(
            'branch', 'responsible_person', 'trailer'
        )
        lifecycle_data[status_choice] = VehicleSerializer(vehicles, many=True).data
    
    return Response(lifecycle_data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def lifecycle_statistics(request):
    """Get lifecycle statistics"""
    total_vehicles = Vehicle.objects.count()
    stats = {
        'total': total_vehicles,
        'maintenance': Vehicle.objects.filter(status='maintenance').count(),
        'pending_license': Vehicle.objects.filter(status='pending_license').count(),
        'ready': Vehicle.objects.filter(status='ready').count(),
        'active': Vehicle.objects.filter(status='active').count(),
        'retired': Vehicle.objects.filter(status='retired').count(),
    }
    return Response(stats)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def move_vehicle_lifecycle(request, vehicle_id):
    """Move vehicle to next lifecycle status with full tracking"""
    try:
        vehicle = Vehicle.objects.get(id=vehicle_id)
        new_status = request.data.get('status')
        notes = request.data.get('notes', '')
        
        valid_statuses = [choice[0] for choice in Vehicle.STATUS_CHOICES]
        if new_status not in valid_statuses:
            return Response({'error': 'الحالة غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
        
        old_status = vehicle.status
        
        with transaction.atomic():
            # Create lifecycle timeline record
            VehicleLifecycleTimeline.objects.create(
                vehicle=vehicle,
                from_status=old_status,
                to_status=new_status,
                changed_by=request.user,
                notes=notes
            )
            
            # Create status history record
            VehicleStatusHistory.objects.create(
                vehicle=vehicle,
                status=new_status,
                changed_by=request.user,
                notes=notes
            )
            
            # Update vehicle
            vehicle.status = new_status
            if request.data.get('responsible_person'):
                vehicle.responsible_person_id = request.data.get('responsible_person')
            vehicle.save()
        
        serializer = VehicleSerializer(vehicle)
        return Response({
            'message': 'تم نقل المركبة بنجاح',
            'vehicle': serializer.data
        })
    except Vehicle.DoesNotExist:
        return Response({'error': 'المركبة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)

class VehicleLifecycleTimelineListView(generics.ListAPIView):
    """Get lifecycle timeline for a specific vehicle"""
    serializer_class = VehicleLifecycleTimelineSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        vehicle_id = self.kwargs['vehicle_id']
        return VehicleLifecycleTimeline.objects.filter(vehicle_id=vehicle_id).select_related('vehicle', 'changed_by').order_by('-changed_at')


# ==================== Trailer Phone Numbers ====================

class TrailerPhoneNumberViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة أرقام هواتف المقاطير"""
    serializer_class = TrailerPhoneNumberSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        trailer_id = self.kwargs.get('trailer_id')
        if trailer_id:
            return TrailerPhoneNumber.objects.filter(trailer_id=trailer_id)
        return TrailerPhoneNumber.objects.all()
    
    def perform_create(self, serializer):
        trailer_id = self.kwargs.get('trailer_id')
        trailer = Trailer.objects.get(id=trailer_id)
        serializer.save(trailer=trailer)
    
    @action(detail=False, methods=['post'])
    def add_phone(self, request):
        """إضافة رقم هاتف جديد للمقطورة"""
        trailer_id = self.kwargs.get('trailer_id')
        phone_number = request.data.get('phone_number')
        phone_type = request.data.get('phone_type', 'primary')
        
        try:
            trailer = Trailer.objects.get(id=trailer_id)
            phone = TrailerPhoneNumber.objects.create(
                trailer=trailer,
                phone_number=phone_number,
                phone_type=phone_type
            )
            serializer = self.get_serializer(phone)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Trailer.DoesNotExist:
            return Response({'error': 'المقطورة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=True, methods=['delete'])
    def delete_phone(self, request, pk=None):
        """حذف رقم هاتف"""
        try:
            phone = self.get_object()
            phone.delete()
            return Response({'message': 'تم حذف الرقم بنجاح'})
        except TrailerPhoneNumber.DoesNotExist:
            return Response({'error': 'الرقم غير موجود'}, status=status.HTTP_404_NOT_FOUND)


# ==================== Trailer Maintenance Logs ====================

class TrailerMaintenanceLogViewSet(viewsets.ModelViewSet):
    """ViewSet لإدارة سجلات صيانة المقاطير"""
    serializer_class = TrailerMaintenanceLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        trailer_id = self.kwargs.get('trailer_id')
        if trailer_id:
            return TrailerMaintenanceLog.objects.filter(trailer_id=trailer_id).order_by('-maintenance_date')
        return TrailerMaintenanceLog.objects.all().order_by('-maintenance_date')
    
    def perform_create(self, serializer):
        trailer_id = self.kwargs.get('trailer_id')
        trailer = Trailer.objects.get(id=trailer_id)
        
        with transaction.atomic():
            # إنشاء سجل الصيانة
            maintenance_log = serializer.save(trailer=trailer, created_by=self.request.user)
            
            # تحديث موعد الصيانة التالية في المقطورة
            if maintenance_log.next_maintenance_date:
                trailer.next_maintenance_date = maintenance_log.next_maintenance_date
                trailer.save()
    
    @action(detail=False, methods=['post'])
    def log_maintenance(self, request):
        """تسجيل صيانة جديدة للمقطورة"""
        trailer_id = self.kwargs.get('trailer_id')
        
        try:
            trailer = Trailer.objects.get(id=trailer_id)
            
            maintenance_data = {
                'trailer': trailer.id,
                'maintenance_type': request.data.get('maintenance_type'),
                'maintenance_date': request.data.get('maintenance_date'),
                'description': request.data.get('description'),
                'cost': request.data.get('cost'),
                'technician_name': request.data.get('technician_name'),
                'next_maintenance_date': request.data.get('next_maintenance_date'),
                'created_by': request.user.id,
            }
            
            serializer = self.get_serializer(data=maintenance_data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Trailer.DoesNotExist:
            return Response({'error': 'المقطورة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=False, methods=['get'])
    def maintenance_history(self, request):
        """الحصول على سجل الصيانة الكامل للمقطورة"""
        trailer_id = self.kwargs.get('trailer_id')
        try:
            maintenance_logs = self.get_queryset()
            serializer = self.get_serializer(maintenance_logs, many=True)
            return Response(serializer.data)
        except Trailer.DoesNotExist:
            return Response({'error': 'المقطورة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)


# ==================== Trailer Statistics ====================

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def trailer_statistics(request):
    """إحصائيات المقاطير"""
    stats = {
        'total': Trailer.objects.count(),
        'available': Trailer.objects.filter(status='available').count(),
        'in_journey': Trailer.objects.filter(status='in_journey').count(),
        'in_maintenance': Trailer.objects.filter(status='in_maintenance').count(),
        'broken': Trailer.objects.filter(status='broken').count(),
        'excellent_condition': Trailer.objects.filter(condition_status='excellent').count(),
        'good_condition': Trailer.objects.filter(condition_status='good').count(),
        'fair_condition': Trailer.objects.filter(condition_status='fair').count(),
        'poor_condition': Trailer.objects.filter(condition_status='poor').count(),
    }
    return Response(stats)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def trailer_maintenance_due(request):
    """المقاطير التي تحتاج إلى صيانة"""
    from datetime import date
    trailers = Trailer.objects.filter(next_maintenance_date__lte=date.today())
    serializer = TrailerSerializer(trailers, many=True)
    return Response({
        'count': trailers.count(),
        'trailers': serializer.data
    })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def trailer_insurance_expiry(request):
    """المقاطير التي انتهى أو ينتهي التأمين لها"""
    from datetime import date, timedelta
    # المقاطير التي انتهى التأمين لها خلال 30 يوم
    days_ahead = request.query_params.get('days', 30)
    try:
        days_ahead = int(days_ahead)
    except:
        days_ahead = 30
    
    expiry_date = date.today() + timedelta(days=days_ahead)
    trailers = Trailer.objects.filter(
        insurance_expiry__isnull=False,
        insurance_expiry__lte=expiry_date
    )
    serializer = TrailerSerializer(trailers, many=True)
    return Response({
        'count': trailers.count(),
        'trailers': serializer.data
    })
