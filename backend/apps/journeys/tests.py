from decimal import Decimal
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIRequestFactory
from apps.authentication.models import DriverProfile, DriverAccounting
from apps.settings.models import SystemSettings
from apps.branches.models import Branch
from apps.authentication.models import BranchManagerProfile
from apps.vehicles.models import Vehicle, Trailer
from apps.companies.models import Company, Route
from apps.journeys.models import Journey
from apps.journeys.models import FuelStation, FuelTransaction
from apps.spare_parts.models import WarehouseStock, Supplier, Warehouse, SparePart, StockMovement
from apps.reports.models import Notification

try:
    from apps.maintenance.models import Maintenance
except ImportError:
    Maintenance = None


class ClosedJourneyMileageGuardTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='closed-journey-test', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_end_journey_does_not_reapply_mileage_to_closed_journey(self):
        journey = SimpleNamespace(
            status='broken',
            vehicle=SimpleNamespace(current_mileage=1120),
        )
        with patch('apps.journeys.views.Journey.objects.get', return_value=journey):
            response = self.client.post(
                '/api/journeys/1/end/',
                {
                    'driver_status': 'available',
                    'vehicle_status': 'in_garage',
                    'close_date': timezone.localdate().isoformat(),
                    'final_expenses': '0.00',
                },
                format='json',
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(journey.vehicle.current_mileage, 1120)


class JourneyAssignmentTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(username='staff', password='staff', role='staff')
        self.client = APIClient()
        self.client.force_authenticate(self.staff)

        self.driver = User.objects.create_user(username='driver1', password='pass', role='driver')
        DriverProfile.objects.create(
            user=self.driver,
            license_number='DL-1001',
            license_expiry=timezone.now().date(),
            hire_date=timezone.now().date(),
            status='available',
            base_salary=1000,
        )

        self.assistant = User.objects.create_user(username='assistant1', password='pass', role='driver')
        DriverProfile.objects.create(
            user=self.assistant,
            license_number='DL-1002',
            license_expiry=timezone.now().date(),
            hire_date=timezone.now().date(),
            status='available',
            base_salary=900,
        )

        self.branch = Branch.objects.create(name='Main Branch', code='MB')
        self.manager = User.objects.create_user(username='manager1', password='pass', role='manager')
        BranchManagerProfile.objects.create(user=self.manager, managed_branch=self.branch)
        self.vehicle = Vehicle.objects.create(
            plate_number='V001',
            make='Make',
            model='Model',
            year=2020,
            status='ready',
            branch=self.branch,
        )
        self.trailer = Trailer.objects.create(
            plate_number='1001',
            trailer_type='flatbed',
            manufacture_year=2020,
            status='available',
            branch=self.branch,
        )
        self.company = Company.objects.create(
            name='Test Company',
            contact_person='Owner',
            phone='01234567890',
            address='Test Address',
        )
        self.route = Route.objects.create(
            company=self.company,
            from_location='Cairo',
            to_location='Giza',
            distance_km=120,
            fixed_salary=500,
            nollon=50,
        )
        self.creator = User.objects.create_user(username='creator', password='pass', role='staff')
        self.journey = Journey.objects.create(
            journey_number='J001-2026',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            status='on_way',
            created_by=self.creator,
        )

    def record_all_leg_expenses(self):
        from apps.journeys.models import Leg

        legs = list(self.journey.legs.all())
        if not legs:
            legs = [Leg.objects.create(
                journey=self.journey,
                sequence_number=1,
                leg_date=timezone.localdate(),
                from_location='القاهرة',
                to_location='الجيزة',
                trip_type='private',
                distance_km=0,
                salary=Decimal('0.00'),
                branch=self.branch,
            )]

        for leg in legs:
            response = self.client.post(
                f'/api/journeys/{self.journey.id}/legs/{leg.id}/expenses/',
                {'amount': str(leg.expenses)},
                format='json',
            )
            self.assertEqual(response.status_code, 200, response.content.decode())

    def test_assign_and_unassign_resources(self):
        url = f'/api/journeys/{self.journey.id}/assign/'
        payload = {
            'driver': self.driver.id,
            'assistant_driver': self.assistant.id,
            'trailer': self.trailer.id,
        }

        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.journey.refresh_from_db()
        self.assistant.refresh_from_db()
        self.trailer.refresh_from_db()

        self.assertEqual(response.data['assistant_driver'], self.assistant.id)
        self.assertEqual(response.data['trailer'], self.trailer.id)
        self.assertEqual(self.trailer.status, 'in_journey')

        # Unassign trailer and assistant driver
        response = self.client.post(url, {'assistant_driver': None, 'trailer': None}, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.journey.refresh_from_db()
        self.assistant.refresh_from_db()
        self.trailer.refresh_from_db()

        self.assertIsNone(response.data['assistant_driver'])
        self.assertIsNone(response.data['trailer'])
        self.assertEqual(self.assistant.driver_profile.status, 'available')
        self.assertEqual(self.trailer.status, 'available')

    def test_private_leg_saves_optional_cargo_and_loading_location(self):
        url = f'/api/journeys/{self.journey.id}/legs/'
        payload = {
            'branch': self.branch.id,
            'trip_type': 'private',
            'from_location': 'القاهرة',
            'to_location': 'الإسكندرية',
            'distance_km': 220,
            'salary': '800.00',
            'cargo_type': 'pallet',
            'loading_location': 'مخزن القاهرة',
        }

        response = self.client.post(url, payload, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(response.data['cargo_type'], 'pallet')
        self.assertEqual(response.data['loading_location'], 'مخزن القاهرة')

        legacy_response = self.client.post(
            url,
            {key: value for key, value in payload.items() if key not in ('cargo_type', 'loading_location')},
            format='json',
        )
        self.assertEqual(legacy_response.status_code, 201, legacy_response.content.decode())
        self.assertEqual(legacy_response.data['cargo_type'], '')
        self.assertEqual(legacy_response.data['loading_location'], '')

    def test_leg_custody_debits_selected_branch_and_tracks_updates_and_deletion(self):
        from apps.journeys.models import Leg

        self.branch.total_custody = Decimal('500.00')
        self.branch.save(update_fields=['total_custody'])
        other_branch = Branch.objects.create(
            name='Other Branch',
            code='OB',
            total_custody=Decimal('300.00'),
        )
        url = f'/api/journeys/{self.journey.id}/legs/'
        payload = {
            'branch': other_branch.id,
            'trip_type': 'private',
            'from_location': 'القاهرة',
            'to_location': 'الجيزة',
            'distance_km': 20,
            'salary': '250.00',
            'advance_amount': '100.00',
        }

        create_response = self.client.post(url, payload, format='json')

        self.assertEqual(create_response.status_code, 201, create_response.content.decode())
        leg = Leg.objects.get(pk=create_response.data['id'])
        other_branch.refresh_from_db()
        self.branch.refresh_from_db()
        self.assertEqual(other_branch.remaining_custody, 200.0)
        self.assertEqual(self.branch.remaining_custody, 500.0)

        update_response = self.client.patch(
            f'/api/journeys/legs/{leg.id}/',
            {'advance_amount': '150.00'},
            format='json',
        )
        self.assertEqual(update_response.status_code, 200, update_response.content.decode())
        other_branch.refresh_from_db()
        self.assertEqual(other_branch.remaining_custody, 150.0)

        move_response = self.client.patch(
            f'/api/journeys/legs/{leg.id}/',
            {'branch': self.branch.id, 'advance_amount': '100.00'},
            format='json',
        )
        self.assertEqual(move_response.status_code, 200, move_response.content.decode())
        other_branch.refresh_from_db()
        self.branch.refresh_from_db()
        self.assertEqual(other_branch.remaining_custody, 300.0)
        self.assertEqual(self.branch.remaining_custody, 400.0)

        delete_response = self.client.delete(f'/api/journeys/legs/{leg.id}/')
        self.assertEqual(delete_response.status_code, 204)
        self.branch.refresh_from_db()
        self.assertEqual(self.branch.remaining_custody, 500.0)

    def test_journey_advance_debits_selected_branch_when_created(self):
        self.branch.total_custody = Decimal('500.00')
        self.branch.save(update_fields=['total_custody'])
        other_branch = Branch.objects.create(
            name='Advance Branch',
            code='AB',
            total_custody=Decimal('300.00'),
        )

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/advances/',
            {
                'amount': '125.00',
                'reason': 'سلفة تشغيل',
                'branch': other_branch.id,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(response.data['branch'], other_branch.id)
        other_branch.refresh_from_db()
        self.branch.refresh_from_db()
        self.assertEqual(other_branch.remaining_custody, 175.0)
        self.assertEqual(self.branch.remaining_custody, 500.0)

    def test_end_journey_creates_maintenance(self):
        from apps.journeys.views import _create_custody_settlement_artifacts
        from apps.reports.models import AuditLog, EntityDocument, EntityTimelineEvent

        url = f'/api/journeys/{self.journey.id}/end/'
        payload = {
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'close_date': timezone.localdate().isoformat(),
            'maintenance_notes': 'Engine issue after run',
            'defect_type': 'engine',
        }

        self.record_all_leg_expenses()
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        self.journey.refresh_from_db()
        self.vehicle.refresh_from_db()

        self.assertEqual(self.journey.status, 'completed')
        self.assertEqual(self.vehicle.status, 'maintenance')

        if Maintenance is not None:
            self.assertTrue(Maintenance.objects.filter(vehicle=self.vehicle, status='pending').exists())

        self.assertTrue(EntityTimelineEvent.objects.filter(
            event_type='custody.settled',
            object_id=self.journey.id,
            metadata__source='journey.completed',
        ).exists())
        self.assertTrue(EntityDocument.objects.filter(
            document_number=f'CUSTODY-SETTLED-{self.journey.id}',
        ).exists())
        self.assertTrue(AuditLog.objects.filter(
            entity_type='journey.custody_settlement',
            entity_id=self.journey.id,
        ).exists())

        receipt = _create_custody_settlement_artifacts(
            journey=self.journey,
            actor=self.staff,
            request=APIRequestFactory().post('/api/journeys/settlement/'),
            source='journey.completed.retry',
        )
        self.assertEqual(receipt.document_number, f'CUSTODY-SETTLED-{self.journey.id}')
        self.assertEqual(EntityDocument.objects.filter(
            document_number=receipt.document_number,
        ).count(), 1)
        self.assertEqual(EntityTimelineEvent.objects.filter(
            event_type='custody.settled',
            object_id=self.journey.id,
        ).count(), 1)
        self.assertEqual(AuditLog.objects.filter(
            entity_type='journey.custody_settlement',
            entity_id=self.journey.id,
        ).count(), 1)

    def test_end_journey_updates_vehicle_mileage(self):
        # Create a leg with a valid odometer end value
        from apps.journeys.models import Leg
        leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=0,
            expenses=0,
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )

        self.vehicle.current_mileage = 1000
        self.vehicle.save()

        url = f'/api/journeys/{self.journey.id}/end/'
        payload = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'close_date': timezone.localdate().isoformat(),
        }

        self.record_all_leg_expenses()
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.current_mileage, 1120)

    def test_nights_count_crosses_midnight(self):
        local_now = timezone.localtime(timezone.now())
        start_date = local_now.replace(hour=23, minute=0, second=0, microsecond=0)
        end_date = start_date + timedelta(hours=2)
        self.journey.start_date = start_date
        self.journey.end_date = end_date
        self.journey.status = 'completed'
        self.journey.save()

        self.assertEqual(self.journey.nights_count, 1)
        self.assertEqual(self.journey.night_allowance_total, self.journey.night_allowance_rate * 1)

    def test_night_allowance_total_calculated_from_nights_and_rate(self):
        start_date = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0)
        end_date = start_date + timedelta(days=2, hours=5)
        self.journey.start_date = start_date
        self.journey.end_date = end_date
        self.journey.status = 'completed'
        self.journey.save()

        settings = SystemSettings.get_settings()
        self.assertEqual(self.journey.nights_count, 2)
        self.assertEqual(self.journey.night_allowance_total, settings.night_allowance_rate * 2)

    def test_end_journey_maintenance_can_use_spare_parts_and_update_stock(self):
        url = f'/api/journeys/{self.journey.id}/end/'
        payload = {
            'driver_status': 'available',
            'vehicle_status': 'in_maintenance',
            'close_date': timezone.localdate().isoformat(),
            'maintenance_notes': 'Engine issue after run',
            'defect_type': 'engine',
        }

        self.record_all_leg_expenses()
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        maintenance = Maintenance.objects.filter(vehicle=self.vehicle, status='pending').first()
        self.assertIsNotNone(maintenance)

        supplier = Supplier.objects.create(name='SP Supplier', contact_person='P', phone='0123456789', address='Addr')
        warehouse = Warehouse.objects.create(name='SP Warehouse', branch=self.branch)
        spare_part = SparePart.objects.create(code='SP-002', name='Brake Pad', unit_price=Decimal('25.00'), supplier=supplier)
        WarehouseStock.objects.create(warehouse=warehouse, spare_part=spare_part, quantity=8)

        usage_payload = {
            'maintenance': maintenance.id,
            'spare_part': spare_part.id,
            'quantity_used': 3,
            'warehouse': warehouse.id,
            'unit_cost': '25.00',
            'total_cost': '75.00'
        }

        usage_response = self.client.post('/api/spare-parts/maintenance-usage/', usage_payload, format='json')
        self.assertEqual(usage_response.status_code, 201, usage_response.content.decode())

        maintenance.refresh_from_db()
        self.assertEqual(maintenance.parts_cost, Decimal('75.00'))
        self.assertEqual(maintenance.total_cost, Decimal('75.00'))

    def test_private_leg_can_be_created_under_company_journey_without_company_or_route(self):
        from apps.journeys.models import Leg

        payload = {
            'leg_date': timezone.now().date().isoformat(),
            'start_date': timezone.now().isoformat(),
            'end_date': timezone.now().isoformat(),
            'from_location': 'Cairo',
            'to_location': 'Alexandria',
            'trip_type': 'private',
            'branch': self.branch.id,
            'distance_km': 120,
            'salary': 300,
            'nollon': 25,
            'advance_amount': 0,
            'expenses': 0,
            'fuel_liters': 0,
            'fuel_cost': 0,
        }

        response = self.client.post(f'/api/journeys/{self.journey.id}/legs/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(response.data['trip_type'], 'private')
        self.assertIsNone(response.data['company'])
        self.assertIsNone(response.data['route'])
        self.assertEqual(Leg.objects.filter(journey=self.journey).count(), 1)

    def test_subjourney_does_not_duplicate_custody_or_nollon(self):
        from apps.journeys.models import Leg

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='القاهرة',
            to_location='الجيزة',
            trip_type='company',
            company=self.company,
            route=self.route,
            branch=self.branch,
            distance_km=120,
            salary=Decimal('500.00'),
            nollon=Decimal('50.00'),
            advance_amount=Decimal('250.00'),
            expenses=Decimal('0.00'),
            fuel_liters=Decimal('0.00'),
            fuel_cost=Decimal('0.00'),
        )

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/',
            {
                'leg_date': timezone.localdate().isoformat(),
                'from_location': 'الجيزة',
                'to_location': 'القاهرة',
                'trip_type': 'company',
                'company': self.company.id,
                'route': self.route.id,
                'branch': self.branch.id,
                'distance_km': 120,
                'salary': '500.00',
                'nollon': '50.00',
                'advance_amount': '250.00',
                'expenses': '100.00',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(Decimal(response.data['advance_amount']), Decimal('250.00'))
        self.assertEqual(Decimal(response.data['nollon']), Decimal('0.00'))
        self.assertEqual(Decimal(response.data['expenses']), Decimal('0.00'))
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('500.00'))
        self.assertEqual(self.journey.total_nollon, Decimal('50.00'))


    def test_sub_journey_may_omit_expenses_and_defaults_to_zero(self):
        from apps.journeys.models import Leg

        payload = {
            'leg_date': timezone.localdate().isoformat(),
            'start_date': timezone.now().isoformat(),
            'from_location': 'Cairo',
            'to_location': 'Giza',
            'trip_type': 'private',
            'branch': self.branch.id,
            'distance_km': 120,
            'salary': 300,
        }

        response = self.client.post(f'/api/journeys/{self.journey.id}/legs/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(Leg.objects.get(id=response.data['id']).expenses, Decimal('0.00'))

    def test_journey_report_endpoint_returns_summary(self):
        url = f'/api/journeys/{self.journey.id}/report/'
        response = self.client.get(url, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        data = response.data
        # Basic expected fields
        self.assertIn('journey_number', data)
        self.assertIn('calculated_final_salary', data)
        self.assertIn('total_distance', data)
        self.assertIn('legs', data)

    def test_journey_report_returns_total_custody_from_legs(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=Decimal('120.00'),
            expenses=0,
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )
        leg_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/',
            {
                'leg_date': timezone.now().date().isoformat(),
                'from_location': 'Giza',
                'to_location': 'Alexandria',
                'trip_type': 'company',
                'distance_km': 250,
                'salary': 700,
                'nollon': 70,
                'advance_amount': '80.00',
                'expenses': 10,
                'fuel_liters': 0,
                'fuel_cost': 0,
                'company': self.company.id,
                'route': self.route.id,
                'branch': self.branch.id,
            },
            format='json',
        )
        self.assertEqual(leg_response.status_code, 201, leg_response.content.decode())
        self.assertEqual(Decimal(leg_response.data['advance_amount']), Decimal('80.00'))
        self.assertEqual(Decimal(leg_response.data['nollon']), Decimal('0.00'))
        self.assertEqual(Decimal(leg_response.data['expenses']), Decimal('0.00'))

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('200.00'))
        self.assertEqual(self.journey.total_nollon, Decimal('50.00'))

        response = self.client.get(f'/api/journeys/{self.journey.id}/report/', format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(Decimal(str(response.data['total_custody'])), Decimal('200.00'))

    def test_final_salary_deducts_fuel_from_custody_before_salary(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=0,
            expenses=50,
            fuel_liters=0,
            fuel_cost=30,
            company=self.company,
            route=self.route,
        )

        self.journey.advances.create(
            driver=self.driver,
            amount=Decimal('200.00'),
            reason='advance test',
            given_by=self.creator
        )

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('0.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('0.00'))
        self.assertEqual(self.journey.calculate_final_salary(), Decimal('300.00'))

        self.record_all_leg_expenses()
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertTrue(
            self.journey.branch.custody_transactions.filter(notes__icontains='سولار').exists()
        )

    def test_paid_from_custody_fuel_is_included_in_journey_settlement(self):
        from apps.journeys.models import JourneySettlement, Leg

        self.journey.legs.all().delete()
        leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            branch=self.branch,
            distance_km=120,
            salary=Decimal('500.00'),
            nollon=Decimal('0.00'),
            advance_amount=Decimal('100.00'),
            expenses=Decimal('50.00'),
        )
        FuelTransaction.objects.create(
            journey=self.journey,
            leg=leg,
            vehicle=self.vehicle,
            liters=Decimal('5.00'),
            price_per_liter=Decimal('15.00'),
            total=Decimal('75.00'),
            amount_paid_at_purchase=Decimal('75.00'),
            payment_method='cash',
            funding_source='driver_custody',
            payment_date=timezone.localdate(),
            created_by=self.staff,
        )
        self.journey.recalculate_totals()

        settlement = JourneySettlement.objects.create(journey=self.journey)
        settlement.recalculate()

        self.assertEqual(self.journey.total_custody_expenses, Decimal('125.00'))
        self.assertEqual(self.journey.custody_refund, Decimal('25.00'))
        self.assertEqual(settlement.approved_expenses, Decimal('125.00'))
        self.assertEqual(settlement.custody_remaining, Decimal('0.00'))
        self.assertEqual(settlement.driver_due, Decimal('500.00') + self.journey.night_allowance_total + Decimal('25.00'))

    def test_fuel_deduction_uses_leg_branch_for_custody(self):
        from apps.journeys.models import Leg

        fuel_branch = Branch.objects.create(name='Fuel Branch', code='FB')
        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=0,
            expenses=0,
            fuel_liters=0,
            fuel_cost=30,
            company=self.company,
            route=self.route,
            branch=fuel_branch,
        )

        self.record_all_leg_expenses()
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertTrue(fuel_branch.custody_transactions.filter(notes__icontains='سولار').exists())
        self.assertFalse(self.branch.custody_transactions.filter(notes__icontains='سولار').exists())

    def test_calculate_final_salary_does_not_double_count_advances(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        # Create a single leg with a salary but no night allowance
        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=0,
            expenses=0,
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )

        # Add an advance and a matching expense record
        self.journey.advances.create(
            driver=self.driver,
            amount=Decimal('200.00'),
            reason='advance test',
            given_by=self.creator
        )
        self.journey.legs.filter(sequence_number=1).update(expenses=Decimal('100.00'))

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_salaries, Decimal('500.00'))
        self.assertEqual(self.journey.total_advances, Decimal('200.00'))
        self.assertEqual(self.journey.total_expenses, Decimal('100.00'))
        self.assertEqual(self.journey.total_custody, Decimal('0.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('0.00'))
        self.assertEqual(self.journey.custody_refund, Decimal('100.00'))
        self.assertEqual(self.journey.calculate_final_salary(), Decimal('450.00'))

    def test_expense_exceeds_custody_adds_refund_to_final_salary(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=100,
            expenses=200,
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('100.00'))
        self.assertEqual(self.journey.total_expenses, Decimal('200.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('0.00'))
        self.assertEqual(self.journey.custody_refund, Decimal('100.00'))
        self.assertEqual(self.journey.calculate_final_salary(), Decimal('650.00'))

    def test_journey_remaining_custody_is_deducted_from_final_salary(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=0,
            expenses=0,
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )

        self.journey.advances.create(
            driver=self.driver,
            amount=Decimal('200.00'),
            reason='advance test',
            given_by=self.creator
        )
        self.journey.legs.filter(sequence_number=1).update(
            advance_amount=Decimal('200.00'),
            expenses=Decimal('100.00')
        )

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('200.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('100.00'))
        self.assertEqual(self.journey.calculate_final_salary(), Decimal('200.00'))

    def test_journey_separates_custody_from_separate_advances(self):
        from apps.journeys.models import Leg

        self.journey.legs.all().delete()
        self.journey.advances.all().delete()

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            start_date=timezone.now(),
            end_date=timezone.now(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=Decimal('200.00'),
            expenses=Decimal('50.00'),
            fuel_liters=0,
            fuel_cost=0,
            company=self.company,
            route=self.route,
        )

        self.journey.advances.create(
            driver=self.driver,
            amount=Decimal('100.00'),
            reason='separate advance',
            given_by=self.creator
        )

        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_custody, Decimal('200.00'))
        self.assertEqual(self.journey.total_expenses, Decimal('50.00'))
        self.assertEqual(self.journey.total_advances, Decimal('100.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('150.00'))
        self.assertEqual(self.journey.calculate_final_salary(), Decimal('250.00'))

    def test_create_advance_with_branch_and_default_driver(self):
        response = self.client.post(f'/api/journeys/{self.journey.id}/advances/', {
            'amount': '150.00',
            'reason': 'سلفة مخصصة',
            'given_at': '2026-07-31T10:00:00Z',
            'branch': self.branch.id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        advance = self.journey.advances.get(id=response.data['id'])
        self.assertEqual(advance.driver, self.driver)
        self.assertEqual(advance.branch, self.branch)
        self.assertEqual(advance.amount, Decimal('150.00'))

    def test_journey_custody_does_not_create_driver_advance(self):
        from apps.journeys.models import Advance
        from apps.reports.models import EntityTimelineEvent

        response = self.client.post('/api/journeys/start/', {
            'driver': self.driver.id,
            'vehicle': self.vehicle.id,
            'branch': self.branch.id,
            'company': self.company.id,
            'route': self.route.id,
            'assistant_driver': None,
            'trailer': None,
            'from_location': 'Cairo',
            'to_location': 'Giza',
            'distance_km': 120,
            'salary': 500,
            'nollon': 50,
            'advance': 200,
            'trip_type': 'company',
            'fuel_liters': 0,
            'fuel_cost': 0,
        }, format='json')

        self.assertEqual(response.status_code, 400, response.content.decode())

        self.journey.status = 'completed'
        self.journey.save()

        response = self.client.post('/api/journeys/start/', {
            'driver': self.driver.id,
            'vehicle': self.vehicle.id,
            'branch': self.branch.id,
            'company': self.company.id,
            'route': self.route.id,
            'assistant_driver': None,
            'trailer': None,
            'from_location': 'Cairo',
            'to_location': 'Giza',
            'distance_km': 120,
            'salary': 500,
            'nollon': 50,
            'advance': 200,
            'trip_type': 'company',
            'fuel_liters': 0,
            'fuel_cost': 0,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        journey = Journey.objects.get(id=response.data['id'])
        self.assertEqual(journey.advances.count(), 0)
        self.assertEqual(journey.total_custody, Decimal('200.00'))
        self.assertTrue(EntityTimelineEvent.objects.filter(
            event_type='custody.issued',
            metadata__journey_number=response.data['journey_number'],
            metadata__amount='200.00',
        ).exists())

    def test_start_journey_preserves_branch_and_date_on_first_leg(self):
        self.journey.status = 'completed'
        self.journey.save(update_fields=['status'])
        self.driver.driver_profile.status = 'available'
        self.driver.driver_profile.save(update_fields=['status'])
        self.vehicle.status = 'ready'
        self.vehicle.save(update_fields=['status'])

        response = self.client.post('/api/journeys/start/', {
            'driver': self.driver.id,
            'vehicle': self.vehicle.id,
            'branch': self.branch.id,
            'company': self.company.id,
            'route': self.route.id,
            'trip_type': 'company',
            'start_date': '2026-08-15',
            'from_location': 'Cairo',
            'to_location': 'Giza',
            'distance_km': 120,
            'salary': 500,
            'nollon': 50,
            'advance': 0,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        journey = Journey.objects.get(pk=response.data['id'])
        leg = journey.legs.get(sequence_number=1)
        self.assertEqual(leg.branch_id, self.branch.id)
        self.assertEqual(leg.leg_date.isoformat(), '2026-08-15')

    def test_close_journey_updates_status_and_resources(self):
        # Add a small advance so branch transaction path is exercised indirectly
        from apps.journeys.models import Advance, Leg
        from apps.reports.models import AuditLog, EntityDocument, EntityTimelineEvent
        Advance.objects.create(journey=self.journey, driver=self.driver, amount=Decimal('50.00'), reason='test', given_by=self.creator)
        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=120,
            salary=500,
            advance_amount=Decimal('200.00'),
            expenses=Decimal('150.00'),
        )

        url = f'/api/journeys/{self.journey.id}/close/'
        payload = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'close_date': timezone.localdate().isoformat(),
            'maintenance_notes': '',
            'defect_type': ''
        }

        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        self.journey.refresh_from_db()
        self.vehicle.refresh_from_db()
        self.driver.refresh_from_db()

        self.assertEqual(self.journey.status, 'broken')
        self.assertEqual(self.vehicle.status, 'in_garage')
        settlement_event = EntityTimelineEvent.objects.get(
            event_type='custody.settled',
            object_id=self.journey.id,
        )
        self.assertEqual(settlement_event.metadata['issued_amount'], '200.00')
        self.assertEqual(settlement_event.metadata['settled_amount'], '50.00')
        self.assertEqual(settlement_event.metadata['driver_due_amount'], '0.00')
        receipt = EntityDocument.objects.get(
            document_number=f'CUSTODY-SETTLED-{self.journey.id}',
        )
        self.assertEqual(receipt.document_type, 'receipt')
        self.assertEqual(receipt.object_id, self.journey.id)
        self.assertIn('Settled amount: 50.00', receipt.notes)
        self.assertEqual(settlement_event.metadata['document_id'], receipt.id)
        self.assertEqual(settlement_event.metadata['document_number'], receipt.document_number)
        audit_log = AuditLog.objects.get(
            entity_type='journey.custody_settlement',
            entity_id=self.journey.id,
        )
        self.assertEqual(audit_log.user, self.staff)
        self.assertEqual(audit_log.action, 'approve')
        self.assertEqual(audit_log.new_values['document_id'], receipt.id)
        notification = Notification.objects.get(
            user=self.manager,
            notification_type='journey_custody_settlement_due',
            entity_type='journey',
            entity_id=self.journey.id,
        )
        self.assertEqual(notification.priority, 'high')

        self.client.force_authenticate(self.manager)
        dashboard_response = self.client.get('/api/reports/control-center/')
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertTrue(any(
            item['notification_type'] == 'journey_custody_settlement_due'
            and item['entity_id'] == self.journey.id
            for item in dashboard_response.data['recent_notifications']
        ))

        overview_response = self.client.get('/api/reports/entity-overview/', {
            'entity_type': 'journey',
            'object_id': self.journey.id,
        })
        self.assertEqual(overview_response.status_code, 200)
        settlement = overview_response.data['custody_settlement']
        self.assertEqual(settlement['journey_status'], 'broken')
        self.assertEqual(settlement['event']['metadata']['document_id'], receipt.id)
        self.assertEqual(settlement['receipt']['document_number'], receipt.document_number)
        self.assertEqual(settlement['audit'][0]['id'], audit_log.id)

    def test_fuel_transaction_calculates_total_and_uses_journey_vehicle(self):
        journey = Journey.objects.create(
            journey_number='J-FUEL-001',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.staff,
            status='on_way',
        )

        response = self.client.post(
            f'/api/journeys/{journey.id}/fuel-transactions/',
            {
                'liters': '240.00',
                'price_per_liter': '15.50',
                'station_name': 'محطة الاختبار',
                'payment_method': 'credit',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        transaction = FuelTransaction.objects.get(journey=journey)
        self.assertEqual(transaction.vehicle_id, self.vehicle.id)
        self.assertEqual(transaction.total, Decimal('3720.00'))
        self.assertEqual(transaction.station.name, 'محطة الاختبار')
        journey.refresh_from_db()
        self.assertEqual(journey.total_fuel_cost, Decimal('3720.00'))

    def test_fuel_transaction_uses_selected_registered_station(self):
        journey = Journey.objects.create(
            journey_number='J-FUEL-SELECTED',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.staff,
            status='on_way',
        )
        station = FuelStation.objects.create(name='محطة مسجلة')

        response = self.client.post(
            f'/api/journeys/{journey.id}/fuel-transactions/',
            {
                'station': station.id,
                'liters': '3.00',
                'total': '100.01',
                'payment_method': 'cash',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        transaction = FuelTransaction.objects.get(journey=journey)
        self.assertEqual(transaction.station, station)
        self.assertEqual(transaction.station_name, station.name)
        self.assertEqual(transaction.total, Decimal('100.01'))
        journey.refresh_from_db()
        self.assertEqual(journey.total_fuel_cost, Decimal('100.01'))

        accounting_response = self.client.get(
            '/api/journeys/fuel-accounting-transactions/',
            {'station': station.id},
        )

        self.assertEqual(accounting_response.status_code, 200)
        self.assertEqual(
            [item['id'] for item in accounting_response.data['results']],
            [transaction.id],
        )

    def test_scale_expenses_are_included_in_leg_expenses_and_journey_balance(self):
        from apps.journeys.models import Leg

        leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='القاهرة',
            to_location='الجيزة',
            trip_type='private',
            distance_km=20,
            salary=Decimal('500.00'),
            advance_amount=Decimal('300.00'),
            expenses=Decimal('20.00'),
        )

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{leg.id}/expenses/',
            {'amount': '20.00', 'scale_expenses': '35.00'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(response.data['expenses'], Decimal('55.00'))
        self.assertEqual(response.data['scale_expenses'], Decimal('35.00'))
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_expenses, Decimal('55.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('245.00'))

    def test_fuel_station_list_can_filter_to_active_stations(self):
        active_station = FuelStation.objects.create(name='محطة نشطة')
        FuelStation.objects.create(name='محطة متوقفة', is_active=False)

        response = self.client.get('/api/journeys/fuel-stations/', {'active': 'true'})

        self.assertEqual(response.status_code, 200)
        stations = response.data['results']
        self.assertEqual([station['id'] for station in stations], [active_station.id])

    def test_fuel_station_account_tracks_fifo_payments_and_credit_balance(self):
        journey = Journey.objects.create(
            journey_number='J-FUEL-ACCOUNT',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.staff,
            status='on_way',
        )
        self.client.post(
            f'/api/journeys/{journey.id}/fuel-transactions/',
            {
                'liters': '100.00',
                'price_per_liter': '10.00',
                'station_name': 'محطة الحساب',
                'payment_method': 'credit',
            },
            format='json',
        )

        station_response = self.client.get('/api/journeys/fuel-stations/')
        station = next(item for item in station_response.data['results'] if item['name'] == 'محطة الحساب')
        self.assertEqual(station['total_purchases'], Decimal('1000.00'))
        self.assertEqual(station['total_liters'], Decimal('100.00'))
        self.assertEqual(station['direct_payments'], Decimal('0.00'))
        self.assertEqual(station['outstanding_balance'], Decimal('1000.00'))

        payment_response = self.client.post(
            '/api/journeys/fuel-station-payments/',
            {
                'station': station['id'],
                'amount': '600.00',
                'payment_date': timezone.localdate().isoformat(),
                'payment_method': 'bank_transfer',
                'reference_number': 'TR-001',
            },
            format='json',
        )
        self.assertEqual(payment_response.status_code, 201, payment_response.content.decode())

        excessive_payment = self.client.post(
            '/api/journeys/fuel-station-payments/',
            {
                'station': station['id'],
                'amount': '500.00',
                'payment_date': timezone.localdate().isoformat(),
                'payment_method': 'cash',
            },
            format='json',
        )
        self.assertEqual(excessive_payment.status_code, 201, excessive_payment.content.decode())

        updated_station = self.client.get('/api/journeys/fuel-stations/').data['results'][0]
        self.assertEqual(updated_station['account_payments'], Decimal('1100.00'))
        self.assertEqual(updated_station['total_paid'], Decimal('1100.00'))
        self.assertEqual(updated_station['outstanding_balance'], Decimal('0.00'))
        self.assertEqual(updated_station['credit_balance'], Decimal('100.00'))
        self.assertEqual(updated_station['account_balance'], Decimal('-100.00'))
        ledger_response = self.client.get('/api/journeys/fuel-station-ledger/', {
            'station': station['id'],
            'period': timezone.localdate().strftime('%Y-%m'),
        })
        self.assertEqual(ledger_response.status_code, 200)
        self.assertEqual(ledger_response.data['period_purchases'], Decimal('1000.00'))
        self.assertEqual(ledger_response.data['period_station_payments'], Decimal('1100.00'))
        self.assertEqual(ledger_response.data['closing_balance'], Decimal('-100.00'))

    def test_unassigned_fuel_transaction_can_be_linked_to_a_station(self):
        journey = Journey.objects.create(
            journey_number='J-FUEL-UNASSIGNED',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.staff,
            status='on_way',
        )
        response = self.client.post(
            f'/api/journeys/{journey.id}/fuel-transactions/',
            {
                'liters': '5.00',
                'price_per_liter': '10.00',
                'payment_method': 'cash',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        fuel_transaction = FuelTransaction.objects.get(pk=response.data['id'])
        self.assertIsNone(fuel_transaction.station_id)

        station = FuelStation.objects.create(name='محطة ربط معاملة')
        assign_response = self.client.post(
            f'/api/journeys/fuel-accounting-transactions/{fuel_transaction.id}/assign-station/',
            {'station': station.id},
            format='json',
        )

        self.assertEqual(assign_response.status_code, 200, assign_response.content.decode())
        fuel_transaction.refresh_from_db()
        self.assertEqual(fuel_transaction.station_id, station.id)
        self.assertEqual(fuel_transaction.station_name, station.name)
        self.assertEqual(fuel_transaction.amount_due, Decimal('0.00'))

    def test_completed_journey_deducts_custody_from_its_branch(self):
        from apps.journeys.models import Leg

        self.branch.total_custody = Decimal('1000.00')
        self.branch.save(update_fields=['total_custody'])
        leg_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/',
            {
                'branch': self.branch.id,
                'trip_type': 'private',
                'from_location': 'القاهرة',
                'to_location': 'الجيزة',
                'distance_km': 20,
                'salary': '300.00',
                'advance_amount': '250.00',
            },
            format='json',
        )
        self.assertEqual(leg_response.status_code, 201, leg_response.content.decode())
        self.assertEqual(self.branch.remaining_custody, 750.0)

        expense_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{leg_response.data["id"]}/expenses/',
            {'amount': '0.00'},
            format='json',
        )
        self.assertEqual(expense_response.status_code, 200, expense_response.content.decode())

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(self.branch.remaining_custody, 750.0)
        self.assertEqual(
            self.branch.custody_transactions.filter(
                journey=self.journey,
                transaction_type='deduct',
            ).count(),
            1,
        )

    def test_end_journey_requires_recording_expenses_for_every_leg(self):
        from apps.journeys.models import Leg

        primary_leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='القاهرة',
            to_location='الجيزة',
            trip_type='private',
            distance_km=20,
            salary=Decimal('300.00'),
        )
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('expenses', response.data)
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.status, 'on_way')

        second_leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=2,
            leg_date=timezone.localdate(),
            from_location='الجيزة',
            to_location='القاهرة',
            trip_type='private',
            distance_km=20,
            salary=Decimal('300.00'),
        )
        first_leg_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{primary_leg.id}/expenses/',
            {'amount': '0.00'},
            format='json',
        )
        self.assertEqual(first_leg_response.status_code, 200)
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('2', response.data['expenses'][0])

        second_leg_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{second_leg.id}/expenses/',
            {'amount': '12.50'},
            format='json',
        )
        self.assertEqual(second_leg_response.status_code, 200)
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.final_expenses, Decimal('12.50'))

    def test_recording_zero_expenses_allows_ending_journey(self):
        from apps.journeys.models import Leg

        leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='القاهرة',
            to_location='الجيزة',
            trip_type='private',
            distance_km=20,
            salary=Decimal('300.00'),
            advance_amount=Decimal('250.00'),
            expenses=Decimal('0.00'),
            fuel_liters=Decimal('0.00'),
            fuel_cost=Decimal('0.00'),
        )
        response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{leg.id}/expenses/',
            {'amount': '0.00'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertTrue(response.data['expenses_recorded'])
        self.assertEqual(Decimal(response.data['expenses']), Decimal('0.00'))

        end_response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )
        self.assertEqual(end_response.status_code, 200, end_response.content.decode())
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.final_expenses, Decimal('0.00'))

    def test_recorded_leg_expenses_reduce_remaining_custody_and_salary_is_saved(self):
        from apps.journeys.models import Leg

        leg = Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.localdate(),
            from_location='القاهرة',
            to_location='الجيزة',
            trip_type='private',
            distance_km=20,
            salary=Decimal('500.00'),
            nollon=Decimal('50.00'),
            advance_amount=Decimal('250.00'),
            expenses=Decimal('0.00'),
            fuel_liters=Decimal('0.00'),
            fuel_cost=Decimal('0.00'),
        )

        expense_response = self.client.post(
            f'/api/journeys/{self.journey.id}/legs/{leg.id}/expenses/',
            {'amount': '75.00'},
            format='json',
        )
        self.assertEqual(expense_response.status_code, 200, expense_response.content.decode())

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/end/',
            {
                'driver_status': 'available',
                'vehicle_status': 'in_garage',
                'close_date': timezone.localdate().isoformat(),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.total_expenses, Decimal('75.00'))
        self.assertEqual(self.journey.total_advance_remaining, Decimal('175.00'))
        self.assertEqual(self.journey.final_salary, Decimal('325.00'))
        self.assertEqual(response.data['total_advance_remaining'], Decimal('175.00'))
        self.assertEqual(response.data['calculated_final_salary'], Decimal('325.00'))

    def test_journey_settlement_separates_driver_due_from_carried_debit(self):
        from apps.journeys.models import JourneySettlement, Leg

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=timezone.now().date(),
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=120,
            salary=Decimal('8300.00'),
            advance_amount=Decimal('11500.00'),
            expenses=0,
            fuel_liters=0,
            fuel_cost=0,
        )

        response = self.client.get(f'/api/journeys/{self.journey.id}/settlement/')

        self.assertEqual(response.status_code, 201)
        settlement = JourneySettlement.objects.get(journey=self.journey)
        self.assertEqual(settlement.driver_due, Decimal('0.00'))
        self.assertEqual(settlement.driver_debit, Decimal('3200.00'))
        self.assertEqual(settlement.driver_result, 'driver_debit')

        # Branch custody and stock assertions validated in other tests

    def test_approving_completed_settlement_posts_custody_refund_once(self):
        from apps.branches.models import CustodyTransaction
        from apps.journeys.models import Leg

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=120,
            salary=500,
            advance_amount=Decimal('200.00'),
            expenses=Decimal('150.00'),
        )
        self.journey.status = 'completed'
        self.journey.end_date = timezone.now()
        self.journey.save(update_fields=['status', 'end_date'])
        self.journey.branch.add_custody_transaction(
            amount=Decimal('200.00'),
            journey_number=self.journey.journey_number,
            transaction_type='deduct',
        )

        response = self.client.post(
            f'/api/journeys/{self.journey.id}/settlement/',
            {'notes': 'Approved custody refund'},
            format='json',
        )
        self.assertIn(response.status_code, (200, 201), response.content.decode())
        self.assertEqual(response.data['status'], 'approved')
        refund = CustodyTransaction.objects.get(
            source_key=f'journey:{self.journey.id}:settlement:approved:leg:{self.journey.legs.get().id}:custody',
        )
        self.assertEqual(refund.signed_amount, Decimal('50.00'))

        second_response = self.client.post(
            f'/api/journeys/{self.journey.id}/settlement/',
            {'notes': 'Duplicate approval'},
            format='json',
        )
        self.assertEqual(second_response.status_code, 400)
        self.assertEqual(CustodyTransaction.objects.filter(
            source_key=f'journey:{self.journey.id}:settlement:approved:leg:{self.journey.legs.get().id}:custody',
        ).count(), 1)

    def test_carry_forward_does_not_post_refund_and_paid_requires_approval(self):
        from apps.branches.models import CustodyTransaction
        from apps.journeys.models import JourneySettlement, Leg

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=120,
            salary=500,
            advance_amount=Decimal('200.00'),
            expenses=Decimal('150.00'),
        )
        self.journey.status = 'completed'
        self.journey.end_date = timezone.now()
        self.journey.save(update_fields=['status', 'end_date'])

        carry_response = self.client.post(
            f'/api/journeys/{self.journey.id}/settlement/',
            {'status': 'carried_forward', 'notes': 'Carry remaining custody'},
            format='json',
        )
        self.assertIn(carry_response.status_code, (200, 201), carry_response.content.decode())
        self.assertEqual(carry_response.data['status'], 'carried_forward')
        self.assertFalse(CustodyTransaction.objects.filter(
            source_key__startswith=f'journey:{self.journey.id}:settlement:approved:leg:',
        ).exists())

        settlement = JourneySettlement.objects.get(journey=self.journey)
        self.assertEqual(settlement.status, 'carried_forward')

    def test_end_journey_updates_driver_accounting(self):
        from apps.journeys.models import Leg

        # Create a completed leg for the journey and mark end
        local_now = timezone.localtime(timezone.now())
        start = local_now.replace(hour=22, minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=4)
        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=start.date(),
            start_date=start,
            end_date=end,
            from_location='Cairo',
            to_location='Giza',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=120,
            salary=500,
            nollon=50,
            advance_amount=100,
            expenses=50,
            fuel_liters=0,
            fuel_cost=0,
        )

        url = f'/api/journeys/{self.journey.id}/end/'
        payload = {
            'driver_status': 'available',
            'vehicle_status': 'in_garage',
            'close_date': timezone.localdate().isoformat(),
        }

        self.record_all_leg_expenses()
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.content.decode())

        self.journey.refresh_from_db()
        accounting = DriverAccounting.objects.get(
            driver=self.driver,
            year=self.journey.start_date.year,
            month=self.journey.start_date.month
        )

        # Ensure the monthly accounting record is updated and uses the completed journey values.
        self.assertEqual(float(accounting.total_salary), 500.0)
        self.assertEqual(float(accounting.total_expenses), 50.0)
        self.assertEqual(float(accounting.total_advance), 100.0)
        self.assertEqual(float(accounting.total_night_allowance), float(self.journey.night_allowance_total))
        expected_final_salary = max(
            0,
            (500.0 + float(self.journey.night_allowance_total)) - max(0, 100.0 - 50.0)
        )
        self.assertAlmostEqual(float(accounting.final_salary), expected_final_salary, places=2)
