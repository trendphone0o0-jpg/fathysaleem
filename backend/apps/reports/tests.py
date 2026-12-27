from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from rest_framework.test import APIClient

from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.maintenance.models import Maintenance
from apps.companies.models import Company, Route
from apps.journeys.models import Journey, Leg
from .models import EntityComplianceRecord, EntityDocument, EntityTimelineEvent


class E7ArchitectureTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='e7-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        branch = Branch.objects.create(name='E7 Branch', code='E7')
        self.vehicle = Vehicle.objects.create(
            plate_number='E7-123', make='Toyota', model='Test', year=2024, branch=branch,
        )
        self.vehicle_type = ContentType.objects.get_for_model(Vehicle)

    def test_entity_document_timeline_and_compliance_are_queryable(self):
        document_response = self.client.post('/api/reports/documents/', {
            'title': 'ترخيص المركبة',
            'document_type': 'license',
            'entity_type': 'vehicle',
            'object_id': self.vehicle.id,
            'document_number': 'LIC-E7',
            'expires_at': (date.today() + timedelta(days=10)).isoformat(),
        }, format='json')
        self.assertEqual(document_response.status_code, 201)
        document_id = document_response.data['id']
        self.assertEqual(document_response.data['entity_type'], 'vehicle')

        timeline_response = self.client.post('/api/reports/timeline/', {
            'event_type': 'inspection',
            'title': 'فحص دوري',
            'description': 'تم فحص السيارة',
            'entity_type': 'vehicle',
            'object_id': self.vehicle.id,
            'occurred_at': '2026-09-10T10:00:00Z',
        }, format='json')
        self.assertEqual(timeline_response.status_code, 201)

        compliance_response = self.client.post('/api/reports/compliance/', {
            'requirement_code': 'vehicle_license',
            'title': 'ترخيص ساري',
            'entity_type': 'vehicle',
            'object_id': self.vehicle.id,
            'status': 'due_soon',
            'due_date': (date.today() + timedelta(days=10)).isoformat(),
            'reference_document': document_id,
        }, format='json')
        self.assertEqual(compliance_response.status_code, 201)
        due_response = self.client.get('/api/reports/compliance/due/')
        self.assertEqual(due_response.status_code, 200)
        self.assertEqual(len(due_response.data), 1)

        overview_response = self.client.get('/api/reports/entity-overview/', {
            'entity_type': 'vehicle',
            'object_id': self.vehicle.id,
        })
        self.assertEqual(overview_response.status_code, 200)
        self.assertEqual(overview_response.data['entity']['type'], 'vehicle')
        self.assertEqual(len(overview_response.data['documents']), 1)
        self.assertEqual(len(overview_response.data['timeline']), 1)
        self.assertEqual(len(overview_response.data['compliance']), 1)

        self.assertTrue(EntityDocument.objects.filter(content_type=self.vehicle_type, object_id=self.vehicle.id).exists())
        self.assertTrue(EntityTimelineEvent.objects.filter(content_type=self.vehicle_type, object_id=self.vehicle.id).exists())
        self.assertTrue(EntityComplianceRecord.objects.filter(content_type=self.vehicle_type, object_id=self.vehicle.id).exists())


class VehicleMaintenanceCostReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='vehicle-cost-report-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.branch = Branch.objects.create(name='Cost Report Branch', code='CRB')
        self.vehicle = Vehicle.objects.create(
            plate_number='COST-123',
            make='MAN',
            model='TGS',
            year=2024,
            branch=self.branch,
        )

    def test_vehicle_maintenance_costs_are_grouped_and_date_filtered(self):
        Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='ضمن الفترة',
            start_date='2026-10-12T10:00:00Z',
            parts_cost='100.00',
            labor_cost='50.00',
            other_cost='25.00',
            created_by=self.user,
        )
        Maintenance.objects.create(
            vehicle=self.vehicle,
            type='inspection',
            description='خارج الفترة',
            start_date='2026-09-10T10:00:00Z',
            parts_cost='500.00',
            labor_cost='100.00',
            other_cost='0.00',
            created_by=self.user,
        )

        response = self.client.get('/api/reports/vehicle-maintenance-costs/', {
            'start_date': '2026-10-01',
            'end_date': '2026-10-31',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['vehicle_plate'], self.vehicle.plate_number)
        self.assertEqual(response.data[0]['maintenance_count'], 1)
        self.assertEqual(response.data[0]['parts_cost'], Decimal('100.00'))
        self.assertEqual(response.data[0]['labor_cost'], Decimal('50.00'))
        self.assertEqual(response.data[0]['other_cost'], Decimal('25.00'))
        self.assertEqual(response.data[0]['total_maintenance_cost'], Decimal('175.00'))

    def test_vehicle_maintenance_costs_reject_invalid_date_range(self):
        response = self.client.get('/api/reports/vehicle-maintenance-costs/', {
            'start_date': '2026-11-15',
            'end_date': '2026-10-01',
        })

        self.assertEqual(response.status_code, 400)


class RouteFuelEfficiencyReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='route-fuel-report-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.branch = Branch.objects.create(name='Fuel Report Branch', code='FRB')
        self.vehicle = Vehicle.objects.create(
            plate_number='FUEL-123',
            make='MAN',
            model='TGS',
            year=2024,
            branch=self.branch,
        )
        self.company = Company.objects.create(
            name='Fuel Report Company',
            contact_person='Contact',
            phone='01000000000',
            address='Address',
        )
        self.route = Route.objects.create(
            company=self.company,
            from_location='A',
            to_location='B',
            distance_km=100,
            fixed_salary=500,
        )

    def test_route_report_uses_weighted_actual_distance_and_liters(self):
        for index, (distance, liters) in enumerate(((100, '10.00'), (200, '20.00')), start=1):
            journey = Journey.objects.create(
                journey_number=f'FUEL-{index}',
                driver=self.user,
                vehicle=self.vehicle,
                branch=self.branch,
                created_by=self.user,
                status='completed',
            )
            Leg.objects.create(
                journey=journey,
                sequence_number=1,
                leg_date=date(2026, index, 1),
                from_location='A',
                to_location='B',
                trip_type='company',
                company=self.company,
                route=self.route,
                branch=self.branch,
                distance_km=distance,
                salary=Decimal('500.00'),
                nollon=Decimal('0.00'),
                fuel_liters=Decimal(liters),
            )

        response = self.client.get('/api/reports/route-fuel-efficiency/', {
            'start_date': '2026-01-01',
            'end_date': '2026-12-31',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        row = response.data[0]
        self.assertEqual(row['journey_count'], 2)
        self.assertEqual(row['leg_count'], 2)
        self.assertEqual(row['total_distance'], 300)
        self.assertEqual(row['total_fuel_liters'], 30.0)
        self.assertAlmostEqual(row['km_per_liter'], 10.0)
        self.assertAlmostEqual(row['liters_per_100km'], 10.0)

    def test_route_report_rejects_invalid_date(self):
        response = self.client.get('/api/reports/route-fuel-efficiency/', {
            'start_date': 'not-a-date',
        })

        self.assertEqual(response.status_code, 400)