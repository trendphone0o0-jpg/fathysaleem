import threading
from django.test import TransactionTestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from apps.branches.models import Branch
from apps.spare_parts.models import WarehouseStock, StockMovement, Supplier, Warehouse, SparePart
from django.utils import timezone


class ConcurrentUsageTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='concurrent', password='pass')
        # create minimal data
        self.branch = Branch.objects.create(name='B', code='B1')
        self.warehouse = Warehouse.objects.create(name='W', branch=self.branch)
        self.supplier = Supplier.objects.create(name='S', contact_person='P', phone='1', address='a')
        self.spare = SparePart.objects.create(code='C1', name='Part', unit_price=5.0, supplier=self.supplier)
        WarehouseStock.objects.create(warehouse=self.warehouse, spare_part=self.spare, quantity=5)

        # create maintenance record
        from apps.vehicles.models import Vehicle
        from apps.maintenance.models import Maintenance
        self.vehicle = Vehicle.objects.create(plate_number='X1', make='M', model='o', year=2021, branch=self.branch)
        self.maint = Maintenance.objects.create(vehicle=self.vehicle, type='repair', description='d', start_date=timezone.now(), created_by=self.user)

    def _post_usage(self, results, idx, qty, barrier):
        try:
            client = APIClient()
            client.force_authenticate(self.user)
            payload = {
                'maintenance': self.maint.id,
                'spare_part': self.spare.id,
                'quantity_used': qty,
                'warehouse': self.warehouse.id,
                'unit_cost': '5.00',
                'total_cost': str(qty * 5.0)
            }
            barrier.wait()
            r = client.post('/api/spare-parts/maintenance-usage/', payload, format='json')
            results[idx] = r
        except Exception as e:
            # Store exception for assertion handling in the test
            results[idx] = e

    def test_two_simultaneous_usages_do_not_overconsume(self):
        # Two threads each try to consume 3 units from stock=5
        barrier = threading.Barrier(2)
        results = [None, None]
        t1 = threading.Thread(target=self._post_usage, args=(results, 0, 3, barrier))
        t2 = threading.Thread(target=self._post_usage, args=(results, 1, 3, barrier))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # If threads raised DB lock errors (SQLite), treat as acceptable here
        exceptions = [r for r in results if isinstance(r, Exception)]
        if exceptions:
            # ensure no negative stock and at most one usage movement recorded
            ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
            self.assertGreaterEqual(ws.quantity, 0)
            usage_movements = StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare, source_type='usage')
            self.assertLessEqual(usage_movements.count(), 1)
            return

        statuses = [r.status_code for r in results]
        # Expect one success (201) and one failure (400)
        self.assertIn(201, statuses)
        self.assertIn(400, statuses)

        ws = WarehouseStock.objects.get(warehouse=self.warehouse, spare_part=self.spare)
        # final quantity should be 2 (5 - 3)
        self.assertEqual(ws.quantity, 2)

        usage_movements = StockMovement.objects.filter(warehouse=self.warehouse, spare_part=self.spare, source_type='usage')
        # only one usage movement of -3 should exist
        self.assertEqual(usage_movements.count(), 1)
        self.assertEqual(usage_movements.first().quantity_delta, -3)
