from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import RentalContract, RentalPayment, RentalShop


class RentalShopsAPITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='rental-user',
            password='StrongPass123!'
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_dashboard_returns_summary_data(self):
        shop = RentalShop.objects.create(
            name='محل 1',
            location='مدينة نصر',
            shop_number='A-101',
            area_sqm='50.00',
            status='active',
        )
        RentalContract.objects.create(
            rental_shop=shop,
            tenant_name='أحمد',
            tenant_phone='01000000000',
            start_date=date.today() - timedelta(days=30),
            end_date=date.today() + timedelta(days=120),
            rent_amount='3500.00',
            rent_type='monthly',
            status='active',
            is_active=True,
        )

        response = self.client.get(reverse('rental-dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['active_shops'], 1)
        self.assertEqual(response.data['active_contracts'], 1)
        self.assertIn('monthly_revenue', response.data)

    def test_contract_and_payment_flow_is_saved_with_business_status(self):
        shop = RentalShop.objects.create(
            name='محل 2',
            location='الجيزة',
            shop_number='B-12',
            area_sqm='80.00',
            status='active',
        )
        contract = RentalContract.objects.create(
            rental_shop=shop,
            tenant_name='سارة',
            tenant_phone='01111111111',
            start_date=date.today() - timedelta(days=200),
            end_date=date.today() - timedelta(days=5),
            rent_amount='4200.00',
            rent_type='monthly',
            status='active',
            is_active=True,
        )

        self.assertEqual(contract.status, 'expired')
        self.assertFalse(contract.is_active)

        payment = RentalPayment.objects.create(
            rental_contract=contract,
            payment_date=date.today(),
            amount='4200.00',
            payment_method='cash',
            status='completed',
            period_start=date.today() - timedelta(days=30),
            period_end=date.today(),
            reference_number='INV-1001',
            notes='دفعة شهرية',
            created_by=self.user,
        )

        self.assertEqual(payment.created_by, self.user)

        response = self.client.get('/api/rental/payments/')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data['count'], 1)
