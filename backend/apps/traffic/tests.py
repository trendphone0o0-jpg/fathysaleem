from django.contrib.auth import get_user_model
from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from apps.authentication.models import DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from .models import DriverLedgerEntry, InsurancePolicy, Accident, InsuranceClaim


class TrafficDashboardTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='traffic_tester',
            password='StrongPass123!'
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_dashboard_returns_payload(self):
        response = self.client.get(reverse('traffic-dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('pending_violations', response.json())

    def test_shared_violation_creates_driver_ledger_and_can_be_settled(self):
        branch = Branch.objects.create(name='Traffic Ledger Branch', code='TL')
        vehicle = Vehicle.objects.create(
            plate_number='TL-1', make='Test', model='Truck', year=2024, branch=branch,
        )
        driver_user = get_user_model().objects.create_user(username='ledger-driver')
        driver = DriverProfile.objects.create(
            user=driver_user,
            license_number='LIC-TL',
            license_expiry=date.today() + timedelta(days=365),
            hire_date=date.today(),
        )
        response = self.client.post('/api/traffic/violations/', {
            'violation_number': 'TL-001',
            'vehicle': vehicle.id,
            'driver': driver.id,
            'violation_type': 'speeding',
            'violation_date': date.today().isoformat(),
            'location': 'القاهرة',
            'amount': '1500.00',
            'responsibility': 'shared',
            'driver_amount': '500.00',
            'garage_amount': '1000.00',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Decimal(response.data['driver_amount']), Decimal('500.00'))
        entry = DriverLedgerEntry.objects.get()
        self.assertEqual(entry.amount, Decimal('500.00'))
        settle_response = self.client.post(f'/api/traffic/driver-ledger/{entry.id}/settle/', {
            'notes': 'تم الخصم من التسوية الشهرية',
        }, format='json')
        self.assertEqual(settle_response.status_code, 200)
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'settled')

    def test_accident_insurance_policy_and_claim_lifecycle(self):
        branch = Branch.objects.create(name='Insurance Branch', code='INS')
        vehicle = Vehicle.objects.create(
            plate_number='INS-1', make='Test', model='Truck', year=2024, branch=branch,
        )
        policy_response = self.client.post('/api/traffic/insurance-policies/', {
            'policy_number': 'POL-001',
            'insurer': 'شركة تأمين',
            'vehicle': vehicle.id,
            'policy_type': 'comprehensive',
            'start_date': date.today().isoformat(),
            'end_date': (date.today() + timedelta(days=365)).isoformat(),
            'premium': '12000.00',
        }, format='json')
        self.assertEqual(policy_response.status_code, 201)
        policy_id = policy_response.data['id']

        accident_response = self.client.post('/api/traffic/accidents/', {
            'accident_number': 'ACC-001',
            'vehicle': vehicle.id,
            'insurance_policy': policy_id,
            'accident_date': '2026-09-10T12:00:00Z',
            'location': 'طريق القاهرة',
            'description': 'حادث اختبار',
            'estimated_damage': '25000.00',
        }, format='json')
        self.assertEqual(accident_response.status_code, 201)

        claim_response = self.client.post('/api/traffic/insurance-claims/', {
            'claim_number': 'CLM-001',
            'accident': accident_response.data['id'],
            'insurance_policy': policy_id,
            'claimed_amount': '25000.00',
        }, format='json')
        self.assertEqual(claim_response.status_code, 201)
        claim_id = claim_response.data['id']
        submit_response = self.client.post(f'/api/traffic/insurance-claims/{claim_id}/submit/')
        self.assertEqual(submit_response.status_code, 200)
        self.assertEqual(InsuranceClaim.objects.get(pk=claim_id).status, 'submitted')
        self.assertTrue(InsurancePolicy.objects.filter(policy_number='POL-001').exists())
        self.assertTrue(Accident.objects.filter(accident_number='ACC-001').exists())
