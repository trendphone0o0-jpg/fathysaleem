from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.settings.models import OilTopUp, OilType
from .models import (
    AnnualInspection, GarageTool, Maintenance, MaintenanceExecution, MaintenanceOrder, MaintenanceReport,
    MaintenanceRequest, MaintenanceTask, OilChange,
    MonthlyInspectionPlan, MonthlyVehicleInspection, MONTHLY_INSPECTION_CHECKLIST,
)


class OilChangeKilometerAlertTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='oil-alert-test', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.branch = Branch.objects.create(name='Oil Alert Branch', code='OAB')
        self.vehicle = Vehicle.objects.create(
            plate_number='OIL-100',
            make='Test',
            model='Truck',
            year=2024,
            branch=self.branch,
        )
        self.oil_type = OilType.objects.create(
            name='زيت اختبار',
            min_required_liters=Decimal('6.00'),
            warning_threshold_liters=Decimal('3.00'),
            consumption_rate_per_1000_km=Decimal('0.50'),
            change_interval_km=10000,
        )

    def create_oil_change(self, odometer, change_date):
        return OilChange.objects.create(
            vehicle=self.vehicle,
            oil_type=self.oil_type,
            change_date=change_date,
            odometer_at_change=odometer,
            next_change_at_km=-1,
            cost='100.00',
            performed_by='اختبار',
        )

    def test_oil_change_due_odometer_is_computed_from_interval(self):
        response = self.client.post('/api/maintenance/oil-changes/', {
            'vehicle': self.vehicle.id,
            'oil_type': self.oil_type.id,
            'change_date': timezone.now().isoformat(),
            'odometer_at_change': 125000,
            'next_change_at_km': 1,
            'cost': '100.00',
            'performed_by': 'مركز الصيانة',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(response.data['next_change_at_km'], 135000)

    def test_upcoming_alert_uses_latest_oil_change_and_500_km_boundary(self):
        old_date = timezone.now() - timedelta(days=30)
        self.create_oil_change(10000, old_date)
        latest_change = self.create_oil_change(30000, timezone.now())
        self.assertEqual(latest_change.next_change_at_km, 40000)

        self.vehicle.current_mileage = 35000
        self.vehicle.save(update_fields=['current_mileage'])
        response = self.client.get('/api/maintenance/upcoming-oil-changes/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

        self.vehicle.current_mileage = 39500
        self.vehicle.save(update_fields=['current_mileage'])
        response = self.client.get('/api/maintenance/upcoming-oil-changes/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['next_change_at'], 40000)
        self.assertEqual(response.data[0]['km_until_change'], 500)

    def test_dashboard_marks_due_oil_change_urgent(self):
        self.create_oil_change(30000, timezone.now())
        self.vehicle.current_mileage = 40000
        self.vehicle.save(update_fields=['current_mileage'])

        response = self.client.get('/api/maintenance/dashboard/')

        self.assertEqual(response.status_code, 200)
        health = response.data['health_summary']['vehicles_needing_attention']
        vehicle_alert = next(item for item in health if item['vehicle_id'] == self.vehicle.id)
        self.assertEqual(vehicle_alert['status'], 'urgent')
        self.assertEqual(vehicle_alert['km_until_change'], 0)

    def test_oil_consumption_compares_recorded_topups_with_expected_rate(self):
        first_date = timezone.now() - timedelta(days=60)
        second_date = timezone.now()
        self.create_oil_change(10000, first_date)
        self.create_oil_change(20000, second_date)
        OilTopUp.objects.create(
            vehicle=self.vehicle,
            oil_type=self.oil_type,
            refill_date=first_date + timedelta(days=30),
            odometer_at_refill=15000,
            liters=Decimal('3.00'),
            cost=Decimal('100.00'),
        )

        response = self.client.get('/api/maintenance/oil-consumption/', {
            'vehicle': self.vehicle.id,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['distance_km'], 10000)
        self.assertEqual(response.data[0]['recorded_top_up_liters'], Decimal('3.00'))
        self.assertEqual(response.data[0]['expected_consumption_liters'], Decimal('5.00'))
        self.assertEqual(response.data[0]['variance_liters'], Decimal('-2.00'))


class MaintenanceERDTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='maintenance-erd', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        branch = Branch.objects.create(name='Maintenance ERD', code='MERD')
        self.vehicle = Vehicle.objects.create(
            plate_number='MERD-1', make='Test', model='Truck', year=2024, branch=branch,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='إصلاح اختبار',
            start_date='2026-09-10T10:00:00Z',
            created_by=self.user,
        )
        self.order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-MERD-001',
            title='أمر إصلاح',
            created_by=self.user,
        )

    def test_inspection_task_and_execution_workflow(self):
        inspection_response = self.client.post('/api/maintenance/inspections/', {
            'inspection_number': 'INSP-MERD-001',
            'vehicle': self.vehicle.id,
            'inspection_type': 'annual',
            'inspection_date': date.today().isoformat(),
            'expiry_date': '2027-09-10',
            'odometer': 100000,
            'result': 'failed',
            'inspection_center': 'مركز الفحص',
            'notes': 'تحتاج إصلاح فرامل',
        }, format='json')
        self.assertEqual(inspection_response.status_code, 201)
        self.assertEqual(AnnualInspection.objects.get().inspector_id, self.user.id)

        task_response = self.client.post('/api/maintenance/tasks/', {
            'maintenance_order': self.order.id,
            'description': 'تغيير تيل الفرامل',
            'labor_cost': '250.00',
        }, format='json')
        self.assertEqual(task_response.status_code, 201)
        self.assertEqual(MaintenanceTask.objects.get().maintenance_order_id, self.order.id)

        invalid_execution = self.client.post('/api/maintenance/executions/', {
            'maintenance_order': self.order.id,
            'execution_type': 'external_service_center',
            'start_date': '2026-09-10T11:00:00Z',
        }, format='json')
        self.assertEqual(invalid_execution.status_code, 400)

        execution_response = self.client.post('/api/maintenance/executions/', {
            'maintenance_order': self.order.id,
            'execution_type': 'internal_workshop',
            'start_date': '2026-09-10T11:00:00Z',
            'cost': '250.00',
        }, format='json')
        self.assertEqual(execution_response.status_code, 201)
        execution = MaintenanceExecution.objects.get()
        self.assertEqual(execution.created_by_id, self.user.id)

    def test_creating_maintenance_also_creates_an_order(self):
        response = self.client.post('/api/maintenance/maintenance/', {
            'vehicle': self.vehicle.id,
            'type': 'repair',
            'description': 'إصلاح عطل',
            'start_date': timezone.now().isoformat(),
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        order = MaintenanceOrder.objects.get(maintenance_id=response.data['id'])
        self.assertEqual(order.vehicle_id, self.vehicle.id)
        self.assertEqual(order.status, 'in_progress')


    def test_finish_maintenance_creates_report_and_marks_completed(self):
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='إصلاح كسر فرامل',
            start_date='2026-09-10T10:00:00Z',
            status='in_progress',
            created_by=self.user,
            parts_cost='200.00',
            labor_cost='150.00',
            other_cost='50.00',
            total_cost='400.00',
        )
        order = MaintenanceOrder.objects.create(
            vehicle=self.vehicle,
            maintenance=maintenance,
            order_number='MO-FINISH-001',
            title='تسوية إصلاح',
            status='in_progress',
            created_by=self.user,
        )
        maintenance_request = MaintenanceRequest.objects.create(
            vehicle=self.vehicle,
            issue_summary='طلب صيانة مرتبط',
            reported_by=self.user,
            status='in_progress',
            maintenance=maintenance,
        )

        response = self.client.post(f'/api/maintenance/maintenance/{maintenance.id}/finish/', {
            'performed_by': 'مركز الخدمة',
            'service_location': 'service_center',
            'results_summary': 'تم إصلاح فرامل السيارة بنجاح',
            'parts_replaced': 'فرامل أمامية',
            'defects_fixed': 'انقطاع في نظام الفرامل',
            'notes': 'تم إنهاء الصيانة بنجاح',
            'cost_responsibility': 'garage',
        }, format='json')

        self.assertEqual(response.status_code, 200)
        maintenance.refresh_from_db()
        self.vehicle.refresh_from_db()
        self.assertEqual(maintenance.status, 'completed')
        self.assertEqual(self.vehicle.status, 'in_garage')
        self.assertIsNotNone(maintenance.actual_end_date)
        self.assertTrue(response.data['report']['is_completed'])
        self.assertEqual(response.data['report']['performed_by'], 'مركز الخدمة')
        self.assertEqual(response.data['maintenance']['status'], 'completed')
        order.refresh_from_db()
        self.assertEqual(order.status, 'completed')
        maintenance_request.refresh_from_db()
        self.assertEqual(maintenance_request.status, 'completed')

        duplicate_finish = self.client.post(f'/api/maintenance/maintenance/{maintenance.id}/finish/', {
            'performed_by': 'مركز الخدمة',
            'service_location': 'service_center',
            'results_summary': 'محاولة إنهاء مكررة',
        }, format='json')
        self.assertEqual(duplicate_finish.status_code, 400)

    def test_start_maintenance_synchronizes_vehicle_order_and_request(self):
        maintenance_request = MaintenanceRequest.objects.create(
            vehicle=self.vehicle,
            issue_summary='طلب بدء صيانة',
            reported_by=self.user,
            status='approved',
            maintenance=Maintenance.objects.get(pk=self.order.maintenance_id),
        )
        close_order_early = self.client.patch(
            f'/api/maintenance/orders/{self.order.id}/',
            {'status': 'completed'},
            format='json',
        )
        self.assertEqual(close_order_early.status_code, 400)
        complete_request_early = self.client.patch(
            f'/api/maintenance/requests/{maintenance_request.id}/',
            {'status': 'completed'},
            format='json',
        )
        self.assertEqual(complete_request_early.status_code, 400)

        response = self.client.post(
            f'/api/maintenance/maintenance/{self.order.maintenance_id}/start/'
        )

        self.assertEqual(response.status_code, 200)
        maintenance = Maintenance.objects.get(pk=self.order.maintenance_id)
        self.assertEqual(maintenance.status, 'in_progress')
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.status, 'maintenance')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'in_progress')
        maintenance_request.refresh_from_db()
        self.assertEqual(maintenance_request.status, 'in_progress')

    def test_vehicle_can_have_parallel_maintenance_and_oil_cost_is_reported(self):
        oil_type = OilType.objects.create(
            name='زيت العمل',
            min_required_liters=Decimal('6.00'),
            warning_threshold_liters=Decimal('3.00'),
            change_interval_km=10000,
        )
        oil_response = self.client.post('/api/maintenance/maintenance/', {
            'vehicle': self.vehicle.id,
            'type': 'oil_change',
            'oil_type': oil_type.id,
            'odometer_at_change': 125000,
            'description': 'تغيير زيت دوري',
            'start_date': timezone.now().isoformat(),
            'other_cost': '275.00',
        }, format='json')
        self.assertEqual(oil_response.status_code, 201, oil_response.content.decode())

        repair_response = self.client.post('/api/maintenance/maintenance/', {
            'vehicle': self.vehicle.id,
            'type': 'repair',
            'description': 'إصلاح مستقل بالتزامن مع تغيير الزيت',
            'start_date': timezone.now().isoformat(),
        }, format='json')
        self.assertEqual(repair_response.status_code, 201, repair_response.content.decode())
        self.assertEqual(
            Maintenance.objects.filter(vehicle=self.vehicle, status='in_progress').count(),
            2,
        )

        oil_maintenance_id = oil_response.data['id']
        finish_response = self.client.post(
            f'/api/maintenance/maintenance/{oil_maintenance_id}/finish/',
            {
                'performed_by': 'فني الجراج',
                'oil_liters': '8.00',
                'service_location': 'internal',
                'results_summary': 'تم تغيير الزيت الدوري',
            },
            format='json',
        )
        self.assertEqual(finish_response.status_code, 200, finish_response.content.decode())

        oil_change = OilChange.objects.get(maintenance_id=oil_maintenance_id)
        self.assertEqual(oil_change.vehicle_id, self.vehicle.id)
        self.assertEqual(oil_change.oil_type_id, oil_type.id)
        self.assertEqual(oil_change.odometer_at_change, 125000)
        self.assertEqual(oil_change.liters, Decimal('8.00'))
        self.assertEqual(oil_change.cost, Decimal('275.00'))

        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.status, 'maintenance')
        report = MaintenanceReport.objects.get(maintenance_id=oil_maintenance_id)
        self.assertEqual(report.total_cost, Decimal('275.00'))

        statistics_response = self.client.get('/api/maintenance/reports/statistics/')
        self.assertEqual(statistics_response.status_code, 200)
        self.assertEqual(statistics_response.data['total_cost'], Decimal('275.00'))

    def test_cancel_maintenance_closes_linked_work_and_returns_vehicle(self):
        from apps.spare_parts.models import MaterialRequest, Warehouse

        maintenance = Maintenance.objects.get(pk=self.order.maintenance_id)
        maintenance.status = 'in_progress'
        maintenance.save(update_fields=['status'])
        self.vehicle.status = 'maintenance'
        self.vehicle.save(update_fields=['status'])
        self.order.status = 'in_progress'
        self.order.save(update_fields=['status'])
        maintenance_request = MaintenanceRequest.objects.create(
            vehicle=self.vehicle,
            issue_summary='طلب إلغاء صيانة',
            reported_by=self.user,
            status='in_progress',
            maintenance=maintenance,
        )
        warehouse = Warehouse.objects.create(
            name='Maintenance test warehouse',
            branch=self.vehicle.branch,
        )
        material_request = MaterialRequest.objects.create(
            maintenance_order=self.order,
            warehouse=warehouse,
            requested_by=self.user,
            status='approved',
        )

        response = self.client.post(
            f'/api/maintenance/maintenance/{maintenance.id}/cancel/'
        )

        self.assertEqual(response.status_code, 200)
        maintenance.refresh_from_db()
        self.assertEqual(maintenance.status, 'cancelled')
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.status, 'in_garage')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'cancelled')
        maintenance_request.refresh_from_db()
        self.assertEqual(maintenance_request.status, 'cancelled')
        material_request.refresh_from_db()
        self.assertEqual(material_request.status, 'cancelled')

    def test_cancel_maintenance_reverses_serialized_part_usage(self):
        from apps.spare_parts.models import (
            SparePartCategory, SparePart, Warehouse, WarehouseStock,
            SparePartUnit, MaintenanceSparePartUsage,
        )
        from apps.spare_parts.services import create_maintenance_usage

        category = SparePartCategory.objects.create(name='Brake', code='BRK')
        spare_part = SparePart.objects.create(
            code='BRK-1', name='Brake Pad', category=category,
            unit='piece', unit_price=Decimal('100.00'),
            tracking_mode='serialized',
        )
        warehouse = Warehouse.objects.create(
            name='Cancellation Warehouse', branch=self.vehicle.branch,
            warehouse_type='new_parts',
        )
        stock = WarehouseStock.objects.create(
            warehouse=warehouse, spare_part=spare_part, quantity=1,
        )
        unit = SparePartUnit.objects.create(
            spare_part=spare_part,
            category=category,
            warehouse=warehouse,
            status='available',
            serial_number='CANCEL-UNIT-001',
            barcode='CANCEL-UNIT-001',
        )

        maintenance = Maintenance.objects.get(pk=self.order.maintenance_id)
        maintenance.status = 'in_progress'
        maintenance.save(update_fields=['status'])
        usage = create_maintenance_usage({
            'maintenance': maintenance,
            'spare_part': spare_part,
            'quantity_used': 1,
            'warehouse': warehouse,
            'unit_cost': Decimal('100.00'),
            'total_cost': Decimal('100.00'),
            'destination_location': 'vehicle',
            'selected_units': [unit],
        }, self.user)

        unit.refresh_from_db()
        stock.refresh_from_db()
        self.assertEqual(unit.status, 'installed')
        self.assertEqual(stock.quantity, 0)

        response = self.client.post(f'/api/maintenance/maintenance/{maintenance.id}/cancel/')
        self.assertEqual(response.status_code, 200, response.content.decode())

        unit.refresh_from_db()
        stock.refresh_from_db()
        self.assertEqual(unit.status, 'available')
        self.assertEqual(unit.vehicle, None)
        self.assertEqual(unit.warehouse, warehouse)
        self.assertEqual(stock.quantity, 1)
        self.assertFalse(MaintenanceSparePartUsage.objects.filter(pk=usage.pk).exists())

    def test_maintenance_order_creation_and_approval_capture_users(self):
        response = self.client.post('/api/maintenance/orders/', {
            'vehicle': self.vehicle.id,
            'order_number': 'MO-API-APPROVAL',
            'title': 'اعتماد أمر صيانة',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        order_id = response.data['id']
        order = MaintenanceOrder.objects.get(pk=order_id)
        self.assertEqual(order.created_by_id, self.user.id)

        approved = self.client.patch(
            f'/api/maintenance/orders/{order_id}/',
            {'status': 'approved'},
            format='json',
        )
        self.assertEqual(approved.status_code, 200, approved.content.decode())
        order.refresh_from_db()
        self.assertEqual(order.approved_by_id, self.user.id)

    def test_maintenance_with_stock_usage_cannot_be_deleted(self):
        from apps.spare_parts.models import MaintenanceSparePartUsage, SparePart, Warehouse, WarehouseStock
        from apps.spare_parts.models import StockMovement

        warehouse = Warehouse.objects.create(name='Protected warehouse', branch=self.vehicle.branch)
        spare_part = SparePart.objects.create(code='SP-MAINT-DELETE', name='Part')
        stock = WarehouseStock.objects.create(
            warehouse=warehouse,
            spare_part=spare_part,
            quantity=3,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='maintenance with inventory',
            start_date='2026-09-10T10:00:00Z',
            status='in_progress',
            created_by=self.user,
        )
        usage_response = self.client.post('/api/spare-parts/maintenance-usage/', {
            'maintenance': maintenance.id,
            'spare_part': spare_part.id,
            'warehouse': warehouse.id,
            'quantity_used': 1,
            'unit_cost': '10.00',
            'total_cost': '10.00',
        }, format='json')
        self.assertEqual(usage_response.status_code, 201, usage_response.content.decode())

        response = self.client.delete(f'/api/maintenance/maintenance/{maintenance.id}/')

        self.assertEqual(response.status_code, 400)
        self.assertTrue(Maintenance.objects.filter(pk=maintenance.id).exists())
        self.assertTrue(MaintenanceSparePartUsage.objects.filter(pk=usage_response.data['id']).exists())
        self.assertTrue(StockMovement.objects.filter(
            source_type='usage', source_id=usage_response.data['id']
        ).exists())
        self.assertEqual(WarehouseStock.objects.get(pk=stock.pk).quantity, 2)


class MonthlyVehicleInspectionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='monthly-inspector', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.branch = Branch.objects.create(name='Monthly Inspection', code='MINSP')
        self.vehicle = Vehicle.objects.create(
            plate_number='MINSP-1',
            make='Test',
            model='Truck',
            year=2024,
            branch=self.branch,
        )
        self.plan = MonthlyInspectionPlan.objects.get(vehicle=self.vehicle)
        self.plan.next_due_date = date.today()
        self.plan.save(update_fields=['next_due_date', 'updated_at'])

    def test_vehicle_gets_default_monthly_plan_and_due_alert(self):
        plans_response = self.client.get('/api/maintenance/monthly-inspection-plans/')
        self.assertEqual(plans_response.status_code, 200)
        self.assertEqual(len(plans_response.data['results']), 1)
        self.assertEqual(
            plans_response.data['results'][0]['checklist'],
            [{'key': key, 'label': label} for key, label in MONTHLY_INSPECTION_CHECKLIST],
        )

        from apps.maintenance.services import sync_monthly_inspection_alerts
        from apps.alerts.models import Alert
        self.assertEqual(sync_monthly_inspection_alerts(), 1)
        self.assertTrue(Alert.objects.filter(
            alert_type='monthly_inspection_due',
            vehicle=self.vehicle,
            status='active',
        ).exists())
        alerts_response = self.client.get('/api/alerts/alerts/active/')
        self.assertEqual(alerts_response.status_code, 200)
        self.assertTrue(any(
            alert['alert_type'] == 'monthly_inspection_due'
            and alert['vehicle'] == self.vehicle.id
            for alert in alerts_response.data
        ))

    def test_selected_checklist_is_enforced_and_completion_sets_next_due(self):
        self.plan.selection_mode = 'selected'
        self.plan.selected_items = ['brakes', 'tires']
        self.plan.save()

        missing_result = self.client.post('/api/maintenance/monthly-inspections/', {
            'plan_id': self.plan.id,
            'results': [{'item': 'brakes', 'result': 'passed'}],
        }, format='json')
        self.assertEqual(missing_result.status_code, 400)
        self.assertIn('results', missing_result.data)

        response = self.client.post('/api/maintenance/monthly-inspections/', {
            'plan_id': self.plan.id,
            'results': [
                {'item': 'brakes', 'result': 'needs_attention'},
                {'item': 'tires', 'result': 'passed'},
            ],
            'notes': 'فحص شهري',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        inspection = MonthlyVehicleInspection.objects.get(plan=self.plan)
        self.assertEqual(inspection.inspector_id, self.user.id)
        self.assertEqual({item['item'] for item in inspection.results}, {'brakes', 'tires'})
        self.plan.refresh_from_db()
        self.assertGreater(self.plan.next_due_date, date.today())

        from apps.alerts.models import Alert
        self.assertFalse(Alert.objects.filter(
            alert_type='monthly_inspection_due',
            related_id=self.plan.pk,
            status__in=['active', 'acknowledged'],
        ).exists())


class GarageToolInventoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='garage-tool-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.branch = Branch.objects.create(name='Tool Garage', code='TGR')

    def test_garage_tools_are_managed_by_branch_with_low_stock_state(self):
        response = self.client.post('/api/maintenance/garage-tools/', {
            'branch': self.branch.id,
            'name': 'مفتاح عجل',
            'category': 'أدوات يدوية',
            'quantity': 2,
            'min_stock_level': 3,
            'unit': 'قطعة',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertTrue(response.data['is_low_stock'])
        tool = GarageTool.objects.get(pk=response.data['id'])
        self.assertEqual(tool.branch_id, self.branch.id)
        self.assertEqual(tool.quantity, 2)

        response = self.client.patch(
            f'/api/maintenance/garage-tools/{tool.id}/',
            {'quantity': 5},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertFalse(response.data['is_low_stock'])
