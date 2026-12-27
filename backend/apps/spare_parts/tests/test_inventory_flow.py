from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from decimal import Decimal
from apps.branches.models import Branch
from apps.spare_parts.models import (
    WarehouseStock, StockMovement, Supplier, Warehouse, SparePart, SparePartCategory,
    PurchaseInvoice, PurchaseInvoiceItem, MaintenanceSparePartUsage, RemovedPart,
    PurchaseOrder, PurchaseBackorder, SupplierInstallment, SparePartUnit,
    StockTransfer, Stocktake,
)


class InventoryFlowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='tester', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        # create minimal branch, warehouse, supplier, spare part
        self.branch = Branch.objects.create(name='Main Branch', code='MB')
        self.warehouse = Warehouse.objects.create(name='Main Warehouse', branch=self.branch)
        Warehouse.objects.create(
            name='Maintenance Warehouse',
            branch=self.branch,
            warehouse_type='maintenance',
        )
        Warehouse.objects.create(
            name='Scrap Warehouse',
            branch=self.branch,
            warehouse_type='scrap',
        )
        self.supplier = Supplier.objects.create(name='Test Supplier', contact_person='P', phone='123', address='addr')
        self.spare = SparePart.objects.create(code='SP-001', name='Test Part', unit_price=10.0, supplier=self.supplier)
        # create a vehicle for maintenance records
        from apps.vehicles.models import Vehicle
        self.vehicle = Vehicle.objects.create(plate_number='TEST123', make='Make', model='Model', year=2020, branch=self.branch)

    def test_spare_parts_reference_lists_load_successfully(self):
        for path in (
            '/api/spare-parts/spare-parts/',
            '/api/spare-parts/categories/',
            '/api/spare-parts/suppliers/',
            '/api/branches/',
            '/api/spare-parts/warehouses/',
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(
            set(Warehouse.objects.filter(branch=self.branch).values_list('warehouse_type', flat=True)),
            {'new_parts', 'maintenance', 'scrap'},
        )

    def test_branch_does_not_create_warehouses_and_blank_name_is_generated(self):
        branch = Branch.objects.create(name='On Demand Branch', code='ODB')
        self.assertFalse(Warehouse.objects.filter(branch=branch).exists())
        warehouse = Warehouse.objects.create(
            branch=branch,
            warehouse_type='new_parts',
            name='',
        )
        self.assertTrue(warehouse.name)
        self.assertIn(warehouse.code, warehouse.name)

    def test_stock_movements_can_be_filtered_by_date(self):
        from datetime import datetime, timezone

        older = StockMovement.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity_delta=2,
            balance_after=2,
            source_type='purchase',
        )
        current = StockMovement.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity_delta=-1,
            balance_after=1,
            source_type='usage',
        )
        StockMovement.objects.filter(pk=older.pk).update(
            created_at=datetime(2026, 9, 30, 12, 0, tzinfo=timezone.utc),
        )
        StockMovement.objects.filter(pk=current.pk).update(
            created_at=datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc),
        )

        response = self.client.get('/api/spare-parts/stock-movements/', {
            'start_date': '2026-10-01',
            'end_date': '2026-10-31',
        })

        self.assertEqual(response.status_code, 200)
        rows = response.data.get('results', response.data)
        self.assertEqual([row['id'] for row in rows], [current.id])
        self.assertEqual(rows[0]['branch_name'], self.branch.name)

    def test_stock_movements_reject_invalid_date_filter(self):
        response = self.client.get('/api/spare-parts/stock-movements/', {
            'start_date': 'not-a-date',
        })

        self.assertEqual(response.status_code, 400)

    def test_part_units_receive_category_scoped_serials(self):
        category = SparePartCategory.objects.create(name='Serial Parts', code='SER')
        first = SparePartUnit.objects.create(spare_part=self.spare, category=category)
        second = SparePartUnit.objects.create(spare_part=self.spare, category=category)

        self.assertEqual(first.serial_number, 'SER-000001')
        self.assertEqual(second.serial_number, 'SER-000002')
        self.assertEqual(first.barcode, first.serial_number)
        self.assertEqual(second.barcode, second.serial_number)
        response = self.client.get(
            '/api/spare-parts/part-units/',
            {'category': category.id, 'search': second.serial_number},
        )
        self.assertEqual(response.status_code, 200)
        rows = response.data.get('results', response.data)
        self.assertEqual([item['serial_number'] for item in rows], [second.serial_number])

    def test_category_hierarchy_returns_full_path_and_rejects_cycles(self):
        parent = SparePartCategory.objects.create(
            name='Engines',
            code='ENG',
            branch=self.branch,
        )
        response = self.client.post('/api/spare-parts/categories/', {
            'name': 'Pistons',
            'branch': self.branch.id,
            'parent': parent.id,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        child_id = response.data['id']
        self.assertEqual(response.data['full_name'], 'Engines / Pistons')
        self.assertEqual(response.data['parent_name'], parent.name)

        response = self.client.patch(
            f'/api/spare-parts/categories/{parent.id}/',
            {'parent': child_id},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        parent.refresh_from_db()
        self.assertIsNone(parent.parent_id)

    def test_quantity_tracked_part_does_not_create_serial_units(self):
        from apps.spare_parts.services import create_part_units

        self.assertEqual(create_part_units(self.warehouse, self.spare, 3), [])
        self.assertFalse(SparePartUnit.objects.filter(spare_part=self.spare).exists())

    def test_opening_balance_is_audited_and_can_only_be_set_once(self):
        fractional_part = SparePart.objects.create(
            code='SP-FRACTION',
            name='Fractional Quantity Part',
        )
        response = self.client.post(
            '/api/spare-parts/warehouse-stock/set_opening_balance/',
            {'warehouse': self.warehouse.id, 'spare_part': fractional_part.id, 'quantity': 1.5},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(WarehouseStock.objects.filter(
            warehouse=self.warehouse,
            spare_part=fractional_part,
        ).exists())

        response = self.client.post(
            '/api/spare-parts/warehouse-stock/set_opening_balance/',
            {'warehouse': self.warehouse.id, 'spare_part': self.spare.id, 'quantity': 0},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        stock = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(stock.opening_balance, 0)
        movement = StockMovement.objects.get(
            warehouse=self.warehouse,
            spare_part=self.spare,
            source_type='opening_balance',
        )
        self.assertEqual(movement.quantity_delta, 0)
        self.assertEqual(movement.created_by, self.user.username)

        response = self.client.post(
            '/api/spare-parts/warehouse-stock/set_opening_balance/',
            {'warehouse': self.warehouse.id, 'spare_part': self.spare.id, 'quantity': 4},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 0)
        self.assertEqual(StockMovement.objects.filter(
            warehouse=self.warehouse,
            spare_part=self.spare,
        ).count(), 1)

    def test_serialized_part_opening_balance_creates_tracked_units(self):
        category = SparePartCategory.objects.create(name='Opening Serial Parts', code='OSP')
        self.spare.category = category
        self.spare.tracking_mode = 'serialized'
        self.spare.save(update_fields=['category', 'tracking_mode'])

        response = self.client.post(
            '/api/spare-parts/warehouse-stock/set_opening_balance/',
            {'warehouse': self.warehouse.id, 'spare_part': self.spare.id, 'quantity': 2},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(
            SparePartUnit.objects.filter(
                spare_part=self.spare,
                warehouse=self.warehouse,
                status='available',
            ).count(),
            2,
        )

    def test_minimum_stock_alert_is_configured_per_warehouse(self):
        second_warehouse = Warehouse.objects.create(
            name='Second Warehouse',
            branch=self.branch,
            warehouse_type='new_parts',
        )
        low_stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=3,
            min_stock_level=4,
        )
        above_threshold = WarehouseStock.objects.create(
            warehouse=second_warehouse,
            spare_part=self.spare,
            quantity=3,
            min_stock_level=2,
        )

        response = self.client.get('/api/spare-parts/warehouse-stock/low_stock/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        rows = response.data if isinstance(response.data, list) else response.data['results']
        self.assertEqual([row['id'] for row in rows], [low_stock.id])

        response = self.client.patch(
            f'/api/spare-parts/warehouse-stock/{above_threshold.id}/set_min_stock_level/',
            {'min_stock_level': 5},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        low_stock.refresh_from_db()
        above_threshold.refresh_from_db()
        self.assertEqual(low_stock.min_stock_level, 4)
        self.assertEqual(above_threshold.min_stock_level, 5)

    def test_stock_transfer_changes_balances_only_at_dispatch_and_receipt(self):
        destination_branch = Branch.objects.create(name='Destination Branch', code='DB')
        destination = Warehouse.objects.create(
            name='Destination Parts',
            branch=destination_branch,
            warehouse_type='new_parts',
        )
        source_stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=4,
        )
        response = self.client.post('/api/spare-parts/stock-transfers/', {
            'source_warehouse': self.warehouse.id,
            'destination_warehouse': destination.id,
            'items': [{'spare_part': self.spare.id, 'quantity': 3}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        transfer_id = response.data['id']
        self.assertEqual(response.data['status'], 'submitted')
        self.assertFalse(WarehouseStock.objects.filter(
            warehouse=destination,
            spare_part=self.spare,
        ).exists())

        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/approve/')
        self.assertEqual(response.status_code, 403)
        source_stock.refresh_from_db()
        self.assertEqual(source_stock.quantity, 4)
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/approve/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/dispatch_stock/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        source_stock.refresh_from_db()
        self.assertEqual(source_stock.quantity, 1)
        self.assertFalse(WarehouseStock.objects.filter(
            warehouse=destination,
            spare_part=self.spare,
        ).exists())

        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/receive/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        destination_stock = WarehouseStock.objects.get(
            warehouse=destination,
            spare_part=self.spare,
        )
        source_stock.refresh_from_db()
        self.assertEqual(source_stock.quantity + destination_stock.quantity, 4)
        self.assertEqual(destination_stock.quantity, 3)
        self.assertEqual(
            sorted(StockMovement.objects.filter(
                source_type='transfer',
                source_id=transfer_id,
            ).values_list('quantity_delta', flat=True)),
            [-3, 3],
        )
        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/receive/')
        self.assertEqual(response.status_code, 400)
        destination_stock.refresh_from_db()
        self.assertEqual(destination_stock.quantity, 3)

    def test_stock_transfer_can_move_between_warehouses_in_same_branch(self):
        destination = Warehouse.objects.create(
            name='Second Parts Store',
            branch=self.branch,
            warehouse_type='new_parts',
        )
        response = self.client.post('/api/spare-parts/stock-transfers/', {
            'source_warehouse': self.warehouse.id,
            'destination_warehouse': destination.id,
            'items': [{'spare_part': self.spare.id, 'quantity': 1}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())

    def test_serialized_stock_transfer_tracks_units_in_transit(self):
        destination_branch = Branch.objects.create(name='Serial Destination', code='SD')
        destination = Warehouse.objects.create(
            name='Serial Destination Parts',
            branch=destination_branch,
            warehouse_type='new_parts',
        )
        category = SparePartCategory.objects.create(name='Transfer Serial Parts', code='TSP')
        self.spare.category = category
        self.spare.tracking_mode = 'serialized'
        self.spare.save(update_fields=['category', 'tracking_mode'])
        source_stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=1,
        )
        unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=self.warehouse,
        )

        response = self.client.post('/api/spare-parts/stock-transfers/', {
            'source_warehouse': self.warehouse.id,
            'destination_warehouse': destination.id,
            'items': [{'spare_part': self.spare.id, 'quantity': 1, 'units': [unit.id]}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        transfer_id = response.data['id']
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/approve/')
        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/dispatch_stock/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        unit.refresh_from_db()
        source_stock.refresh_from_db()
        self.assertEqual(unit.status, 'in_transit')
        self.assertIsNone(unit.warehouse_id)
        self.assertEqual(source_stock.quantity, 0)

        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/receive/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        unit.refresh_from_db()
        self.assertEqual(unit.status, 'available')
        self.assertEqual(unit.warehouse_id, destination.id)
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=destination, spare_part=self.spare).quantity,
            1,
        )

    def test_transfer_dispatch_prevalidates_all_lines_before_stock_changes(self):
        destination_branch = Branch.objects.create(name='Prevalidation Destination', code='PD')
        destination = Warehouse.objects.create(
            name='Prevalidation Parts',
            branch=destination_branch,
            warehouse_type='new_parts',
        )
        first_part = SparePart.objects.create(code='SP-A', name='Part A')
        second_part = SparePart.objects.create(code='SP-B', name='Part B')
        first_stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=first_part,
            quantity=2,
        )
        WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=second_part,
            quantity=1,
        )
        response = self.client.post('/api/spare-parts/stock-transfers/', {
            'source_warehouse': self.warehouse.id,
            'destination_warehouse': destination.id,
            'items': [
                {'spare_part': first_part.id, 'quantity': 1},
                {'spare_part': second_part.id, 'quantity': 2},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        transfer_id = response.data['id']
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/approve/')
        response = self.client.post(f'/api/spare-parts/stock-transfers/{transfer_id}/dispatch_stock/')
        self.assertEqual(response.status_code, 400)
        first_stock.refresh_from_db()
        self.assertEqual(first_stock.quantity, 2)
        self.assertFalse(StockMovement.objects.filter(
            source_type='transfer',
            source_id=transfer_id,
        ).exists())
        self.assertEqual(StockTransfer.objects.get(pk=transfer_id).status, 'approved')

    def test_stocktake_adjustment_is_applied_only_after_manager_approval(self):
        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        response = self.client.post('/api/spare-parts/stocktakes/', {
            'warehouse': self.warehouse.id,
            'items': [{'spare_part': self.spare.id, 'counted_quantity': 3}],
            'notes': 'جرد عينة',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        stocktake_id = response.data['id']
        self.assertEqual(response.data['status'], 'submitted')
        self.assertEqual(response.data['items'][0]['expected_quantity'], 5)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 5)

        response = self.client.post(f'/api/spare-parts/stocktakes/{stocktake_id}/approve/')
        self.assertEqual(response.status_code, 403)
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        response = self.client.post(f'/api/spare-parts/stocktakes/{stocktake_id}/approve/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(response.data['status'], 'approved')
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 3)
        movement = StockMovement.objects.get(source_type='stocktake', source_id=stocktake_id)
        self.assertEqual(movement.quantity_delta, -2)
        self.assertEqual(movement.balance_after, 3)
        self.assertEqual(movement.created_by, self.user.username)
        self.assertEqual(
            self.client.post(f'/api/spare-parts/stocktakes/{stocktake_id}/approve/').status_code,
            400,
        )

    def test_stocktake_refuses_approval_if_balance_changed_since_count(self):
        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        response = self.client.post('/api/spare-parts/stocktakes/', {
            'warehouse': self.warehouse.id,
            'items': [{'spare_part': self.spare.id, 'counted_quantity': 4}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        stock.quantity = 6
        stock.save(update_fields=['quantity'])
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])

        response = self.client.post(f'/api/spare-parts/stocktakes/{response.data["id"]}/approve/')
        self.assertEqual(response.status_code, 409, response.content.decode())
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 6)
        self.assertFalse(StockMovement.objects.filter(source_type='stocktake').exists())

    def test_serialized_stocktake_marks_missing_and_recovers_found_units(self):
        category = SparePartCategory.objects.create(name='Stocktake Serial Parts', code='STP')
        self.spare.category = category
        self.spare.tracking_mode = 'serialized'
        self.spare.save(update_fields=['category', 'tracking_mode'])
        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=2,
        )
        first_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=self.warehouse,
        )
        second_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=self.warehouse,
        )

        response = self.client.post('/api/spare-parts/stocktakes/', {
            'warehouse': self.warehouse.id,
            'items': [{
                'spare_part': self.spare.id,
                'counted_quantity': 1,
                'counted_units': [first_unit.id],
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        first_stocktake_id = response.data['id']
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        response = self.client.post(f'/api/spare-parts/stocktakes/{first_stocktake_id}/approve/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        first_unit.refresh_from_db()
        second_unit.refresh_from_db()
        stock.refresh_from_db()
        self.assertEqual(first_unit.status, 'available')
        self.assertEqual(second_unit.status, 'missing')
        self.assertEqual(second_unit.warehouse_id, self.warehouse.id)
        self.assertEqual(stock.quantity, 1)

        response = self.client.post('/api/spare-parts/stocktakes/', {
            'warehouse': self.warehouse.id,
            'items': [{
                'spare_part': self.spare.id,
                'counted_quantity': 2,
                'counted_units': [first_unit.id, second_unit.id],
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        response = self.client.post(f'/api/spare-parts/stocktakes/{response.data["id"]}/approve/')
        self.assertEqual(response.status_code, 200, response.content.decode())
        first_unit.refresh_from_db()
        second_unit.refresh_from_db()
        stock.refresh_from_db()
        self.assertEqual(first_unit.status, 'available')
        self.assertEqual(second_unit.status, 'available')
        self.assertEqual(stock.quantity, 2)

    def test_replacement_requires_old_part_decision_and_repair_order_tracks_it(self):
        from apps.maintenance.models import Maintenance

        category = SparePartCategory.objects.create(name='Replacement Parts', code='REP')
        self.spare.category = category
        self.spare.save(update_fields=['category'])
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=1)
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='تغيير قطعة',
            start_date='2026-10-17T10:00:00Z',
            status='in_progress',
            created_by=self.user,
        )
        self.vehicle.status = 'maintenance'
        self.vehicle.save(update_fields=['status', 'updated_at'])
        replacement_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=self.warehouse,
        )
        old_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            status='installed',
            vehicle=self.vehicle,
        )

        response = self.client.post(
            f'/api/spare-parts/part-units/{replacement_unit.id}/install/',
            {
                'target_type': 'vehicle',
                'maintenance': maintenance.id,
                'is_replacement': True,
                'replaced_unit': old_unit.id,
                'replaced_outcome': 'reconditioning',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        usage = MaintenanceSparePartUsage.objects.get(pk=response.data['id'])
        self.assertTrue(usage.is_replacement)
        self.assertEqual(usage.replaced_unit_id, old_unit.id)
        replacement_unit.refresh_from_db()
        self.assertEqual(replacement_unit.status, 'installed')

        finish_url = f'/api/maintenance/maintenance/{maintenance.id}/finish/'
        finish_payload = {
            'performed_by': 'فني الصيانة',
            'service_location': 'internal',
            'results_summary': 'تم تغيير القطعة',
        }
        response = self.client.post(finish_url, finish_payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())
        old_unit.refresh_from_db()
        self.assertEqual(old_unit.status, 'maintenance')
        self.assertEqual(old_unit.warehouse.warehouse_type, 'maintenance')
        self.assertEqual(RemovedPart.objects.get(source_usage=usage).status, 'reconditioning')

        response = self.client.post('/api/spare-parts/part-repair-orders/', {
            'units': [old_unit.id],
            'maintenance': maintenance.id,
            'location': 'external_workshop',
            'external_workshop': 'ورشة الاختبار',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        order_id = response.data['id']
        refurbished_warehouse = Warehouse.objects.create(
            name='Refurbished Parts',
            branch=self.branch,
            warehouse_type='refurbished',
        )
        response = self.client.post(
            f'/api/spare-parts/part-repair-orders/{order_id}/complete/',
            {
                'destination': 'recycled_stock',
                'destination_warehouse': refurbished_warehouse.id,
                'repair_cost': '25.00',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        old_unit.refresh_from_db()
        self.assertEqual(old_unit.status, 'available')
        self.assertEqual(old_unit.condition, 'recycled')
        self.assertEqual(old_unit.warehouse_id, refurbished_warehouse.id)

    def test_part_install_requires_replaced_part_disposition_before_stock_deduction(self):
        category = SparePartCategory.objects.create(name='Decision Parts', code='DEC')
        self.spare.category = category
        self.spare.save(update_fields=['category'])
        stock = WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=1)
        unit = SparePartUnit.objects.create(spare_part=self.spare, category=category, warehouse=self.warehouse)

        response = self.client.post(
            f'/api/spare-parts/part-units/{unit.id}/install/',
            {'target_type': 'vehicle'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 1)
        unit.refresh_from_db()
        self.assertEqual(unit.status, 'available')
        self.assertFalse(MaintenanceSparePartUsage.objects.exists())

    def test_part_install_on_trailer_deducts_only_after_scrap_decision(self):
        from apps.vehicles.models import Trailer

        category = SparePartCategory.objects.create(name='Trailer Parts', code='TRL')
        self.spare.category = category
        self.spare.save(update_fields=['category'])
        new_warehouse = Warehouse.objects.create(
            name='Trailer New Parts',
            branch=self.branch,
            warehouse_type='new_parts',
        )
        scrap_warehouse = Warehouse.objects.get(
            branch=self.branch,
            warehouse_type='scrap',
        )
        stock = WarehouseStock.objects.create(warehouse=new_warehouse, spare_part=self.spare, quantity=1)
        trailer = Trailer.objects.create(
            plate_number='TRL-TEST-1',
            manufacture_year=2022,
            branch=self.branch,
        )
        replacement_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=new_warehouse,
        )
        old_unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            status='installed',
            trailer=trailer,
        )

        response = self.client.post(
            f'/api/spare-parts/part-units/{replacement_unit.id}/install/',
            {
                'target_type': 'trailer',
                'trailer': trailer.id,
                'replaced_unit': old_unit.id,
                'replaced_outcome': 'scrapped',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 0)
        replacement_unit.refresh_from_db()
        self.assertEqual(replacement_unit.status, 'installed')
        self.assertEqual(replacement_unit.trailer_id, trailer.id)
        old_unit.refresh_from_db()
        self.assertEqual(old_unit.status, 'scrap')
        self.assertEqual(old_unit.warehouse_id, scrap_warehouse.id)
        self.assertEqual(WarehouseStock.objects.get(
            warehouse=scrap_warehouse,
            spare_part=self.spare,
        ).quantity, 1)
        usage = MaintenanceSparePartUsage.objects.get(pk=response.data['id'])
        self.assertIsNone(usage.maintenance_id)
        self.assertEqual(usage.trailer_id, trailer.id)
        removed = RemovedPart.objects.get(source_usage=usage)
        self.assertEqual(removed.trailer_id, trailer.id)
        self.assertEqual(removed.status, 'scrapped')

    def test_supplier_supports_multiple_contacts_phones_and_bank_accounts(self):
        response = self.client.post('/api/spare-parts/suppliers/', {
            'name': 'Multi-contact Supplier',
            'email': 'accounts@example.test',
            'address': 'Supplier address',
            'contacts': [
                {'name': 'First Contact', 'job_title': 'Sales Manager'},
                {'name': 'Second Contact', 'job_title': 'Accountant'},
            ],
            'phones': [
                {'phone_number': '01000000001'},
                {'phone_number': '01000000002'},
            ],
            'bank_accounts': [
                {'bank_name': 'Main Bank', 'account_number': '0000123456'},
                {'bank_name': 'Second Bank', 'account_number': '9876543210'},
            ],
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        supplier = Supplier.objects.get(pk=response.data['id'])
        self.assertEqual(list(supplier.contacts.values_list('name', 'job_title')), [
            ('First Contact', 'Sales Manager'),
            ('Second Contact', 'Accountant'),
        ])
        self.assertEqual(list(supplier.phones.values_list('phone_number', flat=True)), [
            '01000000001', '01000000002',
        ])
        self.assertEqual(list(supplier.bank_accounts.values_list('account_number', flat=True)), [
            '0000123456', '9876543210',
        ])
        self.assertEqual(response.data['contact_person'], 'First Contact')
        self.assertEqual(response.data['phone'], '01000000001')

    def test_supplier_update_replaces_multiple_details_and_keeps_legacy_fields(self):
        response = self.client.put(
            f'/api/spare-parts/suppliers/{self.supplier.pk}/',
            {
                'name': self.supplier.name,
                'email': '',
                'address': self.supplier.address,
                'contacts': [{'name': 'Updated Contact', 'job_title': 'Owner'}],
                'phones': [{'phone_number': '02000000000'}],
                'bank_accounts': [{'account_number': '0011223344'}],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.contact_person, 'Updated Contact')
        self.assertEqual(self.supplier.phone, '02000000000')
        self.assertEqual(self.supplier.contacts.count(), 1)
        self.assertEqual(self.supplier.phones.count(), 1)
        self.assertEqual(self.supplier.bank_accounts.count(), 1)

    def test_supplier_legacy_single_contact_and_phone_are_still_supported(self):
        response = self.client.post('/api/spare-parts/suppliers/', {
            'name': 'Legacy Supplier',
            'contact_person': 'Legacy Contact',
            'phone': '01000000003',
            'address': 'Legacy address',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        supplier = Supplier.objects.get(pk=response.data['id'])
        self.assertEqual(supplier.contacts.get().name, 'Legacy Contact')
        self.assertEqual(supplier.phones.get().phone_number, '01000000003')

    def test_maintenance_usage_preserves_refurbished_source(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance

        refurbished_warehouse = Warehouse.objects.create(
            name='Refurbished Source',
            branch=self.branch,
            warehouse_type='refurbished',
        )
        WarehouseStock.objects.create(
            warehouse=refurbished_warehouse,
            spare_part=self.spare,
            quantity=3,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='install refurbished part',
            start_date=timezone.now(),
            created_by=self.user,
        )

        response = self.client.post('/api/spare-parts/maintenance-usage/', {
            'maintenance': maintenance.id,
            'spare_part': self.spare.id,
            'warehouse': refurbished_warehouse.id,
            'quantity_used': 1,
            'source_type': 'refurbished',
            'unit_cost': '10.00',
            'total_cost': '10.00',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['source_type'], 'refurbished')
        self.assertEqual(
            MaintenanceSparePartUsage.objects.get(pk=response.data['id']).source_type,
            'refurbished',
        )

    def test_spare_part_can_be_created_without_supplier_or_price(self):
        category = SparePartCategory.objects.create(name='Parts Without Supplier')
        response = self.client.post('/api/spare-parts/spare-parts/', {
            'name': 'Unpriced Part',
            'category': category.pk,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        spare_part = SparePart.objects.get(pk=response.data['id'])
        self.assertIsNone(spare_part.supplier)
        self.assertEqual(spare_part.unit_price, Decimal('0.00'))
        self.assertIsNone(response.data['supplier_name'])
        list_response = self.client.get('/api/spare-parts/spare-parts/')
        self.assertEqual(list_response.status_code, 200, list_response.content.decode())
        listed_part = next(item for item in list_response.data['results'] if item['id'] == spare_part.id)
        self.assertIsNone(listed_part['supplier_name'])

    def test_stock_history_prevents_deleting_warehouse_and_spare_part(self):
        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=4,
        )
        StockMovement.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity_delta=4,
            balance_after=4,
            source_type='manual',
            created_by=self.user.username,
        )

        delete_warehouse = self.client.delete(f'/api/spare-parts/warehouses/{self.warehouse.id}/')
        delete_spare_part = self.client.delete(f'/api/spare-parts/spare-parts/{self.spare.id}/')

        self.assertEqual(delete_warehouse.status_code, 400)
        self.assertEqual(delete_spare_part.status_code, 400)
        self.assertTrue(WarehouseStock.objects.filter(pk=stock.pk).exists())
        self.assertTrue(StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare).exists())

    def test_updating_and_deleting_maintenance_usage_reconcile_stock(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance

        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='inventory corrections',
            start_date=timezone.now(),
            created_by=self.user,
        )
        created = self.client.post('/api/spare-parts/maintenance-usage/', {
            'maintenance': maintenance.id,
            'spare_part': self.spare.id,
            'warehouse': self.warehouse.id,
            'quantity_used': 2,
            'unit_cost': '10.00',
            'total_cost': '20.00',
        }, format='json')
        self.assertEqual(created.status_code, 201)
        usage_id = created.data['id']

        updated = self.client.patch(
            f'/api/spare-parts/maintenance-usage/{usage_id}/',
            {'quantity_used': 3, 'total_cost': '30.00'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 2)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.parts_cost, Decimal('30.00'))
        self.assertEqual(
            list(StockMovement.objects.filter(source_type='usage', source_id=usage_id).order_by('id').values_list('quantity_delta', flat=True)),
            [-2, -1],
        )

        deleted = self.client.delete(f'/api/spare-parts/maintenance-usage/{usage_id}/')
        self.assertEqual(deleted.status_code, 204)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 5)
        self.assertEqual(
            StockMovement.objects.filter(source_type='usage', source_id=usage_id).order_by('-id').first().quantity_delta,
            3,
        )
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.parts_cost, Decimal('0.00'))

    def test_maintenance_creation_and_part_issue_are_atomic(self):
        from apps.maintenance.models import Maintenance

        refurbished_warehouse = Warehouse.objects.create(
            name='Refurbished Issue Source',
            branch=self.branch,
            warehouse_type='refurbished',
        )
        stock = WarehouseStock.objects.create(
            warehouse=refurbished_warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        response = self.client.post('/api/maintenance/maintenance/', {
            'vehicle': self.vehicle.id,
            'type': 'repair',
            'description': 'صرف قطع الغيار',
            'start_date': '2026-10-06T10:00:00Z',
            'parts': [{
                'spare_part': self.spare.id,
                'warehouse': refurbished_warehouse.id,
                'quantity_used': 2,
                'source_type': 'refurbished',
            }],
        }, format='json')

        self.assertEqual(response.status_code, 201)
        maintenance = Maintenance.objects.get(pk=response.data['id'])
        usage = MaintenanceSparePartUsage.objects.get(maintenance=maintenance)
        stock.refresh_from_db()
        movement = StockMovement.objects.get(source_type='usage', source_id=usage.id)
        self.assertEqual(stock.quantity, 3)
        self.assertEqual(usage.source_type, 'refurbished')
        self.assertEqual(usage.total_cost, Decimal('20.00'))
        self.assertEqual(maintenance.parts_cost, Decimal('20.00'))
        self.assertEqual(response.data['parts_cost'], '20.00')
        self.assertEqual(movement.quantity_delta, -2)
        self.assertEqual(maintenance.status, 'in_progress')
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.status, 'maintenance')

    def test_maintenance_creation_rolls_back_when_parts_exceed_stock(self):
        from apps.maintenance.models import Maintenance

        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        response = self.client.post('/api/maintenance/maintenance/', {
            'vehicle': self.vehicle.id,
            'type': 'repair',
            'description': 'كمية غير كافية',
            'start_date': '2026-10-06T10:00:00Z',
            'parts': [
                {
                    'spare_part': self.spare.id,
                    'warehouse': self.warehouse.id,
                    'quantity_used': 3,
                },
                {
                    'spare_part': self.spare.id,
                    'warehouse': self.warehouse.id,
                    'quantity_used': 3,
                },
            ],
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Maintenance.objects.exists())
        self.assertFalse(MaintenanceSparePartUsage.objects.exists())
        self.assertFalse(StockMovement.objects.filter(source_type='usage').exists())
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 5)

    def test_purchase_received_increments_stock_and_creates_movement(self):
        self.spare.tracking_mode = 'serialized'
        self.spare.save(update_fields=['tracking_mode'])
        payload = {
            'invoice_number': 'INV-001',
            'supplier': self.supplier.id,
            'invoice_date': '2020-01-01',
            'total_amount': '100.00',
            'payment_type': 'cash',
            'status': 'received',
            'items': [
                {
                    'spare_part': self.spare.id,
                    'quantity': 5,
                    'unit_price': '10.00',
                    'total': '50.00',
                    'warehouse': self.warehouse.id,
                    'quantity_received': 0,
                    'procurement_source': 'import',
                }
            ]
        }

        resp = self.client.post('/api/spare-parts/purchase-invoices/', payload, format='json')
        self.assertEqual(resp.status_code, 201)

        ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(ws.quantity, 5)
        self.assertEqual(PurchaseInvoiceItem.objects.get(invoice_id=resp.data['id']).quantity_received, 5)
        units = SparePartUnit.objects.filter(spare_part=self.spare, warehouse=self.warehouse)
        self.assertEqual(units.count(), 5)
        self.assertEqual(units.values_list('procurement_source', flat=True).distinct().get(), 'import')

        movements = StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare, source_type='purchase')
        self.assertTrue(movements.exists())
        self.assertEqual(movements.first().quantity_delta, 5)

    def test_partial_purchase_creation_receives_only_declared_quantity(self):
        response = self.client.post('/api/spare-parts/purchase-invoices/', {
            'invoice_number': 'INV-PARTIAL-CREATE',
            'supplier': self.supplier.id,
            'invoice_date': '2026-09-10',
            'payment_type': 'on_account',
            'status': 'partial',
            'items': [{
                'spare_part': self.spare.id,
                'description': 'فلتر للسيارة',
                'quantity': 5,
                'quantity_received': 2,
                'unit_price': '10.00',
                'warehouse': self.warehouse.id,
            }],
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        item = PurchaseInvoiceItem.objects.get(invoice_id=response.data['id'])
        self.assertEqual(item.quantity_received, 2)
        backorder = PurchaseBackorder.objects.get(invoice_item=item)
        self.assertEqual(backorder.quantity_pending, 3)
        self.assertEqual(response.data['items'][0]['remaining_quantity'], 3)
        self.assertEqual(response.data['items'][0]['description'], 'فلتر للسيارة')
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity,
            2,
        )
        self.assertEqual(
            StockMovement.objects.get(source_type='purchase', source_id=item.id).quantity_delta,
            2,
        )
        received = self.client.post(
            f'/api/spare-parts/purchase-invoices/{response.data["id"]}/mark_received/'
        )
        self.assertEqual(received.status_code, 200)
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity,
            5,
        )
        backorder.refresh_from_db()
        self.assertEqual(backorder.quantity_pending, 0)
        self.assertEqual(backorder.status, 'fulfilled')
        duplicate_received = self.client.post(
            f'/api/spare-parts/purchase-invoices/{response.data["id"]}/mark_received/'
        )
        self.assertEqual(duplicate_received.status_code, 400)
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity,
            5,
        )
        self.assertEqual(
            list(StockMovement.objects.filter(source_type='purchase', source_id=item.id).order_by('id').values_list('quantity_delta', flat=True)),
            [2, 3],
        )

    def test_mark_invoice_received_only_adds_remaining_quantity(self):
        invoice = PurchaseInvoice.objects.create(
            invoice_number='INV-PARTIAL-MARK',
            supplier=self.supplier,
            invoice_date='2026-09-10',
            total_amount='50.00',
            payment_type='on_account',
            status='partial',
        )
        item = PurchaseInvoiceItem.objects.create(
            invoice=invoice,
            spare_part=self.spare,
            quantity=5,
            quantity_received=3,
            unit_price='10.00',
            total='50.00',
            warehouse=self.warehouse,
        )
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=3)

        response = self.client.post(
            f'/api/spare-parts/purchase-invoices/{invoice.id}/mark_received/'
        )

        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.quantity_received, 5)
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 5)
        self.assertEqual(
            StockMovement.objects.get(source_type='purchase', source_id=item.id).quantity_delta,
            2,
        )

    def test_purchase_order_is_created_calculated_and_approved(self):
        response = self.client.post('/api/spare-parts/purchase-orders/', {
            'order_number': 'PO-001',
            'supplier': self.supplier.id,
            'order_date': '2026-09-10',
            'expected_date': '2026-09-15',
            'items': [
                {'spare_part': self.spare.id, 'quantity': 4, 'unit_price': '10.00'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['total_amount'], '40.00')
        order_id = response.data['id']
        approve_response = self.client.post(f'/api/spare-parts/purchase-orders/{order_id}/approve/')
        self.assertEqual(approve_response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.get(pk=order_id).status, 'approved')

    def test_goods_receipt_updates_stock_and_invoice_status_incrementally(self):
        invoice = PurchaseInvoice.objects.create(
            invoice_number='INV-GR-001',
            supplier=self.supplier,
            invoice_date='2026-09-10',
            total_amount='50.00',
            payment_type='on_account',
        )
        item = PurchaseInvoiceItem.objects.create(
            invoice=invoice,
            spare_part=self.spare,
            quantity=5,
            unit_price='10.00',
            total='50.00',
            warehouse=self.warehouse,
        )
        response = self.client.post('/api/spare-parts/goods-receipts/', {
            'receipt_number': 'GR-001',
            'invoice': invoice.id,
            'received_date': '2026-09-10',
            'items': [{'invoice_item': item.id, 'warehouse': self.warehouse.id, 'quantity_received': 3, 'unit_cost': '10.00'}],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, 'partial')
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 3)
        backorder = PurchaseBackorder.objects.get(invoice_item=item)
        self.assertEqual(backorder.quantity_pending, 2)
        pending_response = self.client.get('/api/spare-parts/purchase-backorders/', {'status': 'pending'})
        self.assertEqual(pending_response.status_code, 200)
        pending_rows = pending_response.data.get('results', pending_response.data)
        self.assertEqual([row['id'] for row in pending_rows], [backorder.id])

        response = self.client.post('/api/spare-parts/goods-receipts/', {
            'receipt_number': 'GR-002',
            'invoice': invoice.id,
            'received_date': '2026-09-11',
            'items': [{'invoice_item': item.id, 'warehouse': self.warehouse.id, 'quantity_received': 2, 'unit_cost': '10.00'}],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, 'received')
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 5)
        backorder.refresh_from_db()
        self.assertEqual(backorder.status, 'fulfilled')
        self.assertEqual(backorder.quantity_pending, 0)
        self.assertEqual(StockMovement.objects.filter(source_type='goods_receipt').count(), 2)

    def test_goods_receipt_respects_already_received_invoice_quantity(self):
        invoice = PurchaseInvoice.objects.create(
            invoice_number='INV-GR-LEGACY',
            supplier=self.supplier,
            invoice_date='2026-09-10',
            total_amount='50.00',
            payment_type='on_account',
            status='partial',
        )
        item = PurchaseInvoiceItem.objects.create(
            invoice=invoice,
            spare_part=self.spare,
            quantity=5,
            quantity_received=4,
            unit_price='10.00',
            total='50.00',
            warehouse=self.warehouse,
        )

        response = self.client.post('/api/spare-parts/goods-receipts/', {
            'receipt_number': 'GR-LEGACY-001',
            'invoice': invoice.id,
            'received_date': '2026-09-10',
            'items': [{
                'invoice_item': item.id,
                'warehouse': self.warehouse.id,
                'quantity_received': 2,
                'unit_cost': '10.00',
            }],
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(WarehouseStock.objects.exists())
        self.assertFalse(StockMovement.objects.filter(source_type='goods_receipt').exists())

    def test_goods_receipt_rejects_duplicate_invoice_item_lines(self):
        invoice = PurchaseInvoice.objects.create(
            invoice_number='INV-GR-DUP',
            supplier=self.supplier,
            invoice_date='2026-09-10',
            total_amount='50.00',
            payment_type='on_account',
        )
        item = PurchaseInvoiceItem.objects.create(
            invoice=invoice,
            spare_part=self.spare,
            quantity=5,
            unit_price='10.00',
            total='50.00',
            warehouse=self.warehouse,
        )
        receipt_item = {
            'invoice_item': item.id,
            'warehouse': self.warehouse.id,
            'quantity_received': 3,
            'unit_cost': '10.00',
        }

        response = self.client.post('/api/spare-parts/goods-receipts/', {
            'receipt_number': 'GR-DUP-001',
            'invoice': invoice.id,
            'received_date': '2026-09-10',
            'items': [receipt_item, receipt_item],
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(WarehouseStock.objects.exists())
        self.assertFalse(StockMovement.objects.filter(source_type='goods_receipt').exists())

    def test_supplier_installment_payment_closes_installment(self):
        invoice = PurchaseInvoice.objects.create(
            invoice_number='INV-PAY-001',
            supplier=self.supplier,
            invoice_date='2026-09-10',
            total_amount='100.00',
            payment_type='installment',
        )
        installment = SupplierInstallment.objects.create(
            invoice=invoice,
            installment_number=1,
            due_date='2026-10-10',
            amount='100.00',
        )
        response = self.client.post('/api/spare-parts/supplier-payments/', {
            'supplier': self.supplier.id,
            'invoice': invoice.id,
            'installment': installment.id,
            'amount': '100.00',
            'payment_date': '2026-09-10',
            'payment_method': 'bank_transfer',
            'reference_number': 'TRX-001',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        installment.refresh_from_db()
        self.assertEqual(installment.status, 'paid')
        self.assertIsNotNone(installment.paid_at)

        overpayment = self.client.post('/api/spare-parts/supplier-payments/', {
            'supplier': self.supplier.id,
            'invoice': invoice.id,
            'installment': installment.id,
            'amount': '1.00',
            'payment_date': '2026-09-10',
            'payment_method': 'cash',
        }, format='json')
        self.assertEqual(overpayment.status_code, 400)

    def test_usage_decrements_stock_and_creates_movement(self):
        # ensure initial stock
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=10)

        # create a dummy maintenance record to attach usage
        from django.utils import timezone
        from apps.maintenance.models import Maintenance
        maint = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='test',
            start_date=timezone.now(),
            created_by=self.user
        )

        payload = {
            'maintenance': maint.id,
            'spare_part': self.spare.id,
            'quantity_used': 3,
            'warehouse': self.warehouse.id,
            'unit_cost': '10.00',
            'total_cost': '30.00'
        }

        resp = self.client.post('/api/spare-parts/maintenance-usage/', payload, format='json')
        self.assertEqual(resp.status_code, 201)

        ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(ws.quantity, 7)

        movements = StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare, source_type='usage')
        self.assertTrue(movements.exists())
        self.assertEqual(movements.first().quantity_delta, -3)

    def test_maintenance_parts_cost_updates_on_spare_part_usage(self):
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=10)

        from django.utils import timezone
        from apps.maintenance.models import Maintenance
        maint = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='test maintenance cost update',
            start_date=timezone.now(),
            created_by=self.user
        )

        payload = {
            'maintenance': maint.id,
            'spare_part': self.spare.id,
            'quantity_used': 4,
            'warehouse': self.warehouse.id,
            'unit_cost': '10.00',
            'total_cost': '40.00'
        }

        resp = self.client.post('/api/spare-parts/maintenance-usage/', payload, format='json')
        self.assertEqual(resp.status_code, 201)

        maint.refresh_from_db()
        self.assertEqual(maint.parts_cost, Decimal('40.00'))
        self.assertEqual(maint.total_cost, Decimal('40.00'))

        ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(ws.quantity, 6)

    def test_returned_part_to_stock_increases_inventory(self):
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=2)

        from django.utils import timezone
        from apps.maintenance.models import Maintenance
        maint = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='test returned part',
            start_date=timezone.now(),
            created_by=self.user
        )

        payload = {
            'maintenance': maint.id,
            'spare_part': self.spare.id,
            'quantity_used': 1,
            'warehouse': self.warehouse.id,
            'unit_cost': '10.00',
            'total_cost': '10.00',
            'movement_type': 'returned_to_stock',
            'destination_location': 'warehouse',
            'notes': 'تمت إعادة القطعة للمخزن',
            'invoice_number': 'INV-RET-001',
            'external_party': 'مركز خدمة',
        }

        resp = self.client.post('/api/spare-parts/maintenance-usage/', payload, format='json')
        self.assertEqual(resp.status_code, 201)

        ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(ws.quantity, 3)

        movement = StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare).order_by('-created_at').first()
        self.assertEqual(movement.quantity_delta, 1)
        self.assertEqual(movement.source_type, 'usage')
        maint.refresh_from_db()
        self.assertEqual(maint.parts_cost, Decimal('0.00'))

    def test_completed_maintenance_rejects_new_stock_usage(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance

        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=5)
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='closed maintenance',
            start_date=timezone.now(),
            status='completed',
            created_by=self.user,
        )
        response = self.client.post('/api/spare-parts/maintenance-usage/', {
            'maintenance': maintenance.id,
            'spare_part': self.spare.id,
            'warehouse': self.warehouse.id,
            'quantity_used': 1,
            'unit_cost': '10.00',
            'total_cost': '10.00',
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(MaintenanceSparePartUsage.objects.filter(maintenance=maintenance).exists())
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 5)

    def test_material_request_approval_and_issue_updates_stock_and_maintenance(self):
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=10)

        from django.utils import timezone
        from apps.maintenance.models import Maintenance, MaintenanceOrder
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='material request flow',
            start_date=timezone.now(),
            created_by=self.user,
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-TEST-001',
            title='إصلاح واختبار',
            created_by=self.user,
        )

        response = self.client.post('/api/spare-parts/material-requests/', {
            'maintenance_order': order.id,
            'warehouse': self.warehouse.id,
            'items': [
                {'spare_part': self.spare.id, 'quantity_requested': 3},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        request_id = response.data['id']

        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/submit/')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/approve/')
        self.assertEqual(response.status_code, 403)
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/approve/')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/issue/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'issued')

        stock = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        self.assertEqual(stock.quantity, 7)
        usage = MaintenanceSparePartUsage.objects.get(maintenance=maintenance)
        self.assertEqual(usage.quantity_used, 3)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.parts_cost, Decimal('30.00'))
        self.assertTrue(StockMovement.objects.filter(
            source_type='material_issue', source_id=request_id, quantity_delta=-3
        ).exists())

    def test_material_request_cannot_issue_after_maintenance_is_closed(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance, MaintenanceOrder
        from apps.spare_parts.models import MaterialRequest, MaterialRequestItem

        stock = WarehouseStock.objects.create(
            warehouse=self.warehouse,
            spare_part=self.spare,
            quantity=5,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='closed material request',
            start_date=timezone.now(),
            status='completed',
            created_by=self.user,
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-CLOSED-ISSUE',
            title='أمر مغلق',
            status='completed',
            created_by=self.user,
        )
        material_request = MaterialRequest.objects.create(
            maintenance_order=order,
            warehouse=self.warehouse,
            status='approved',
            requested_by=self.user,
        )
        MaterialRequestItem.objects.create(
            material_request=material_request,
            spare_part=self.spare,
            quantity_requested=2,
            unit_cost='10.00',
        )

        response = self.client.post(
            f'/api/spare-parts/material-requests/{material_request.id}/issue/'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(stock.__class__.objects.get(pk=stock.pk).quantity, 5)
        self.assertFalse(MaintenanceSparePartUsage.objects.filter(maintenance=maintenance).exists())
        self.assertFalse(StockMovement.objects.filter(source_type='material_issue').exists())

    def test_material_request_issue_rejects_insufficient_stock(self):
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=1)

        from django.utils import timezone
        from apps.maintenance.models import Maintenance, MaintenanceOrder
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='insufficient stock flow',
            start_date=timezone.now(),
            created_by=self.user,
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-TEST-002',
            title='صرف أكبر من الرصيد',
            created_by=self.user,
        )
        response = self.client.post('/api/spare-parts/material-requests/', {
            'maintenance_order': order.id,
            'warehouse': self.warehouse.id,
            'items': [{'spare_part': self.spare.id, 'quantity_requested': 2}],
        }, format='json')
        request_id = response.data['id']
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/submit/')
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/approve/')

        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/issue/')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['available_quantity'], 1)
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 1)

    def test_serialized_material_issue_installs_selected_unit_on_vehicle(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance, MaintenanceOrder

        category = SparePartCategory.objects.create(name='Engine Parts', code='ENG')
        self.spare.category = category
        self.spare.tracking_mode = 'serialized'
        self.spare.save(update_fields=['category', 'tracking_mode'])
        unit = SparePartUnit.objects.create(
            spare_part=self.spare,
            category=category,
            warehouse=self.warehouse,
        )
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=1)
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='serialized material issue',
            start_date=timezone.now(),
            created_by=self.user,
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-SERIAL-ISSUE',
            title='تركيب قطعة مسلسلة',
            created_by=self.user,
        )

        response = self.client.post('/api/spare-parts/material-requests/', {
            'maintenance_order': order.id,
            'warehouse': self.warehouse.id,
            'items': [{
                'spare_part': self.spare.id,
                'quantity_requested': 1,
                'part_units': [unit.id],
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        request_id = response.data['id']
        item_id = response.data['items'][0]['id']
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/submit/')
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/approve/')

        response = self.client.post(
            f'/api/spare-parts/material-requests/{request_id}/issue/',
            {'items': [{'id': item_id, 'part_units': [unit.id]}]},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        unit.refresh_from_db()
        self.assertEqual(unit.status, 'installed')
        self.assertEqual(unit.vehicle_id, self.vehicle.id)
        self.assertIsNone(unit.warehouse_id)
        usage = MaintenanceSparePartUsage.objects.get(maintenance=maintenance)
        self.assertEqual(list(usage.part_units.values_list('id', flat=True)), [unit.id])
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity,
            0,
        )

    def test_material_issue_requires_storekeeper_when_warehouse_has_no_responsible(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance, MaintenanceOrder

        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=2)
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='storekeeper authorization',
            start_date=timezone.now(),
            created_by=self.user,
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-STOREKEEPER-ISSUE',
            title='صرف بواسطة أمين المخزن',
            created_by=self.user,
        )
        self.user.role = 'manager'
        self.user.save(update_fields=['role'])
        response = self.client.post('/api/spare-parts/material-requests/', {
            'maintenance_order': order.id,
            'warehouse': self.warehouse.id,
            'items': [{'spare_part': self.spare.id, 'quantity_requested': 1}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        request_id = response.data['id']
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/submit/')
        self.client.post(f'/api/spare-parts/material-requests/{request_id}/approve/')

        self.user.role = 'staff'
        self.user.save(update_fields=['role'])
        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/issue/')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity,
            2,
        )

        self.warehouse.responsible_person = self.user
        self.warehouse.save(update_fields=['responsible_person'])
        response = self.client.post(f'/api/spare-parts/material-requests/{request_id}/issue/')
        self.assertEqual(response.status_code, 200, response.content.decode())

    def test_removed_part_can_be_scrapped_without_disappearing(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='scrap removed part',
            start_date=timezone.now(),
            created_by=self.user,
        )
        usage = MaintenanceSparePartUsage.objects.create(
            maintenance=maintenance,
            spare_part=self.spare,
            quantity_used=1,
            warehouse=self.warehouse,
            unit_cost='100.00',
            total_cost='100.00',
        )
        response = self.client.post('/api/spare-parts/removed-parts/', {
            'vehicle': self.vehicle.id,
            'maintenance': maintenance.id,
            'source_usage': usage.id,
            'spare_part': self.spare.id,
            'quantity': 1,
            'original_unit_cost': '100.00',
            'removal_reason': 'تلف كامل',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        removed_id = response.data['id']

        response = self.client.post(f'/api/spare-parts/removed-parts/{removed_id}/inspect/', {
            'outcome': 'scrapped',
            'inspection_notes': 'غير قابلة للإصلاح',
            'scrap_value': '15.00',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        removed = RemovedPart.objects.get(pk=removed_id)
        self.assertEqual(removed.status, 'scrapped')
        self.assertEqual(removed.scrap_value, Decimal('15.00'))
        scrap_inventory = self.client.get('/api/spare-parts/removed-parts/', {'status': 'scrapped'})
        scrap_items = scrap_inventory.data.get('results', scrap_inventory.data)
        self.assertEqual(len(scrap_items), 1)
        self.assertEqual(scrap_items[0]['id'], removed_id)
        self.assertEqual(scrap_items[0]['quantity'], 1)
        self.assertEqual(scrap_items[0]['scrap_value'], '15.00')

    def test_removed_part_reconditioning_returns_to_stock_with_movement(self):
        from django.utils import timezone
        from apps.maintenance.models import Maintenance
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=2)
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='recondition removed part',
            start_date=timezone.now(),
            created_by=self.user,
        )
        usage = MaintenanceSparePartUsage.objects.create(
            maintenance=maintenance,
            spare_part=self.spare,
            quantity_used=1,
            warehouse=self.warehouse,
            unit_cost='100.00',
            total_cost='100.00',
        )
        response = self.client.post('/api/spare-parts/removed-parts/', {
            'vehicle': self.vehicle.id,
            'maintenance': maintenance.id,
            'source_usage': usage.id,
            'spare_part': self.spare.id,
            'quantity': 1,
            'removal_reason': 'قابلة للإصلاح',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        removed_id = response.data['id']
        self.client.post(f'/api/spare-parts/removed-parts/{removed_id}/inspect/', {
            'outcome': 'reconditioning',
            'inspection_notes': 'تحتاج تغيير جلدة',
        }, format='json')
        response = self.client.post(f'/api/spare-parts/removed-parts/{removed_id}/recondition/', {
            'repair_cost': '20.00',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/spare-parts/removed-parts/{removed_id}/return_to_stock/', {
            'warehouse': self.warehouse.id,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'returned_to_stock')
        self.assertEqual(WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare).quantity, 3)
        self.assertTrue(StockMovement.objects.filter(
            source_type='removed_return', source_id=removed_id, quantity_delta=1
        ).exists())
