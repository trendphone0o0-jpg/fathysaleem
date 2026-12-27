from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from django.utils import timezone

from apps.branches.models import Branch
from apps.vehicles.models import Vehicle

from .models import OilTopUp, OilType, VehicleOilLevel


class VehicleOilConsumptionTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(
            name='فرع الاختبار',
            code='TST',
            address='العنوان',
        )
        self.vehicle = Vehicle.objects.create(
            plate_number='TEST-100',
            make='Toyota',
            model='Corolla',
            year=2023,
            branch=self.branch,
        )
        self.oil_type = OilType.objects.create(
            name='زيت محرك',
            min_required_liters=Decimal('6.00'),
            warning_threshold_liters=Decimal('3.00'),
            consumption_rate_per_1000_km=Decimal('0.50'),
            change_interval_km=10000,
        )
        self.level = VehicleOilLevel.objects.create(
            vehicle=self.vehicle,
            oil_type=self.oil_type,
            current_liters=Decimal('8.00'),
            last_refill_odometer=1000,
        )
        self.vehicle.current_mileage = 2500
        self.vehicle.save(update_fields=['current_mileage'])

    def test_estimated_consumption_and_remaining_liters(self):
        self.assertEqual(self.level.distance_since_last_refill, 1500)
        self.assertEqual(self.level.estimated_consumed_liters, Decimal('0.75'))
        self.assertEqual(self.level.estimated_remaining_liters, Decimal('7.25'))

    def test_oil_top_up_is_archived_and_updates_vehicle_level(self):
        user = get_user_model().objects.create_user(username='oil-top-up-user', password='pass')
        client = APIClient()
        client.force_authenticate(user)

        response = client.post('/api/settings/oil-top-ups/', {
            'vehicle': self.vehicle.id,
            'oil_type': self.oil_type.id,
            'refill_date': timezone.now().isoformat(),
            'odometer_at_refill': 2500,
            'liters': '2.50',
            'cost': '100.00',
            'invoice_number': 'OIL-001',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(Decimal(response.data['liters']), Decimal('2.50'))
        self.assertEqual(response.data['invoice_number'], 'OIL-001')
        self.level.refresh_from_db()
        self.assertEqual(self.level.current_liters, Decimal('9.75'))
        self.assertEqual(self.level.last_refill_odometer, 2500)

    def test_legacy_refill_endpoint_also_creates_oil_archive_record(self):
        user = get_user_model().objects.create_user(username='legacy-oil-user', password='pass')
        client = APIClient()
        client.force_authenticate(user)

        response = client.post(
            f'/api/settings/refill-oil/{self.vehicle.id}/{self.oil_type.id}/',
            {'amount': '1.50', 'odometer': 2500},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(OilTopUp.objects.filter(vehicle=self.vehicle).count(), 1)
        self.assertEqual(OilTopUp.objects.get(vehicle=self.vehicle).liters, Decimal('1.50'))
