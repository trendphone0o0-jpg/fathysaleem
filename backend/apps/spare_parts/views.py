from decimal import Decimal, InvalidOperation

from rest_framework import viewsets, filters, status, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db import models, transaction
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.db.models import Q, F, Sum
from .models import (
    SparePartCategory, Warehouse, Supplier, SparePart,
    WarehouseStock, PurchaseInvoice, PurchaseInvoiceItem,
    MaintenanceSparePartUsage, StockAlert, StockMovement
    , MaterialRequest, MaterialRequestItem
    , RemovedPart, PurchaseOrder
    , GoodsReceipt, GoodsReceiptItem, PurchaseBackorder, SupplierInstallment, SupplierPayment
    , SparePartUnit, SparePartRepairOrder, StockTransfer, StockTransferItem,
    Stocktake, StocktakeItem
)
from .serializers import (
    SparePartCategorySerializer, WarehouseSerializer, SupplierSerializer, SparePartSerializer,
    WarehouseStockSerializer, PurchaseInvoiceSerializer, CreatePurchaseInvoiceSerializer,
    PurchaseInvoiceItemSerializer, MaintenanceSparePartUsageSerializer, StockAlertSerializer
    , StockMovementSerializer
    , MaterialRequestSerializer
    , RemovedPartSerializer, PurchaseOrderSerializer
    ,     GoodsReceiptSerializer, PurchaseBackorderSerializer, SupplierInstallmentSerializer, SupplierPaymentSerializer
    , SparePartUnitSerializer, SparePartRepairOrderSerializer, StockTransferSerializer,
    StocktakeSerializer
)
from .services import (
    create_part_units,
    create_maintenance_usage,
    delete_maintenance_usage,
    update_maintenance_usage,
    sync_purchase_backorder,
    unit_status_for_warehouse,
)


def _parse_non_negative_integer(value):
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if (
        not parsed.is_finite()
        or parsed < 0
        or parsed != parsed.to_integral_value()
        or parsed > 2147483647
    ):
        return None
    return int(parsed)


def _move_part_unit(unit, warehouse, user, source_type='manual', source_id=None):
    old_warehouse = unit.warehouse
    if old_warehouse and old_warehouse.pk != warehouse.pk:
        old_stock = WarehouseStock.objects.select_for_update().filter(
            warehouse=old_warehouse, spare_part=unit.spare_part,
        ).first()
        if not old_stock or old_stock.quantity < 1:
            raise serializers.ValidationError({'detail': 'رصيد المخزن لا يتطابق مع القطعة المسلسلة'})
        old_stock.quantity -= 1
        old_stock.save(update_fields=['quantity', 'last_updated'])
        StockMovement.objects.create(
            warehouse=old_warehouse,
            spare_part=unit.spare_part,
            quantity_delta=-1,
            balance_after=old_stock.quantity,
            source_type=source_type,
            source_id=source_id,
            created_by=user.username if user and user.is_authenticated else '',
        )

    if not old_warehouse or old_warehouse.pk != warehouse.pk:
        new_stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
            warehouse=warehouse, spare_part=unit.spare_part, defaults={'quantity': 0},
        )
        new_stock.quantity += 1
        new_stock.save(update_fields=['quantity', 'last_updated'])
        StockMovement.objects.create(
            warehouse=warehouse,
            spare_part=unit.spare_part,
            quantity_delta=1,
            balance_after=new_stock.quantity,
            source_type=source_type,
            source_id=source_id,
            created_by=user.username if user and user.is_authenticated else '',
        )
    unit.warehouse = warehouse


def _record_stock_increase(warehouse, spare_part, quantity, user, source_type, source_id):
    stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
        warehouse=warehouse,
        spare_part=spare_part,
        defaults={'quantity': 0},
    )
    stock.quantity += quantity
    stock.save(update_fields=['quantity', 'last_updated'])
    StockMovement.objects.create(
        warehouse=warehouse,
        spare_part=spare_part,
        quantity_delta=quantity,
        balance_after=stock.quantity,
        source_type=source_type,
        source_id=source_id,
        created_by=user.username if user and user.is_authenticated else '',
    )


def _inspect_removed_part(removed_part_id, request):
    with transaction.atomic():
        removed_part = RemovedPart.objects.select_for_update().select_related(
            'vehicle__branch', 'trailer__branch', 'spare_part', 'maintenance'
        ).get(pk=removed_part_id)
        if removed_part.status != 'awaiting_inspection':
            raise serializers.ValidationError({'detail': 'القطعة ليست بانتظار الفحص'})
        outcome = request.data.get('outcome')
        if outcome not in {'reconditioning', 'scrapped'}:
            raise serializers.ValidationError({'detail': 'يجب تحديد النتيجة: reconditioning أو scrapped'})
        service_center_id = request.data.get('service_center')
        warehouse_type = 'maintenance' if outcome == 'reconditioning' else 'scrap'
        branch = removed_part.vehicle.branch if removed_part.vehicle_id else removed_part.trailer.branch
        warehouse = Warehouse.objects.filter(
            branch=branch,
            warehouse_type=warehouse_type,
            is_active=True,
        ).first()
        if not warehouse:
            raise serializers.ValidationError({'detail': 'لا يوجد مخزن نشط للقطع المحدد لهذا الفرع'})

        units = list(removed_part.part_units.select_for_update().select_related(
            'spare_part', 'warehouse', 'category'
        ).all())
        if not units:
            _record_stock_increase(
                warehouse,
                removed_part.spare_part,
                removed_part.quantity,
                request.user,
                'removed_return',
                removed_part.pk,
            )
            units = create_part_units(
                warehouse,
                removed_part.spare_part,
                removed_part.quantity,
                condition='new',
            )
            removed_part.part_units.set(units)
        else:
            for unit in units:
                _move_part_unit(unit, warehouse, request.user, 'removed_return', removed_part.pk)
                unit.status = 'maintenance' if outcome == 'reconditioning' else 'scrap'
                unit.save(update_fields=['warehouse', 'status', 'updated_at'])

        removed_part.status = outcome
        removed_part.inspection_notes = request.data.get('inspection_notes', removed_part.inspection_notes)
        removed_part.scrap_value = request.data.get('scrap_value', removed_part.scrap_value)
        removed_part.inspected_at = timezone.now()
        removed_part.service_center_id = service_center_id if outcome == 'reconditioning' else None
        removed_part.return_warehouse = warehouse
        if outcome == 'scrapped':
            removed_part.processed_at = timezone.now()
        removed_part.save(update_fields=[
            'status', 'inspection_notes', 'scrap_value', 'inspected_at',
            'processed_at', 'service_center', 'return_warehouse', 'updated_at',
        ])
    return removed_part


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = StockMovement.objects.select_related('warehouse__branch', 'spare_part').all()
    serializer_class = StockMovementSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['warehouse', 'spare_part', 'source_type']
    search_fields = ['spare_part__code', 'spare_part__name', 'warehouse__name', 'created_by']
    ordering_fields = ['created_at', 'quantity_delta', 'balance_after']

    def get_queryset(self):
        queryset = super().get_queryset()
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        parsed_start = parse_date(start_date) if start_date else None
        parsed_end = parse_date(end_date) if end_date else None
        if start_date and not parsed_start:
            raise serializers.ValidationError({'start_date': 'استخدم صيغة YYYY-MM-DD'})
        if end_date and not parsed_end:
            raise serializers.ValidationError({'end_date': 'استخدم صيغة YYYY-MM-DD'})
        if parsed_start and parsed_end and parsed_start > parsed_end:
            raise serializers.ValidationError({'end_date': 'تاريخ النهاية يجب ألا يسبق تاريخ البداية'})
        if parsed_start:
            queryset = queryset.filter(created_at__date__gte=parsed_start)
        if parsed_end:
            queryset = queryset.filter(created_at__date__lte=parsed_end)
        return queryset


class StockTransferViewSet(viewsets.ModelViewSet):
    queryset = StockTransfer.objects.select_related(
        'source_warehouse__branch', 'destination_warehouse__branch',
        'requested_by', 'approved_by', 'dispatched_by', 'received_by',
    ).prefetch_related('items__spare_part', 'items__units')
    serializer_class = StockTransferSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'post', 'head', 'options']
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'source_warehouse', 'destination_warehouse']
    search_fields = ['transfer_number', 'source_warehouse__name', 'destination_warehouse__name']

    def _may_manage_warehouse(self, warehouse, user):
        return (
            user.is_superuser
            or user.role == 'manager'
            or warehouse.responsible_person_id is None
            or warehouse.responsible_person_id == user.pk
        )

    def _manager_required(self, request):
        if not (request.user.is_superuser or request.user.role == 'manager'):
            return Response({'detail': 'اعتماد التحويل متاح لمدير النظام أو مدير الفرع فقط'}, status=status.HTTP_403_FORBIDDEN)
        return None

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        denied = self._manager_required(request)
        if denied:
            return denied
        with transaction.atomic():
            transfer = StockTransfer.objects.select_for_update().get(pk=pk)
            if transfer.status != 'submitted':
                return Response({'detail': 'لا يمكن اعتماد هذا التحويل في حالته الحالية'}, status=status.HTTP_400_BAD_REQUEST)
            transfer.status = 'approved'
            transfer.approved_by = request.user
            transfer.approved_at = timezone.now()
            transfer.save(update_fields=['status', 'approved_by', 'approved_at'])
        return Response(self.get_serializer(transfer).data)

    @action(detail=True, methods=['post'])
    def dispatch_stock(self, request, pk=None):
        with transaction.atomic():
            transfer = StockTransfer.objects.select_for_update().select_related(
                'source_warehouse',
            ).get(pk=pk)
            if transfer.status != 'approved':
                return Response({'detail': 'يجب اعتماد التحويل قبل صرفه من مخزن المصدر'}, status=status.HTTP_400_BAD_REQUEST)
            if not self._may_manage_warehouse(transfer.source_warehouse, request.user):
                return Response({'detail': 'صرف التحويل متاح لأمين مخزن المصدر أو مدير'}, status=status.HTTP_403_FORBIDDEN)

            items = list(StockTransferItem.objects.select_for_update().select_related(
                'spare_part',
            ).filter(transfer=transfer).order_by('spare_part_id'))
            source_stocks = {}
            transfer_units = {}
            source_unit_status = unit_status_for_warehouse(transfer.source_warehouse.warehouse_type)
            for item in items:
                stock = WarehouseStock.objects.select_for_update().filter(
                    warehouse=transfer.source_warehouse,
                    spare_part=item.spare_part,
                ).first()
                if not stock or stock.quantity < item.quantity:
                    return Response({
                        'detail': f'الرصيد غير كافٍ للصنف {item.spare_part.code}',
                        'available_quantity': stock.quantity if stock else 0,
                        'requested_quantity': item.quantity,
                    }, status=status.HTTP_400_BAD_REQUEST)

                units = list(item.units.select_for_update().order_by('pk'))
                if item.spare_part.tracking_mode == 'serialized' and (
                    len(units) != item.quantity
                    or any(unit.status != source_unit_status or unit.warehouse_id != transfer.source_warehouse_id
                           for unit in units)
                ):
                    return Response({
                        'detail': f'الأرقام المسلسلة للصنف {item.spare_part.code} لم تعد متاحة في مخزن المصدر',
                    }, status=status.HTTP_400_BAD_REQUEST)
                source_stocks[item.pk] = stock
                transfer_units[item.pk] = units

            for item in items:
                stock = source_stocks[item.pk]
                stock.quantity -= item.quantity
                stock.save(update_fields=['quantity', 'last_updated'])
                StockMovement.objects.create(
                    warehouse=transfer.source_warehouse,
                    spare_part=item.spare_part,
                    quantity_delta=-item.quantity,
                    balance_after=stock.quantity,
                    source_type='transfer',
                    source_id=transfer.pk,
                    created_by=request.user.username,
                )
                for unit in transfer_units[item.pk]:
                    unit.status = 'in_transit'
                    unit.warehouse = None
                    unit.save(update_fields=['status', 'warehouse', 'updated_at'])

            transfer.status = 'dispatched'
            transfer.dispatched_by = request.user
            transfer.dispatched_at = timezone.now()
            transfer.save(update_fields=['status', 'dispatched_by', 'dispatched_at'])
        return Response(self.get_serializer(transfer).data)

    @action(detail=True, methods=['post'])
    def receive(self, request, pk=None):
        with transaction.atomic():
            transfer = StockTransfer.objects.select_for_update().select_related(
                'destination_warehouse',
            ).get(pk=pk)
            if transfer.status != 'dispatched':
                return Response({'detail': 'لا يمكن الاستلام قبل صرف التحويل من مخزن المصدر'}, status=status.HTTP_400_BAD_REQUEST)
            if not self._may_manage_warehouse(transfer.destination_warehouse, request.user):
                return Response({'detail': 'استلام التحويل متاح لأمين مخزن الوجهة أو مدير'}, status=status.HTTP_403_FORBIDDEN)

            items = list(StockTransferItem.objects.select_for_update().select_related(
                'spare_part',
            ).filter(transfer=transfer).order_by('spare_part_id'))
            transfer_units = {}
            destination_unit_status = unit_status_for_warehouse(
                transfer.destination_warehouse.warehouse_type,
            )
            for item in items:
                units = list(item.units.select_for_update().order_by('pk'))
                if item.spare_part.tracking_mode == 'serialized' and (
                    len(units) != item.quantity
                    or any(unit.status != 'in_transit' or unit.warehouse_id is not None for unit in units)
                ):
                    return Response({
                        'detail': f'تعذر مطابقة الأرقام المسلسلة للصنف {item.spare_part.code} أثناء الاستلام',
                    }, status=status.HTTP_400_BAD_REQUEST)
                transfer_units[item.pk] = units

            for item in items:
                stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
                    warehouse=transfer.destination_warehouse,
                    spare_part=item.spare_part,
                    defaults={'quantity': 0, 'min_stock_level': item.spare_part.min_stock_level},
                )
                stock.quantity += item.quantity
                stock.save(update_fields=['quantity', 'last_updated'])
                StockMovement.objects.create(
                    warehouse=transfer.destination_warehouse,
                    spare_part=item.spare_part,
                    quantity_delta=item.quantity,
                    balance_after=stock.quantity,
                    source_type='transfer',
                    source_id=transfer.pk,
                    created_by=request.user.username,
                )
                for unit in transfer_units[item.pk]:
                    unit.status = destination_unit_status
                    if transfer.destination_warehouse.warehouse_type == 'refurbished':
                        unit.condition = 'recycled'
                    unit.warehouse = transfer.destination_warehouse
                    update_fields = ['status', 'warehouse', 'updated_at']
                    if transfer.destination_warehouse.warehouse_type == 'refurbished':
                        update_fields.append('condition')
                    unit.save(update_fields=update_fields)

            transfer.status = 'received'
            transfer.received_by = request.user
            transfer.received_at = timezone.now()
            transfer.save(update_fields=['status', 'received_by', 'received_at'])
        return Response(self.get_serializer(transfer).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            transfer = StockTransfer.objects.select_for_update().get(pk=pk)
            if transfer.status not in {'submitted', 'approved'}:
                return Response({'detail': 'لا يمكن إلغاء التحويل بعد صرفه من مخزن المصدر'}, status=status.HTTP_400_BAD_REQUEST)
            if not (request.user.is_superuser or request.user.role == 'manager'
                    or transfer.requested_by_id == request.user.pk):
                return Response({'detail': 'إلغاء التحويل متاح لمقدمه أو لمدير'}, status=status.HTTP_403_FORBIDDEN)
            transfer.status = 'cancelled'
            transfer.save(update_fields=['status'])
        return Response(self.get_serializer(transfer).data)


class StocktakeViewSet(viewsets.ModelViewSet):
    queryset = Stocktake.objects.select_related(
        'warehouse__branch', 'counted_by', 'approved_by',
    ).prefetch_related('items__spare_part', 'items__counted_units')
    serializer_class = StocktakeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'post', 'head', 'options']
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['warehouse', 'status']
    search_fields = ['stocktake_number', 'warehouse__name', 'items__spare_part__code', 'items__spare_part__name']

    def _may_manage_warehouse(self, warehouse, user):
        return (
            user.is_superuser
            or user.role == 'manager'
            or warehouse.responsible_person_id is None
            or warehouse.responsible_person_id == user.pk
        )

    def get_queryset(self):
        return super().get_queryset().distinct()

    def perform_create(self, serializer):
        warehouse = serializer.validated_data['warehouse']
        if not self._may_manage_warehouse(warehouse, self.request.user):
            raise serializers.ValidationError({'warehouse': 'إنشاء الجرد متاح لأمين المخزن أو مدير'})
        serializer.save()

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        if not (request.user.is_superuser or request.user.role == 'manager'):
            return Response({'detail': 'اعتماد الجرد متاح لمدير النظام أو مدير الفرع فقط'}, status=status.HTTP_403_FORBIDDEN)

        with transaction.atomic():
            stocktake = Stocktake.objects.select_for_update().select_related('warehouse').get(pk=pk)
            if stocktake.status != 'submitted':
                return Response({'detail': 'لا يمكن اعتماد هذا الجرد في حالته الحالية'}, status=status.HTTP_400_BAD_REQUEST)
            if not self._may_manage_warehouse(stocktake.warehouse, request.user):
                return Response({'detail': 'لا تملك صلاحية اعتماد جرد هذا المخزن'}, status=status.HTTP_403_FORBIDDEN)

            items = list(StocktakeItem.objects.select_for_update().select_related(
                'spare_part',
            ).filter(stocktake=stocktake).order_by('spare_part_id'))
            locked_stocks = {}
            counted_units = {}
            for item in items:
                stock = WarehouseStock.objects.select_for_update().filter(
                    warehouse=stocktake.warehouse,
                    spare_part=item.spare_part,
                ).first()
                current_quantity = stock.quantity if stock else 0
                if current_quantity != item.expected_quantity:
                    return Response({
                        'detail': f'تغير رصيد الصنف {item.spare_part.code} بعد تسجيل الجرد؛ أعد الجرد قبل الاعتماد',
                        'expected_quantity': item.expected_quantity,
                        'current_quantity': current_quantity,
                    }, status=status.HTTP_409_CONFLICT)
                locked_stocks[item.pk] = stock
                if item.spare_part.tracking_mode == 'serialized':
                    units = list(SparePartUnit.objects.select_for_update().filter(
                        warehouse=stocktake.warehouse,
                        spare_part=item.spare_part,
                        status__in=['available', 'missing'],
                    ).order_by('pk'))
                    selected = list(item.counted_units.select_for_update().order_by('pk'))
                    if len(selected) != item.counted_quantity or any(
                        unit not in units for unit in selected
                    ):
                        return Response({
                            'detail': f'تغيرت حالة الأرقام المسلسلة للصنف {item.spare_part.code} بعد تسجيل الجرد؛ أعد الجرد',
                        }, status=status.HTTP_409_CONFLICT)
                    counted_units[item.pk] = (units, selected)

            for item in items:
                stock = locked_stocks[item.pk]
                if stock is None:
                    stock = WarehouseStock.objects.create(
                        warehouse=stocktake.warehouse,
                        spare_part=item.spare_part,
                        quantity=0,
                        min_stock_level=item.spare_part.min_stock_level,
                    )
                stock.quantity = item.counted_quantity
                stock.save(update_fields=['quantity', 'last_updated'])
                StockMovement.objects.create(
                    warehouse=stocktake.warehouse,
                    spare_part=item.spare_part,
                    quantity_delta=item.counted_quantity - item.expected_quantity,
                    balance_after=item.counted_quantity,
                    source_type='stocktake',
                    source_id=stocktake.pk,
                    created_by=request.user.username,
                )
                if item.spare_part.tracking_mode == 'serialized':
                    units, selected = counted_units[item.pk]
                    selected_ids = {unit.pk for unit in selected}
                    for unit in units:
                        unit.status = 'available' if unit.pk in selected_ids else 'missing'
                        unit.save(update_fields=['status', 'updated_at'])

            stocktake.status = 'approved'
            stocktake.approved_by = request.user
            stocktake.approved_at = timezone.now()
            stocktake.save(update_fields=['status', 'approved_by', 'approved_at'])
        return Response(self.get_serializer(stocktake).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            stocktake = Stocktake.objects.select_for_update().get(pk=pk)
            if stocktake.status != 'submitted':
                return Response({'detail': 'لا يمكن إلغاء جرد تم اعتماده أو إلغاؤه'}, status=status.HTTP_400_BAD_REQUEST)
            if not (
                request.user.is_superuser
                or request.user.role == 'manager'
                or stocktake.counted_by_id == request.user.pk
            ):
                return Response({'detail': 'إلغاء الجرد متاح لمن سجله أو لمدير'}, status=status.HTTP_403_FORBIDDEN)
            stocktake.status = 'cancelled'
            stocktake.save(update_fields=['status'])
        return Response(self.get_serializer(stocktake).data)


class SparePartCategoryViewSet(viewsets.ModelViewSet):
    """تصنيفات قطع الغيار"""
    queryset = SparePartCategory.objects.all()
    serializer_class = SparePartCategorySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['name']


class WarehouseViewSet(viewsets.ModelViewSet):
    """المخازن"""
    queryset = Warehouse.objects.all()
    serializer_class = WarehouseSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['branch', 'is_active', 'warehouse_type']
    search_fields = ['name', 'location']

    def destroy(self, request, *args, **kwargs):
        warehouse = self.get_object()
        has_history = (
            WarehouseStock.objects.filter(warehouse=warehouse).exists()
            or warehouse.part_units.exists()
            or StockMovement.objects.filter(warehouse=warehouse).exists()
            or PurchaseInvoiceItem.objects.filter(warehouse=warehouse).exists()
            or GoodsReceiptItem.objects.filter(warehouse=warehouse).exists()
            or MaterialRequest.objects.filter(warehouse=warehouse).exists()
        )
        if has_history:
            return Response(
                {'detail': 'لا يمكن حذف مخزن له أرصدة أو حركات أو مستندات؛ عطّله بدلاً من ذلك'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        warehouse = self.get_object()
        new_type = request.data.get('warehouse_type', warehouse.warehouse_type)
        if new_type != warehouse.warehouse_type and (
            warehouse.part_units.exists()
            or warehouse.stocks.filter(quantity__gt=0).exists()
        ):
            return Response(
                {'detail': 'لا يمكن تغيير نوع مخزن يحتوي على قطع؛ انقل القطع أولاً'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().update(request, *args, **kwargs)


class SupplierViewSet(viewsets.ModelViewSet):
    """الموردين المعتمدين"""
    queryset = Supplier.objects.prefetch_related('contacts', 'phones', 'bank_accounts').all()
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_approved']
    search_fields = ['name', 'contact_person', 'phone', 'contacts__name', 'contacts__job_title', 'phones__phone_number']


class SparePartViewSet(viewsets.ModelViewSet):
    """قطع الغيار"""
    queryset = SparePart.objects.all()
    serializer_class = SparePartSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['category', 'supplier', 'is_active']
    search_fields = ['code', 'name', 'description']

    def destroy(self, request, *args, **kwargs):
        spare_part = self.get_object()
        if (
            WarehouseStock.objects.filter(spare_part=spare_part).exists()
            or spare_part.units.exists()
            or StockMovement.objects.filter(spare_part=spare_part).exists()
            or MaintenanceSparePartUsage.objects.filter(spare_part=spare_part).exists()
            or RemovedPart.objects.filter(spare_part=spare_part).exists()
            or MaterialRequestItem.objects.filter(spare_part=spare_part).exists()
            or PurchaseInvoiceItem.objects.filter(spare_part=spare_part).exists()
            or spare_part.purchase_order_items.exists()
        ):
            return Response(
                {'detail': 'لا يمكن حذف قطعة مرتبطة بأرصدة أو حركات أو مستندات؛ عطّلها بدلاً من ذلك'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)


class WarehouseStockViewSet(viewsets.ReadOnlyModelViewSet):
    """جرد المخازن"""
    queryset = WarehouseStock.objects.select_related('warehouse__branch', 'spare_part').all()
    serializer_class = WarehouseStockSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['warehouse', 'spare_part', 'warehouse__branch', 'warehouse__warehouse_type']
    search_fields = ['spare_part__code', 'spare_part__name', 'warehouse__name', 'warehouse__code']

    @action(detail=False, methods=['post'])
    def set_opening_balance(self, request):
        warehouse = Warehouse.objects.filter(
            pk=request.data.get('warehouse'),
            is_active=True,
        ).first()
        spare_part = SparePart.objects.filter(
            pk=request.data.get('spare_part'),
            is_active=True,
        ).first()
        if not warehouse or not spare_part:
            return Response({'detail': 'اختر مخزناً وصنفاً نشطين'}, status=status.HTTP_400_BAD_REQUEST)
        quantity = _parse_non_negative_integer(request.data.get('quantity'))
        if quantity is None:
            return Response({'detail': 'الرصيد الافتتاحي يجب أن يكون عدداً صحيحاً غير سالب'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
                warehouse=warehouse,
                spare_part=spare_part,
                defaults={
                    'quantity': 0,
                    'min_stock_level': spare_part.min_stock_level,
                },
            )
            if stock.opening_balance is not None or stock.quantity != 0 or StockMovement.objects.filter(
                warehouse=warehouse,
                spare_part=spare_part,
            ).exists():
                return Response(
                    {'detail': 'تم بدء حركة هذا الصنف بالمخزن بالفعل؛ لا يمكن تغيير رصيده الافتتاحي'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            stock.quantity = quantity
            stock.opening_balance = quantity
            stock.save(update_fields=['quantity', 'opening_balance', 'last_updated'])
            StockMovement.objects.create(
                warehouse=warehouse,
                spare_part=spare_part,
                quantity_delta=quantity,
                balance_after=quantity,
                source_type='opening_balance',
                created_by=request.user.username,
            )
            create_part_units(warehouse, spare_part, quantity)
        return Response(self.get_serializer(stock).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch'])
    def set_min_stock_level(self, request, pk=None):
        stock = self.get_object()
        min_stock_level = _parse_non_negative_integer(request.data.get('min_stock_level'))
        if min_stock_level is None:
            return Response(
                {'detail': 'حد التنبيه يجب أن يكون عدداً صحيحاً غير سالب'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        stock.min_stock_level = min_stock_level
        stock.save(update_fields=['min_stock_level', 'last_updated'])
        return Response(self.get_serializer(stock).data)
    
    @action(detail=False, methods=['get'])
    def low_stock(self, request):
        """الحصول على قطع الغيار التي انخفض جردها"""
        low_stock_items = WarehouseStock.objects.filter(
            models.Q(min_stock_level__isnull=True, quantity__lte=models.F('spare_part__min_stock_level'))
            | models.Q(min_stock_level__isnull=False, quantity__lte=models.F('min_stock_level'))
        )
        serializer = self.get_serializer(low_stock_items, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_warehouse(self, request):
        """جرد مخزن محدد"""
        warehouse_id = request.query_params.get('warehouse_id')
        if not warehouse_id:
            return Response({'error': 'warehouse_id مطلوب'}, status=status.HTTP_400_BAD_REQUEST)
        
        stocks = WarehouseStock.objects.filter(warehouse_id=warehouse_id)
        serializer = self.get_serializer(stocks, many=True)
        return Response(serializer.data)


class SparePartUnitViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SparePartUnit.objects.select_related(
        'spare_part', 'category', 'warehouse', 'vehicle'
    ).all()
    serializer_class = SparePartUnitSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        'category', 'spare_part', 'procurement_source', 'status', 'condition',
        'warehouse', 'warehouse__warehouse_type', 'vehicle',
    ]
    search_fields = [
        'serial_number', 'barcode', 'spare_part__code', 'spare_part__name',
        'category__name', 'warehouse__name', 'vehicle__plate_number', 'trailer__plate_number',
    ]
    ordering_fields = ['created_at', 'serial_number']

    @action(detail=True, methods=['post'])
    def install(self, request, pk=None):
        from apps.maintenance.models import Maintenance
        from apps.vehicles.models import Trailer, Vehicle

        with transaction.atomic():
            unit = SparePartUnit.objects.select_for_update().select_related(
                'spare_part', 'warehouse__branch'
            ).get(pk=pk)
            if unit.status != 'available' or not unit.warehouse or unit.warehouse.warehouse_type not in {
                'new_parts', 'refurbished',
            }:
                return Response({'detail': 'القطعة ليست متاحة في مخزن قطع جديدة أو مجددة'}, status=status.HTTP_400_BAD_REQUEST)
            target_type = request.data.get('target_type')
            maintenance = None
            vehicle = None
            trailer = None
            if target_type == 'vehicle':
                maintenance = Maintenance.objects.select_for_update().select_related('vehicle').filter(
                    pk=request.data.get('maintenance')
                ).first()
                if not maintenance or maintenance.status in {'completed', 'cancelled'}:
                    return Response({'detail': 'اختر أمر صيانة سيارة مفتوحاً'}, status=status.HTTP_400_BAD_REQUEST)
                vehicle = maintenance.vehicle
                if vehicle.status != 'maintenance':
                    return Response({'detail': 'يجب أن تكون السيارة في حالة صيانة'}, status=status.HTTP_400_BAD_REQUEST)
                target_branch_id = vehicle.branch_id
            elif target_type == 'trailer':
                trailer = Trailer.objects.select_for_update().select_related('branch').filter(
                    pk=request.data.get('trailer')
                ).first()
                if not trailer:
                    return Response({'detail': 'اختر مقطورة صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
                if trailer.status == 'in_journey':
                    return Response({'detail': 'لا يمكن تركيب قطعة على مقطورة في رحلة'}, status=status.HTTP_400_BAD_REQUEST)
                target_branch_id = trailer.branch_id
            else:
                return Response({'detail': 'حدد ما إذا كان الاستخدام لسيارة أو مقطورة'}, status=status.HTTP_400_BAD_REQUEST)

            if unit.warehouse.branch_id != target_branch_id:
                return Response({'detail': 'يجب أن يكون مخزن القطعة في نفس فرع السيارة أو المقطورة'}, status=status.HTTP_400_BAD_REQUEST)

            outcome = request.data.get('replaced_outcome')
            replaced_unit = None
            replaced_unit_id = request.data.get('replaced_unit')
            if replaced_unit_id:
                target_filter = {'vehicle': vehicle} if vehicle else {'trailer': trailer}
                replaced_unit = SparePartUnit.objects.select_for_update().filter(
                    pk=replaced_unit_id,
                    status='installed',
                    **target_filter,
                ).select_related('spare_part', 'category').first()
                if not replaced_unit:
                    return Response({'detail': 'القطعة القديمة المحددة ليست مركبة على السيارة أو المقطورة'}, status=status.HTTP_400_BAD_REQUEST)
                if replaced_unit.spare_part_id != unit.spare_part_id:
                    return Response({'detail': 'القطعة البديلة يجب أن تطابق نوع القطعة القديمة المستبدلة'}, status=status.HTTP_400_BAD_REQUEST)
            replaced_spare_part_id = request.data.get('replaced_spare_part')
            if not replaced_unit and replaced_spare_part_id:
                old_spare_part = SparePart.objects.select_related('category').filter(
                    pk=replaced_spare_part_id,
                ).first()
                if not old_spare_part:
                    return Response({'detail': 'قطعة الغيار القديمة غير موجودة'}, status=status.HTTP_400_BAD_REQUEST)
                category = old_spare_part.category
                if not category:
                    category, _ = SparePartCategory.objects.get_or_create(
                        name='غير مصنف',
                        defaults={'code': 'UNCAT', 'is_active': True},
                    )
                replaced_unit = SparePartUnit.objects.create(
                    spare_part=old_spare_part,
                    category=category,
                    status='installed',
                    vehicle=vehicle,
                    trailer=trailer,
                )
            is_replacement = replaced_unit is not None
            destination_warehouse = None
            if is_replacement:
                if outcome not in {'reconditioning', 'scrapped'}:
                    return Response({'detail': 'حدد مصير القطعة المستبدلة: مخزن الصيانة أو الهالك'}, status=status.HTTP_400_BAD_REQUEST)
                destination_type = 'maintenance' if outcome == 'reconditioning' else 'scrap'
                destination_warehouse = Warehouse.objects.filter(
                    branch_id=target_branch_id,
                    warehouse_type=destination_type,
                    is_active=True,
                ).first()
                if not destination_warehouse:
                    return Response({'detail': 'لا يوجد مخزن نشط لمصير القطعة المستبدلة في هذا الفرع'}, status=status.HTTP_400_BAD_REQUEST)

                if replaced_unit.warehouse_id:
                    _move_part_unit(
                        replaced_unit,
                        destination_warehouse,
                        request.user,
                        'removed_return',
                        replaced_unit.pk,
                    )
                else:
                    _record_stock_increase(
                        destination_warehouse,
                        replaced_unit.spare_part,
                        1,
                        request.user,
                        'removed_return',
                        replaced_unit.pk,
                    )
                replaced_unit.status = 'maintenance' if outcome == 'reconditioning' else 'scrap'
                replaced_unit.vehicle = None
                replaced_unit.trailer = None
                replaced_unit.warehouse = destination_warehouse
                replaced_unit.save(update_fields=['status', 'vehicle', 'trailer', 'warehouse', 'updated_at'])

            usage = create_maintenance_usage({
                'maintenance': maintenance,
                'trailer': trailer,
                'spare_part': unit.spare_part,
                'quantity_used': 1,
                'warehouse': unit.warehouse,
                'unit_cost': unit.spare_part.unit_price,
                'total_cost': unit.spare_part.unit_price,
                'source_type': 'refurbished' if unit.condition == 'recycled' else 'new',
                'movement_type': 'installed',
                'destination_location': 'vehicle',
                'is_replacement': is_replacement,
                'replaced_unit': replaced_unit,
                'selected_units': [unit],
            }, request.user)
            if is_replacement:
                removed_part = RemovedPart.objects.create(
                    vehicle=vehicle,
                    trailer=trailer,
                    maintenance=maintenance,
                    source_usage=usage,
                    spare_part=replaced_unit.spare_part,
                    quantity=1,
                    original_unit_cost=replaced_unit.spare_part.unit_price,
                    status=outcome,
                    removal_reason=request.data.get('removal_reason', 'قطعة مستبدلة عند تركيب قطعة جديدة'),
                    inspection_notes=request.data.get('notes', ''),
                    return_warehouse=destination_warehouse,
                    inspected_at=timezone.now(),
                    processed_at=timezone.now() if outcome == 'scrapped' else None,
                    created_by=request.user,
                )
                removed_part.part_units.add(replaced_unit)
        return Response(MaintenanceSparePartUsageSerializer(usage).data, status=status.HTTP_201_CREATED)


class SparePartRepairOrderViewSet(viewsets.ModelViewSet):
    queryset = SparePartRepairOrder.objects.select_related(
        'parent_maintenance_order', 'maintenance', 'service_center', 'created_by',
        'install_vehicle',
    ).prefetch_related('units__spare_part', 'units__warehouse').all()
    serializer_class = SparePartRepairOrderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'location', 'maintenance', 'parent_maintenance_order']
    search_fields = [
        'external_workshop', 'units__serial_number', 'units__spare_part__name',
        'units__spare_part__code',
    ]

    def perform_create(self, serializer):
        order = serializer.save(created_by=self.request.user)
        if not order.parent_maintenance_order_id and order.maintenance_id:
            order.parent_maintenance_order = getattr(order.maintenance, 'order', None)
            if order.parent_maintenance_order_id:
                order.save(update_fields=['parent_maintenance_order'])

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        from apps.maintenance.models import Maintenance

        with transaction.atomic():
            repair_order = SparePartRepairOrder.objects.select_for_update().get(pk=pk)
            if repair_order.status != 'in_progress':
                return Response({'detail': 'أمر القطعة ليس قيد الصيانة'}, status=status.HTTP_400_BAD_REQUEST)
            destination = request.data.get('destination')
            if destination not in {'recycled_stock', 'install', 'scrap'}:
                return Response({'detail': 'حدد مصير القطعة بعد الإصلاح'}, status=status.HTTP_400_BAD_REQUEST)
            if destination == 'install':
                maintenance = Maintenance.objects.select_for_update().filter(
                    pk=request.data.get('maintenance') or repair_order.maintenance_id
                ).first()
                if not maintenance or maintenance.status in {'completed', 'cancelled'}:
                    return Response({'detail': 'اختر صيانة سيارة مفتوحة للتركيب المباشر'}, status=status.HTTP_400_BAD_REQUEST)
                if maintenance.vehicle.status != 'maintenance':
                    return Response({'detail': 'يجب أن تكون السيارة في حالة صيانة'}, status=status.HTTP_400_BAD_REQUEST)
                repair_order.maintenance = maintenance
                repair_order.install_vehicle = maintenance.vehicle
                for unit in repair_order.units.select_for_update().select_related('spare_part', 'warehouse'):
                    if unit.status != 'maintenance':
                        return Response({'detail': 'كل وحدات الأمر يجب أن تكون في مخزن الصيانة'}, status=status.HTTP_400_BAD_REQUEST)
                    create_maintenance_usage({
                        'maintenance': maintenance,
                        'spare_part': unit.spare_part,
                        'quantity_used': 1,
                        'warehouse': unit.warehouse,
                        'unit_cost': unit.spare_part.unit_price,
                        'total_cost': unit.spare_part.unit_price,
                        'source_type': 'refurbished',
                        'movement_type': 'installed',
                        'destination_location': 'vehicle',
                        'selected_units': [unit],
                    }, request.user)
                    for removed_part in unit.removal_records.all():
                        removed_part.status = 'installed_after_repair'
                        removed_part.return_warehouse = None
                        removed_part.processed_at = timezone.now()
                        removed_part.save(update_fields=[
                            'status', 'return_warehouse', 'processed_at', 'updated_at',
                        ])
                repair_order.status = 'repaired'
            else:
                for unit in repair_order.units.select_for_update().select_related(
                    'spare_part', 'warehouse', 'category'
                ):
                    destination_type = 'scrap' if destination == 'scrap' else 'refurbished'
                    unit_branch = unit.warehouse.branch if unit.warehouse_id else (
                        unit.category.branch or (
                            repair_order.maintenance.vehicle.branch if repair_order.maintenance_id else None
                        )
                    )
                    warehouse_query = Warehouse.objects.filter(
                        branch=unit_branch,
                        warehouse_type=destination_type,
                        is_active=True,
                    )
                    destination_warehouse_id = (
                        request.data.get('destination_warehouse')
                        if destination == 'recycled_stock' else None
                    )
                    warehouse = (
                        warehouse_query.filter(pk=destination_warehouse_id).first()
                        if destination_warehouse_id else warehouse_query.first()
                    )
                    if not warehouse:
                        detail = (
                            'لا يوجد مخزن قطع مجددة نشط لهذا الفرع؛ أضف مخزناً من النوع «قطع مجددة صالحة للصرف»'
                            if destination == 'recycled_stock'
                            else 'لا يوجد مخزن هالك نشط لهذا الفرع'
                        )
                        return Response({'detail': detail}, status=status.HTTP_400_BAD_REQUEST)
                    _move_part_unit(unit, warehouse, request.user, 'manual', repair_order.pk)
                    unit.condition = 'recycled'
                    unit.status = 'scrap' if destination == 'scrap' else 'available'
                    unit.save(update_fields=['warehouse', 'condition', 'status', 'updated_at'])
                    for removed_part in unit.removal_records.all():
                        removed_part.status = 'scrapped' if destination == 'scrap' else 'reconditioned'
                        removed_part.return_warehouse = warehouse
                        removed_part.processed_at = timezone.now()
                        removed_part.save(update_fields=['status', 'return_warehouse', 'processed_at', 'updated_at'])
                repair_order.status = 'not_repairable' if destination == 'scrap' else 'repaired'

            repair_order.repair_cost = request.data.get('repair_cost', repair_order.repair_cost)
            repair_order.destination = destination
            repair_order.notes = request.data.get('notes', repair_order.notes)
            repair_order.completed_at = timezone.now()
            repair_order.save(update_fields=[
                'maintenance', 'install_vehicle', 'status', 'repair_cost',
                'destination', 'notes', 'completed_at',
            ])
        return Response(self.get_serializer(repair_order).data)


class PurchaseInvoiceViewSet(viewsets.ModelViewSet):
    """فواتير الشراء"""
    queryset = PurchaseInvoice.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['supplier', 'status', 'payment_type']
    search_fields = ['invoice_number', 'supplier__name']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return CreatePurchaseInvoiceSerializer
        return PurchaseInvoiceSerializer
    
    @action(detail=True, methods=['post'])
    def mark_received(self, request, pk=None):
        """تحديد الفاتورة كمستلمة وتحديث الجرد"""
        with transaction.atomic():
            invoice = PurchaseInvoice.objects.select_for_update().get(pk=pk)
            if invoice.status == 'received':
                return Response({'detail': 'الفاتورة مستلمة بالفعل'}, status=status.HTTP_400_BAD_REQUEST)

            items = list(PurchaseInvoiceItem.objects.select_for_update().select_related(
                'warehouse', 'spare_part'
            ).filter(invoice=invoice).order_by('id'))
            if not items or any(item.warehouse_id is None for item in items):
                return Response({'detail': 'كل أصناف الفاتورة يجب أن ترتبط بمخزن'}, status=status.HTTP_400_BAD_REQUEST)

            for item in items:
                received_from_receipts = item.goods_receipt_items.aggregate(
                    total=Sum('quantity_received')
                )['total'] or 0
                already_received = max(item.quantity_received, received_from_receipts)
                quantity_to_add = item.quantity - already_received
                if quantity_to_add <= 0:
                    if item.quantity_received != already_received:
                        item.quantity_received = already_received
                        item.save(update_fields=['quantity_received'])
                    sync_purchase_backorder(item)
                    continue
                warehouse_stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
                    warehouse=item.warehouse,
                    spare_part=item.spare_part,
                )

                warehouse_stock.quantity = F('quantity') + quantity_to_add
                warehouse_stock.save()
                warehouse_stock.refresh_from_db()
                item.quantity_received = already_received + quantity_to_add
                item.save(update_fields=['quantity_received'])

                StockMovement.objects.create(
                    warehouse=item.warehouse,
                    spare_part=item.spare_part,
                    quantity_delta=quantity_to_add,
                    balance_after=warehouse_stock.quantity,
                    source_type='purchase',
                    source_id=item.id,
                    created_by=(request.user.username if request and getattr(request, 'user', None) else '')
                )
                create_part_units(
                    item.warehouse,
                    item.spare_part,
                    quantity_to_add,
                    procurement_source=item.procurement_source,
                )
                sync_purchase_backorder(item)

            invoice.status = 'received'
            invoice.save(update_fields=['status', 'updated_at'])

        serializer = PurchaseInvoiceSerializer(invoice)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def pending(self, request):
        """الحصول على الفواتير المعلقة"""
        pending_invoices = PurchaseInvoice.objects.filter(status='pending')
        serializer = self.get_serializer(pending_invoices, many=True)
        return Response(serializer.data)


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.select_related('supplier', 'created_by', 'approved_by').prefetch_related('items__spare_part').all()
    serializer_class = PurchaseOrderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['supplier', 'status']
    search_fields = ['order_number', 'supplier__name']

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        order = self.get_object()
        if order.status != 'draft' and order.status != 'submitted':
            return Response({'detail': 'لا يمكن اعتماد أمر الشراء في حالته الحالية'}, status=status.HTTP_400_BAD_REQUEST)
        order.status = 'approved'
        order.approved_by = request.user
        order.save(update_fields=['status', 'approved_by', 'updated_at'])
        return Response(self.get_serializer(order).data)


class GoodsReceiptViewSet(viewsets.ModelViewSet):
    queryset = GoodsReceipt.objects.select_related('invoice', 'received_by').prefetch_related('items__invoice_item__spare_part').all()
    serializer_class = GoodsReceiptSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['invoice', 'status']
    search_fields = ['receipt_number', 'invoice__invoice_number']

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            invoice_id = serializer.validated_data['invoice'].pk
            invoice = PurchaseInvoice.objects.select_for_update().get(pk=invoice_id)
            invoice_items = {
                item.pk: item
                for item in PurchaseInvoiceItem.objects.select_for_update().filter(
                    invoice=invoice
                ).order_by('id')
            }
            for item_data in serializer.validated_data['items']:
                invoice_item_id = item_data['invoice_item'].pk
                invoice_item = invoice_items.get(invoice_item_id)
                if invoice_item is None:
                    return Response({'detail': 'صنف الفاتورة غير موجود'}, status=status.HTTP_400_BAD_REQUEST)
                if item_data['warehouse'].warehouse_type != 'new_parts':
                    return Response(
                        {'detail': 'استلام المشتريات يكون في مخزن القطع الجديدة'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                received_from_receipts = invoice_item.goods_receipt_items.aggregate(
                    total=Sum('quantity_received')
                )['total'] or 0
                already_received = max(invoice_item.quantity_received, received_from_receipts)
                if already_received + item_data['quantity_received'] > invoice_item.quantity:
                    return Response(
                        {'detail': f'الكمية المستلمة تتجاوز كمية الصنف {invoice_item.id}'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                item_data['invoice_item'] = invoice_item

            receipt = serializer.save(invoice=invoice)
            for item in receipt.items.select_related('invoice_item__spare_part').all():
                stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
                    warehouse=item.warehouse,
                    spare_part=item.invoice_item.spare_part,
                )
                stock.quantity += item.quantity_received
                stock.save(update_fields=['quantity', 'last_updated'])
                invoice_item = item.invoice_item
                invoice_item.quantity_received += item.quantity_received
                invoice_item.save(update_fields=['quantity_received'])
                sync_purchase_backorder(invoice_item)
                StockMovement.objects.create(
                    warehouse=item.warehouse,
                    spare_part=item.invoice_item.spare_part,
                    quantity_delta=item.quantity_received,
                    balance_after=stock.quantity,
                    source_type='goods_receipt',
                    source_id=receipt.id,
                    created_by=request.user.username,
                )
                create_part_units(
                    item.warehouse,
                    invoice_item.spare_part,
                    item.quantity_received,
                    procurement_source=invoice_item.procurement_source,
                )
            invoice = receipt.invoice
            all_received = all(
                item.quantity_received >= item.quantity
                for item in invoice.items.all()
            )
            invoice.status = 'received' if all_received else 'partial'
            invoice.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(receipt).data, status=status.HTTP_201_CREATED)


class SupplierInstallmentViewSet(viewsets.ModelViewSet):
    queryset = SupplierInstallment.objects.select_related('invoice__supplier').all()
    serializer_class = SupplierInstallmentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['invoice', 'status']


class SupplierPaymentViewSet(viewsets.ModelViewSet):
    queryset = SupplierPayment.objects.select_related('supplier', 'invoice', 'installment', 'created_by').all()
    serializer_class = SupplierPaymentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['supplier', 'invoice', 'installment', 'payment_method']

    def perform_create(self, serializer):
        with transaction.atomic():
            payment = serializer.save(created_by=self.request.user)
            if payment.installment:
                installment = SupplierInstallment.objects.select_for_update().get(pk=payment.installment_id)
                paid = installment.payments.exclude(pk=payment.id).aggregate(total=Sum('amount'))['total'] or 0
                if paid + payment.amount > installment.amount:
                    raise serializers.ValidationError({'amount': 'قيمة السداد تتجاوز قيمة القسط'})
                if paid + payment.amount == installment.amount:
                    installment.status = 'paid'
                    installment.paid_at = timezone.now()
                    installment.save(update_fields=['status', 'paid_at'])
    
class PurchaseInvoiceItemViewSet(viewsets.ModelViewSet):
    """أصناف فواتير الشراء"""
    queryset = PurchaseInvoiceItem.objects.all()
    serializer_class = PurchaseInvoiceItemSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['invoice', 'spare_part']


class PurchaseBackorderViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PurchaseBackorder.objects.select_related(
        'invoice_item__invoice__supplier',
        'invoice_item__spare_part__category',
        'invoice_item__warehouse',
    ).all()
    serializer_class = PurchaseBackorderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'invoice_item__invoice', 'invoice_item__warehouse']
    search_fields = [
        'invoice_item__invoice__invoice_number',
        'invoice_item__invoice__supplier__name',
        'invoice_item__spare_part__name',
        'invoice_item__spare_part__code',
    ]


class MaintenanceSparePartUsageViewSet(viewsets.ModelViewSet):
    """استخدام قطع الغيار في الصيانة"""
    queryset = MaintenanceSparePartUsage.objects.all()
    serializer_class = MaintenanceSparePartUsageSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['maintenance', 'spare_part', 'warehouse']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        maintenance_id = request.query_params.get('maintenance_id')
        if maintenance_id:
            queryset = queryset.filter(maintenance_id=maintenance_id)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def transfer_to_removed(self, request, pk=None):
        """ترحيل قطعة مستخدمة إلى سجل القطع المستخدمة/المستبدلة."""
        with transaction.atomic():
            usage = MaintenanceSparePartUsage.objects.select_for_update().select_related(
                'maintenance__vehicle', 'spare_part'
            ).get(pk=pk)
            removed_part = RemovedPart.objects.filter(source_usage=usage).first()
            if removed_part:
                return Response({'detail': 'تم ترحيل هذه القطعة من قبل', 'removed_part': RemovedPartSerializer(removed_part).data}, status=status.HTTP_400_BAD_REQUEST)
            if usage.movement_type == 'returned_to_stock':
                return Response({'detail': 'لا يمكن ترحيل حركة إرجاع للمخزن كقطعة مستبدلة'}, status=status.HTTP_400_BAD_REQUEST)

            outcome = request.data.get('outcome')
            if outcome not in {None, 'scrapped', 'reconditioning'}:
                return Response({'detail': 'حالة القطعة غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)

            replaced_unit = usage.replaced_unit
            if usage.is_replacement and not replaced_unit:
                replaced_unit_id = request.data.get('replaced_unit')
                replaced_unit = SparePartUnit.objects.select_for_update().filter(
                    pk=replaced_unit_id,
                    status='installed',
                    vehicle=usage.maintenance.vehicle,
                ).first()
                if not replaced_unit:
                    return Response({'detail': 'حدد القطعة القديمة المركبة على السيارة'}, status=status.HTTP_400_BAD_REQUEST)
            if replaced_unit:
                removed_units = [replaced_unit]
            elif usage.is_replacement:
                removed_units = []
            else:
                removed_units = list(SparePartUnit.objects.select_for_update().filter(
                    pk__in=usage.part_units.values_list('pk', flat=True),
                ).select_related('spare_part'))

            removed_part = RemovedPart.objects.create(
                vehicle=usage.maintenance.vehicle,
                maintenance=usage.maintenance,
                source_usage=usage,
                spare_part=removed_units[0].spare_part if removed_units else usage.spare_part,
                quantity=len(removed_units) if removed_units else usage.quantity_used,
                original_unit_cost=removed_units[0].spare_part.unit_price if removed_units else usage.unit_cost,
                removal_reason=request.data.get('removal_reason', 'قطعة مستبدلة أثناء الصيانة'),
                status='awaiting_inspection',
                inspection_notes=request.data.get('inspection_notes', ''),
                created_by=request.user,
            )
            if removed_units:
                removed_part.part_units.set(removed_units)
        if outcome:
            removed_part = _inspect_removed_part(removed_part.pk, request)
            return Response(RemovedPartSerializer(removed_part).data, status=status.HTTP_201_CREATED)
        return Response(RemovedPartSerializer(removed_part).data, status=status.HTTP_201_CREATED)
    
    def create(self, request, *args, **kwargs):
        """إنشاء سجل استخدام قطعة غيار - تقليل الجرد وتسجيل الحركة"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usage = create_maintenance_usage(serializer.validated_data, request.user)
        output_serializer = self.get_serializer(usage)
        headers = self.get_success_headers(output_serializer.data)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        usage = self.get_object()
        serializer = self.get_serializer(usage, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        usage = update_maintenance_usage(usage, serializer.validated_data, request.user)
        return Response(self.get_serializer(usage).data)

    def destroy(self, request, *args, **kwargs):
        usage = self.get_object()
        delete_maintenance_usage(usage, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MaterialRequestViewSet(viewsets.ModelViewSet):
    """طلبات صرف المواد قبل تسجيل استهلاكها على الصيانة."""
    queryset = MaterialRequest.objects.select_related(
        'maintenance_order', 'warehouse', 'requested_by', 'approved_by', 'issued_by'
    ).prefetch_related('items__spare_part', 'items__part_units').all()
    serializer_class = MaterialRequestSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['maintenance_order', 'warehouse', 'status']
    search_fields = ['request_number', 'maintenance_order__order_number']

    def get_queryset(self):
        queryset = super().get_queryset()
        maintenance_id = self.request.query_params.get('maintenance_id')
        if maintenance_id:
            queryset = queryset.filter(maintenance_order__maintenance_id=maintenance_id)
        return queryset

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        material_request = self.get_object()
        if material_request.status != 'draft':
            return Response({'detail': 'لا يمكن تقديم طلب غير موجود في حالة مسودة'}, status=status.HTTP_400_BAD_REQUEST)
        material_request.status = 'submitted'
        material_request.submitted_at = timezone.now()
        material_request.save(update_fields=['status', 'submitted_at', 'updated_at'])
        return Response(self.get_serializer(material_request).data)

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        if not (request.user.is_superuser or request.user.role == 'manager'):
            return Response({'detail': 'اعتماد طلب الصرف متاح لمدير النظام أو مدير الفرع فقط'}, status=status.HTTP_403_FORBIDDEN)
        with transaction.atomic():
            material_request = MaterialRequest.objects.select_for_update().get(pk=pk)
            if material_request.status != 'submitted':
                return Response({'detail': 'يجب تقديم الطلب قبل اعتماده'}, status=status.HTTP_400_BAD_REQUEST)
            material_request.status = 'approved'
            material_request.approved_by = request.user
            material_request.approved_at = timezone.now()
            material_request.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
        return Response(self.get_serializer(material_request).data)

    def update(self, request, *args, **kwargs):
        material_request = self.get_object()
        if material_request.status != 'draft':
            return Response({'detail': 'لا يمكن تعديل الطلب بعد تقديمه؛ أنشئ طلباً جديداً للتغييرات'}, status=status.HTTP_400_BAD_REQUEST)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        material_request = self.get_object()
        if material_request.status != 'draft':
            return Response({'detail': 'لا يمكن حذف طلب تم تقديمه؛ استخدم الإلغاء للاحتفاظ بأثر التدقيق'}, status=status.HTTP_400_BAD_REQUEST)
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            material_request = MaterialRequest.objects.select_for_update().get(pk=pk)
            if material_request.status not in {'draft', 'submitted', 'approved'}:
                return Response({'detail': 'لا يمكن إلغاء طلب تم صرفه أو ملغى'}, status=status.HTTP_400_BAD_REQUEST)
            if not (
                request.user.is_superuser
                or request.user.role == 'manager'
                or material_request.requested_by_id == request.user.pk
            ):
                return Response({'detail': 'إلغاء الطلب متاح لمقدمه أو لمدير'}, status=status.HTTP_403_FORBIDDEN)
            material_request.status = 'cancelled'
            material_request.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(material_request).data)

    @action(detail=True, methods=['post'])
    def issue(self, request, pk=None):
        with transaction.atomic():
            initial_request = MaterialRequest.objects.select_related('maintenance_order').get(pk=pk)
            order_id = initial_request.maintenance_order_id
            initial_order = initial_request.maintenance_order
            if not initial_order.maintenance_id:
                return Response({'detail': 'أمر الصيانة غير مرتبط بسجل صيانة فعلي'}, status=status.HTTP_400_BAD_REQUEST)

            from apps.maintenance.models import Maintenance, MaintenanceOrder

            maintenance = Maintenance.objects.select_for_update().get(pk=initial_order.maintenance_id)
            maintenance_order = MaintenanceOrder.objects.select_for_update().get(pk=order_id)
            material_request = MaterialRequest.objects.select_for_update().select_related(
                'warehouse'
            ).prefetch_related('items__spare_part').get(pk=pk)
            if material_request.maintenance_order_id != maintenance_order.id:
                return Response({'detail': 'تغير أمر الصيانة المرتبط بالطلب، أعد المحاولة'}, status=status.HTTP_400_BAD_REQUEST)
            if material_request.status != 'approved':
                return Response({'detail': 'يجب اعتماد الطلب قبل الصرف'}, status=status.HTTP_400_BAD_REQUEST)

            if maintenance.status in {'completed', 'cancelled'} or maintenance_order.status in {
                'completed', 'closed', 'cancelled',
            }:
                return Response({'detail': 'لا يمكن صرف مواد لأمر صيانة مكتمل أو مغلق أو ملغى'}, status=status.HTTP_400_BAD_REQUEST)
            if not (
                request.user.is_superuser
                or request.user.role == 'manager'
                or material_request.warehouse.responsible_person_id == request.user.pk
            ):
                return Response({'detail': 'صرف المواد متاح لأمين المخزن أو مدير'}, status=status.HTTP_403_FORBIDDEN)

            items = list(material_request.items.all())
            requested_units_by_item = {}
            for item_data in request.data.get('items', []):
                try:
                    item_id = int(item_data['id'])
                except (KeyError, TypeError, ValueError):
                    return Response({'detail': 'كل بند صرف يجب أن يحتوي على رقم صحيح'}, status=status.HTTP_400_BAD_REQUEST)
                if item_id in requested_units_by_item:
                    return Response({'detail': 'لا تكرر بند الصرف في بيانات الأرقام المسلسلة'}, status=status.HTTP_400_BAD_REQUEST)
                requested_units_by_item[item_id] = item_data.get('part_units', [])
            if set(requested_units_by_item) - {item.id for item in items}:
                return Response({'detail': 'توجد أرقام مسلسلّة مرتبطة ببند غير موجود في الطلب'}, status=status.HTTP_400_BAD_REQUEST)

            stocks = {}
            selected_units = {}
            for item in items:
                stock = WarehouseStock.objects.select_for_update().filter(
                    warehouse=material_request.warehouse,
                    spare_part=item.spare_part,
                ).first()
                available = stock.quantity if stock else 0
                if available < item.quantity_requested:
                    return Response({
                        'detail': 'الكمية المتاحة غير كافية للصرف',
                        'spare_part': item.spare_part.code,
                        'available_quantity': available,
                        'requested_quantity': item.quantity_requested,
                    }, status=status.HTTP_400_BAD_REQUEST)
                stocks[item.id] = stock
                if item.id in requested_units_by_item:
                    unit_ids = requested_units_by_item[item.id]
                    if not isinstance(unit_ids, list) or any(
                        not isinstance(unit_id, int) or isinstance(unit_id, bool)
                        for unit_id in unit_ids
                    ):
                        return Response({'detail': 'قائمة الأرقام المسلسلة غير صحيحة'}, status=status.HTTP_400_BAD_REQUEST)
                    units = list(SparePartUnit.objects.select_for_update().filter(
                        pk__in=unit_ids,
                    ).order_by('pk'))
                    if len(units) != len(unit_ids):
                        return Response({'detail': 'أحد الأرقام المسلسلة المحددة غير موجود'}, status=status.HTTP_400_BAD_REQUEST)
                else:
                    units = list(item.part_units.select_for_update().order_by('pk'))
                if item.spare_part.tracking_mode == 'serialized':
                    if len(units) != item.quantity_requested or any(
                        unit.spare_part_id != item.spare_part_id
                        or unit.warehouse_id != material_request.warehouse_id
                        or unit.status != 'available'
                        for unit in units
                    ):
                        return Response({
                            'detail': f'تحقق من الأرقام المسلسلة للصنف {item.spare_part.code} قبل الصرف',
                        }, status=status.HTTP_400_BAD_REQUEST)
                elif units:
                    return Response({
                        'detail': f'الصنف {item.spare_part.code} لا يتطلب أرقاماً مسلسلّة',
                    }, status=status.HTTP_400_BAD_REQUEST)
                selected_units[item.id] = units

            for item in items:
                stock = stocks[item.id]
                stock.quantity -= item.quantity_requested
                stock.save(update_fields=['quantity', 'last_updated'])
                usage = MaintenanceSparePartUsage.objects.create(
                    maintenance=maintenance,
                    spare_part=item.spare_part,
                    quantity_used=item.quantity_requested,
                    warehouse=material_request.warehouse,
                    unit_cost=item.unit_cost,
                    total_cost=item.total_cost,
                    source_type=(
                        'refurbished'
                        if material_request.warehouse.warehouse_type == 'refurbished'
                        else 'new'
                    ),
                    movement_type='used',
                    destination_location='vehicle',
                    notes=f'صرف طلب مواد {material_request.request_number}',
                )
                units = selected_units[item.id]
                if units:
                    item.part_units.set(units)
                    usage.part_units.set(units)
                    for unit in units:
                        unit.status = 'installed'
                        unit.warehouse = None
                        unit.vehicle = maintenance.vehicle
                        unit.trailer = None
                        unit.installed_at = timezone.now()
                        unit.save(update_fields=[
                            'status', 'warehouse', 'vehicle', 'trailer', 'installed_at', 'updated_at',
                        ])
                item.issued_quantity = item.quantity_requested
                item.save(update_fields=['issued_quantity'])
                StockMovement.objects.create(
                    warehouse=material_request.warehouse,
                    spare_part=item.spare_part,
                    quantity_delta=-item.quantity_requested,
                    balance_after=stock.quantity,
                    source_type='material_issue',
                    source_id=material_request.id,
                    created_by=request.user.username,
                )

            material_request.status = 'issued'
            material_request.issued_by = request.user
            material_request.issued_at = timezone.now()
            material_request.save(update_fields=['status', 'issued_by', 'issued_at', 'updated_at'])
            if maintenance_order.status in {'approved', 'waiting_parts'}:
                maintenance_order.status = 'in_progress'
                maintenance_order.save(update_fields=['status', 'updated_at'])

        return Response(self.get_serializer(material_request).data)


class RemovedPartViewSet(viewsets.ModelViewSet):
    """دورة حياة القطع التي أزيلت من المركبات بعد الاستبدال."""
    queryset = RemovedPart.objects.select_related(
        'vehicle', 'trailer', 'maintenance', 'source_usage', 'spare_part', 'return_warehouse', 'created_by'
    ).all()
    serializer_class = RemovedPartSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['vehicle', 'trailer', 'maintenance', 'spare_part', 'status', 'return_warehouse']
    search_fields = ['spare_part__code', 'spare_part__name', 'vehicle__plate_number', 'trailer__plate_number']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def inspect(self, request, pk=None):
        removed_part = _inspect_removed_part(pk, request)
        return Response(self.get_serializer(removed_part).data)

    @action(detail=True, methods=['post'])
    def recondition(self, request, pk=None):
        removed_part = self.get_object()
        if removed_part.status != 'reconditioning':
            return Response({'detail': 'يجب أن تكون القطعة قيد الإصلاح أولاً'}, status=status.HTTP_400_BAD_REQUEST)
        removed_part.repair_cost = request.data.get('repair_cost', removed_part.repair_cost)
        removed_part.inspection_notes = request.data.get('inspection_notes', removed_part.inspection_notes)
        removed_part.status = 'reconditioned'
        removed_part.save(update_fields=['status', 'repair_cost', 'inspection_notes', 'updated_at'])
        return Response(self.get_serializer(removed_part).data)

    @action(detail=True, methods=['post'])
    def return_to_stock(self, request, pk=None):
        with transaction.atomic():
            removed_part = RemovedPart.objects.select_for_update().select_related(
                'spare_part', 'vehicle__branch', 'trailer__branch'
            ).get(pk=pk)
            if removed_part.status != 'reconditioned':
                return Response({'detail': 'لا يمكن إعادة القطعة إلا بعد تجديدها'}, status=status.HTTP_400_BAD_REQUEST)
            warehouse_id = request.data.get('warehouse')
            return_branch = removed_part.vehicle.branch if removed_part.vehicle_id else removed_part.trailer.branch
            warehouse = Warehouse.objects.filter(
                pk=warehouse_id,
                branch=return_branch,
                warehouse_type__in=['refurbished', 'new_parts'],
                is_active=True,
            ).first() if warehouse_id else Warehouse.objects.filter(
                branch=return_branch,
                warehouse_type='refurbished',
                is_active=True,
            ).first()
            if not warehouse:
                return Response({
                    'detail': 'لا يوجد مخزن قطع مجددة نشط لهذا الفرع؛ أضف مخزناً من هذا النوع أولاً',
                }, status=status.HTTP_400_BAD_REQUEST)

            units = list(removed_part.part_units.select_for_update().select_related(
                'spare_part', 'warehouse'
            ).all())
            if not units:
                _record_stock_increase(
                    warehouse,
                    removed_part.spare_part,
                    removed_part.quantity,
                    request.user,
                    'removed_return',
                    removed_part.pk,
                )
                units = create_part_units(
                    warehouse,
                    removed_part.spare_part,
                    removed_part.quantity,
                    condition='recycled',
                )
                removed_part.part_units.set(units)
            else:
                for unit in units:
                    if unit.warehouse_id != warehouse.id or unit.status != 'available':
                        _move_part_unit(unit, warehouse, request.user, 'removed_return', removed_part.pk)
                    unit.status = 'available'
                    unit.condition = 'recycled'
                    unit.save(update_fields=['warehouse', 'status', 'condition', 'updated_at'])
            removed_part.return_warehouse = warehouse
            removed_part.status = 'returned_to_stock'
            removed_part.processed_at = timezone.now()
            removed_part.save(update_fields=['return_warehouse', 'status', 'processed_at', 'updated_at'])

        return Response(self.get_serializer(removed_part).data)

class StockAlertViewSet(viewsets.ReadOnlyModelViewSet):
    """تنبيهات الجرد المنخفض"""
    queryset = StockAlert.objects.all()
    serializer_class = StockAlertSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['warehouse', 'alert_type', 'is_acknowledged']
    search_fields = ['spare_part__code', 'spare_part__name']
    
    @action(detail=False, methods=['get'])
    def active_alerts(self, request):
        """الحصول على التنبيهات النشطة غير المُقرة"""
        alerts = StockAlert.objects.filter(is_acknowledged=False).order_by('-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def critical_alerts(self, request):
        """الحصول على التنبيهات الحرجة (انقطاع تام أو قريب جداً)"""
        alerts = StockAlert.objects.filter(
            is_acknowledged=False,
            alert_type__in=['critical', 'out_of_stock']
        ).order_by('-created_at')
        serializer = self.get_serializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def acknowledge(self, request, pk=None):
        """تأكيد التنبيه (وضع علامة كمقروء)"""
        from django.utils import timezone
        alert = self.get_object()
        alert.is_acknowledged = True
        alert.acknowledged_by = request.user.username
        alert.acknowledged_at = timezone.now()
        alert.save()
        
        serializer = self.get_serializer(alert)
        return Response(serializer.data)
