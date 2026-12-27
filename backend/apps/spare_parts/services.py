from django.db import transaction
from django.db.models import F, Sum
from decimal import Decimal
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    MaintenanceSparePartUsage,
    PurchaseBackorder,
    RemovedPart,
    SparePartCategory,
    SparePartUnit,
    StockMovement,
    WarehouseStock,
)


def sync_purchase_backorder(invoice_item):
    remaining = max(invoice_item.quantity - invoice_item.quantity_received, 0)
    if remaining:
        PurchaseBackorder.objects.update_or_create(
            invoice_item=invoice_item,
            defaults={'quantity_pending': remaining, 'status': 'pending'},
        )
    else:
        PurchaseBackorder.objects.filter(invoice_item=invoice_item).update(
            quantity_pending=0,
            status='fulfilled',
        )


def unit_status_for_warehouse(warehouse_type):
    status_by_type = {
        'new_parts': 'available',
        'refurbished': 'available',
        'maintenance': 'maintenance',
        'scrap': 'scrap',
    }
    try:
        return status_by_type[warehouse_type]
    except KeyError as error:
        raise ValidationError({'warehouse_type': 'نوع المخزن غير مدعوم لحركة القطع'}) from error


def create_part_units(warehouse, spare_part, quantity, procurement_source='approved_supplier', condition=None):
    if quantity <= 0:
        return []
    status = unit_status_for_warehouse(warehouse.warehouse_type)
    if condition is None:
        condition = 'recycled' if warehouse.warehouse_type == 'refurbished' else 'new'
    if spare_part.tracking_mode != 'serialized':
        return []
    category = spare_part.category
    if not category:
        category, _ = SparePartCategory.objects.get_or_create(
            name='غير مصنف',
            defaults={'code': 'UNCAT', 'is_active': True},
        )
    units = []
    for _ in range(quantity):
        units.append(SparePartUnit.objects.create(
            spare_part=spare_part,
            category=category,
            procurement_source=procurement_source,
            condition=condition,
            status=status,
            warehouse=warehouse,
        ))
    return units


def _ensure_available_units(warehouse, spare_part, quantity):
    units = list(SparePartUnit.objects.select_for_update().filter(
        warehouse=warehouse,
        spare_part=spare_part,
        status='available',
    ).order_by('id')[:quantity])
    if len(units) < quantity:
        missing = quantity - len(units)
        units.extend(create_part_units(warehouse, spare_part, missing))
    if spare_part.tracking_mode == 'serialized' and len(units) < quantity:
        raise ValidationError({'part_units': 'لا توجد وحدات مسلسلّة كافية لهذه القطعة'})
    return units


def _get_open_maintenance(maintenance_id):
    from apps.maintenance.models import Maintenance

    maintenance = Maintenance.objects.select_for_update().get(pk=maintenance_id)
    if maintenance.status in {'completed', 'cancelled'}:
        raise ValidationError({'maintenance': 'لا يمكن تسجيل حركة مخزون على صيانة مكتملة أو ملغاة'})
    return maintenance


def _quantity_delta(usage_data):
    quantity = usage_data['quantity_used']
    return quantity if usage_data.get('movement_type', 'used') == 'returned_to_stock' else -quantity


def _apply_stock_change(warehouse, spare_part, quantity_delta, usage, user):
    if quantity_delta == 0:
        return

    stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
        warehouse=warehouse,
        spare_part=spare_part,
        defaults={'quantity': 0},
    )
    if quantity_delta < 0 and stock.quantity < -quantity_delta:
        raise ValidationError({
            'error': 'الكمية المتاحة غير كافية لعكس حركة المخزون',
            'available_quantity': stock.quantity,
            'requested_quantity': -quantity_delta,
            'spare_part': spare_part.name,
        })

    stock.quantity += quantity_delta
    stock.save(update_fields=['quantity', 'last_updated'])
    StockMovement.objects.create(
        warehouse=warehouse,
        spare_part=spare_part,
        quantity_delta=quantity_delta,
        balance_after=stock.quantity,
        source_type='usage',
        source_id=usage.id,
        created_by=user.username if user and user.is_authenticated else '',
    )


@transaction.atomic
def create_maintenance_usage(usage_data, user):
    warehouse = usage_data.get('warehouse')
    spare_part = usage_data.get('spare_part')
    quantity = usage_data.get('quantity_used')
    if not warehouse or not spare_part or not quantity or not (
        usage_data.get('maintenance') or usage_data.get('trailer')
    ):
        raise ValidationError({'detail': 'يجب تحديد المخزن والقطعة والكمية والسيارة أو المقطورة'})

    if usage_data.get('maintenance'):
        usage_data['maintenance'] = _get_open_maintenance(usage_data['maintenance'].pk)
    if warehouse.warehouse_type == 'new_parts':
        usage_data['source_type'] = 'new'
    elif warehouse.warehouse_type == 'refurbished':
        usage_data['source_type'] = 'refurbished'
    quantity_delta = _quantity_delta(usage_data)
    selected_units = usage_data.pop('selected_units', None)

    stock, _ = WarehouseStock.objects.select_for_update().get_or_create(
        warehouse=warehouse,
        spare_part=spare_part,
        defaults={'quantity': 0},
    )
    if quantity_delta < 0 and stock.quantity < quantity:
        raise ValidationError({
            'error': 'الكمية المتاحة غير كافية',
            'available_quantity': stock.quantity,
            'requested_quantity': quantity,
            'spare_part': spare_part.name,
        })

    units = []
    if quantity_delta < 0:
        if selected_units:
            units = selected_units
        elif spare_part.tracking_mode == 'serialized':
            units = _ensure_available_units(warehouse, spare_part, quantity)
        allowed_statuses = {'available'}
        if selected_units and warehouse.warehouse_type == 'maintenance':
            allowed_statuses.add('maintenance')
        if selected_units and (len(units) != quantity or any(
            unit.spare_part_id != spare_part.id
            or unit.warehouse_id != warehouse.id
            or unit.status not in allowed_statuses
            for unit in units
        )):
            raise ValidationError({'part_units': 'الوحدات المحددة غير متاحة في المخزن المختار'})
        if usage_data.get('destination_location') == 'vehicle' and quantity != 1 and selected_units:
            raise ValidationError({'quantity_used': 'يجب تسجيل كل قطعة مسلسلة على حدة عند التركيب'})

    stock.quantity = F('quantity') + quantity_delta
    stock.save(update_fields=['quantity', 'last_updated'])
    stock.refresh_from_db()

    usage = MaintenanceSparePartUsage.objects.create(**usage_data)
    if units:
        usage.part_units.set(units)
        for unit in units:
            unit.status = 'installed' if usage.destination_location == 'vehicle' else 'maintenance'
            unit.vehicle = usage.maintenance.vehicle if usage.maintenance_id and unit.status == 'installed' else None
            unit.trailer = usage.trailer if usage.trailer_id and unit.status == 'installed' else None
            unit.warehouse = None
            unit.installed_at = unit.installed_at if unit.status != 'installed' else timezone.now()
            unit.save(update_fields=['status', 'vehicle', 'trailer', 'warehouse', 'installed_at', 'updated_at'])
    StockMovement.objects.create(
        warehouse=warehouse,
        spare_part=spare_part,
        quantity_delta=quantity_delta,
        balance_after=stock.quantity,
        source_type='usage',
        source_id=usage.id,
        created_by=user.username if user and user.is_authenticated else '',
    )
    if usage.maintenance_id:
        maintenance = usage.maintenance
        parts_cost = MaintenanceSparePartUsage.objects.filter(
            maintenance=maintenance,
        ).exclude(movement_type='returned_to_stock').aggregate(
            total=Sum('total_cost')
        )['total'] or Decimal('0')
        maintenance.parts_cost = parts_cost
        maintenance.calculate_total_cost()
        maintenance.save(update_fields=['parts_cost', 'labor_cost', 'other_cost', 'total_cost', 'updated_at'])
        from apps.maintenance.models import MaintenanceOrder
        MaintenanceOrder.objects.filter(maintenance=maintenance).update(
            estimated_cost=maintenance.total_cost,
            updated_at=timezone.now(),
        )
    return usage


@transaction.atomic
def update_maintenance_usage(usage, changes, user):
    if usage.maintenance_id:
        _get_open_maintenance(usage.maintenance_id)
    usage = MaintenanceSparePartUsage.objects.select_for_update().get(pk=usage.pk)
    if changes.get('maintenance', usage.maintenance) != usage.maintenance:
        raise ValidationError({'maintenance': 'لا يمكن نقل حركة قطعة إلى سجل صيانة آخر'})

    if RemovedPart.objects.filter(source_usage=usage).exists() and {
        'maintenance', 'spare_part', 'warehouse', 'quantity_used', 'movement_type',
    }.intersection(changes):
        raise ValidationError({'detail': 'لا يمكن تعديل حركة قطعة بعد تسجيلها كقطعة مستبدلة'})

    old_data = {
        'warehouse': usage.warehouse,
        'spare_part': usage.spare_part,
        'quantity_used': usage.quantity_used,
        'movement_type': usage.movement_type,
    }
    if not old_data['warehouse']:
        raise ValidationError({'detail': 'لا يمكن تعديل حركة مخزون لا تحتوي على مخزن'})
    new_data = {**old_data, **changes}
    if not new_data['warehouse'] or not new_data['spare_part']:
        raise ValidationError({'detail': 'يجب تحديد المخزن والقطعة'})
    if {'quantity_used', 'unit_cost'}.intersection(changes) and 'total_cost' not in changes:
        from decimal import Decimal

        new_data['total_cost'] = (
            Decimal(new_data['quantity_used']) * Decimal(new_data['unit_cost'])
        ).quantize(Decimal('0.01'))
        changes['total_cost'] = new_data['total_cost']

    stock_changes = {}
    old_key = (old_data['warehouse'].id, old_data['spare_part'].id)
    new_key = (new_data['warehouse'].id, new_data['spare_part'].id)
    stock_changes[old_key] = -_quantity_delta(old_data)
    stock_changes[new_key] = stock_changes.get(new_key, 0) + _quantity_delta(new_data)

    locations = {
        old_key: (old_data['warehouse'], old_data['spare_part']),
        new_key: (new_data['warehouse'], new_data['spare_part']),
    }
    for key in sorted(stock_changes):
        warehouse, spare_part = locations[key]
        _apply_stock_change(warehouse, spare_part, stock_changes[key], usage, user)

    previous_units = list(usage.part_units.select_for_update().all())
    for unit in previous_units:
        unit.status = 'available'
        unit.vehicle = None
        unit.trailer = None
        unit.warehouse = old_data['warehouse']
        unit.installed_at = None
        unit.save(update_fields=['status', 'vehicle', 'trailer', 'warehouse', 'installed_at', 'updated_at'])

    for field, value in changes.items():
        setattr(usage, field, value)
    usage.save()
    usage.part_units.clear()

    new_quantity_delta = _quantity_delta(new_data)
    if new_quantity_delta < 0 and new_data['spare_part'].tracking_mode == 'serialized':
        units = _ensure_available_units(
            new_data['warehouse'],
            new_data['spare_part'],
            new_data['quantity_used'],
        )
        for unit in units:
            unit.status = 'installed' if usage.destination_location == 'vehicle' else 'maintenance'
            unit.vehicle = usage.maintenance.vehicle if usage.maintenance_id and unit.status == 'installed' else None
            unit.trailer = usage.trailer if usage.trailer_id and unit.status == 'installed' else None
            unit.warehouse = None
            unit.installed_at = timezone.now() if unit.status == 'installed' else None
            unit.save(update_fields=['status', 'vehicle', 'trailer', 'warehouse', 'installed_at', 'updated_at'])
        usage.part_units.set(units)
    return usage


@transaction.atomic
def delete_maintenance_usage(usage, user):
    if usage.maintenance_id:
        _get_open_maintenance(usage.maintenance_id)
    usage = MaintenanceSparePartUsage.objects.select_for_update().get(pk=usage.pk)
    if RemovedPart.objects.filter(source_usage=usage).exists():
        raise ValidationError({'detail': 'لا يمكن حذف حركة قطعة بعد تسجيلها كقطعة مستبدلة'})
    if not usage.warehouse:
        raise ValidationError({'detail': 'لا يمكن عكس حركة مخزون لا تحتوي على مخزن'})

    quantity_delta = -_quantity_delta({
        'quantity_used': usage.quantity_used,
        'movement_type': usage.movement_type,
    })
    _apply_stock_change(usage.warehouse, usage.spare_part, quantity_delta, usage, user)
    for unit in usage.part_units.select_for_update().all():
        unit.status = 'available'
        unit.vehicle = None
        unit.trailer = None
        unit.warehouse = usage.warehouse
        unit.installed_at = None
        unit.save(update_fields=['status', 'vehicle', 'trailer', 'warehouse', 'installed_at', 'updated_at'])
    usage.delete()
