from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import override_settings
from rest_framework.test import APITestCase, APIClient
from django.urls import reverse
from django.utils import timezone
from datetime import datetime
from PIL import Image as PILImage
from apps.authentication.models import User, DriverProfile, DriverAccounting
from apps.authentication.views import update_driver_accounting
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from apps.journeys.models import Advance, FuelStation, FuelTransaction, Journey, Leg
from apps.settings.models import SystemSettings
from apps.traffic.models import TrafficViolation, DriverLedgerEntry


class AuthenticationAPITests(APITestCase):
    def setUp(self):
        # create an admin user to perform actions
        self.admin = User.objects.create_user(username='admin', password='adminpass', role='manager')
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_prevent_duplicate_national_id_registration(self):
        url = reverse('register')
        data1 = {
            'first_name': 'Test', 'last_name': 'User', 'role': 'driver',
            'license_number': 'L123', 'license_expiry': '2030-01-01', 'hire_date': '2020-01-01',
            'national_id': '12345678901234'
        }
        resp1 = self.client.post(url, data1, format='json')
        self.assertEqual(resp1.status_code, 201)

        data2 = {
            'first_name': 'Another', 'last_name': 'User', 'role': 'driver',
            'license_number': 'L124', 'license_expiry': '2030-01-01', 'hire_date': '2020-01-01',
            'national_id': '12345678901234'
        }
        resp2 = self.client.post(url, data2, format='json')
        self.assertEqual(resp2.status_code, 400)
        self.assertIn('national_id', resp2.data)

    def test_registration_rejects_invalid_national_id_and_phone(self):
        data = {
            'first_name': 'Invalid',
            'last_name': 'Driver',
            'role': 'driver',
            'license_number': 'L-1',
            'license_expiry': '2030-01-01',
            'hire_date': '2020-01-01',
            'national_id': '12345abc',
            'phone_numbers': ['01012345678'],
        }
        response = self.client.post(reverse('register'), data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('national_id', response.data)

        data['national_id'] = '12345678901234'
        data['phone_numbers'] = ['0101234']
        response = self.client.post(reverse('register'), data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_numbers', response.data)

    def test_driver_profile_update_changes_user_phones_and_documents(self):
        driver = User.objects.create_user(
            username='driver-edit',
            password='driverpass',
            role='driver',
            first_name='Old',
            national_id='12345678901230',
        )
        profile = DriverProfile.objects.create(
            user=driver,
            license_number='OLD-1',
            license_expiry='2030-01-01',
            hire_date='2020-01-01',
        )
        image_buffer = BytesIO()
        PILImage.new('RGB', (2, 2), color='blue').save(image_buffer, format='PNG')
        upload = SimpleUploadedFile('document.png', image_buffer.getvalue(), content_type='image/png')
        image_bytes = image_buffer.getvalue()
        payload = {
            'first_name': 'Updated',
            'last_name': 'Driver',
            'email': 'updated@example.com',
            'national_id': '12345678901234',
            'phone_numbers': '["01012345678", "01112345678"]',
            'license_number': 'NEW-1',
            'license_expiry': '2031-01-01',
            'hire_date': '2021-01-01',
            'base_salary': '2500.00',
            'license_image': upload,
            'national_id_image': SimpleUploadedFile(
                'identity.png', image_bytes, content_type='image/png'
            ),
        }

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.patch(
                    reverse('driver-detail', args=[profile.id]),
                    payload,
                    format='multipart',
                )

        self.assertEqual(response.status_code, 200, response.data)
        driver.refresh_from_db()
        profile.refresh_from_db()
        self.assertEqual(driver.first_name, 'Updated')
        self.assertEqual(driver.national_id, '12345678901234')
        self.assertEqual(driver.phone, '01012345678')
        self.assertEqual(
            list(driver.phone_numbers.order_by('phone_number').values_list('phone_number', flat=True)),
            ['01012345678', '01112345678'],
        )
        self.assertEqual(profile.license_number, 'NEW-1')
        self.assertTrue(profile.license_image.name.startswith('drivers/licenses/'))
        self.assertTrue(profile.national_id_image.name.startswith('drivers/identity/'))

    def test_driver_registration_uploads_and_returns_profile_image(self):
        image_buffer = BytesIO()
        PILImage.new('RGB', (2, 2), color='green').save(image_buffer, format='PNG')
        image_bytes = image_buffer.getvalue()

        data = {
            'first_name': 'Image',
            'last_name': 'Driver',
            'role': 'driver',
            'national_id': '12345678901234',
            'phone_numbers': '["01012345678", "01112345678"]',
            'license_number': 'IMG-100',
            'license_expiry': '2030-01-01',
            'hire_date': '2020-01-01',
            'image': SimpleUploadedFile(
                'driver.png', image_bytes, content_type='image/png'
            ),
            'license_image': SimpleUploadedFile(
                'license.png', image_bytes, content_type='image/png'
            ),
            'national_id_image': SimpleUploadedFile(
                'identity.png', image_bytes, content_type='image/png'
            ),
        }

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(reverse('register'), data, format='multipart')
                drivers_response = self.client.get('/api/auth/drivers/')

        self.assertEqual(response.status_code, 201, response.data)
        driver = DriverProfile.objects.get(user__first_name='Image', user__last_name='Driver')
        self.assertTrue(driver.image.name.startswith('drivers/'))
        self.assertTrue(driver.license_image.name.startswith('drivers/licenses/'))
        self.assertTrue(driver.national_id_image.name.startswith('drivers/identity/'))
        self.assertEqual(driver.user.phone_numbers.count(), 2)
        listed_driver = next(
            item for item in drivers_response.data['results'] if item['id'] == driver.id
        )
        self.assertIn('/media/drivers/', listed_driver['image'])

    def test_cannot_start_journey_with_unavailable_driver(self):
        # prepare driver not available
        driver = User.objects.create_user(username='drv', password='drvpass', role='driver')
        DriverProfile.objects.create(user=driver, license_number='L200', license_expiry='2030-01-01', status='leave', hire_date='2020-01-01')

        # create required objects for journey
        branch = Branch.objects.create(name='B1', code='B1', address='addr')
        company = Company.objects.create(name='C1', contact_person='cp', phone='01000000000', address='addr')
        route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
        vehicle = Vehicle.objects.create(plate_number='P1', make='Make', model='M', year=2020, branch=branch, status='ready')

        url = '/api/journeys/start/'
        data = {
            'driver': driver.id,
            'vehicle': vehicle.id,
            'branch': branch.id,
            'company': company.id,
            'route': route.id
        }

        resp = self.client.post(url, data, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('errors', resp.data)


class DriverAccountingAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='admin', password='adminpass', role='manager', is_staff=True)
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

        self.branch = Branch.objects.create(name='B1', code='B1', address='addr')
        self.company = Company.objects.create(
            name='C1', contact_person='cp', phone='01000000000', address='addr'
        )
        self.route = Route.objects.create(
            company=self.company,
            from_location='A',
            to_location='B',
            distance_km=100,
            fixed_salary=500
        )
        self.vehicle = Vehicle.objects.create(
            plate_number='P1', make='Make', model='Model', year=2020,
            branch=self.branch, status='ready'
        )
        self.driver = User.objects.create_user(username='drv', password='drvpass', role='driver')
        DriverProfile.objects.create(
            user=self.driver,
            license_number='L200',
            license_expiry='2030-01-01',
            hire_date='2020-01-01',
            status='available'
        )

        start = timezone.make_aware(datetime(2026, 5, 1, 22, 0, 0))
        end = timezone.make_aware(datetime(2026, 5, 2, 2, 0, 0))
        self.journey = Journey.objects.create(
            journey_number='J2026',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.admin,
            status='completed',
            start_date=start,
            end_date=end
        )

        Leg.objects.create(
            journey=self.journey,
            sequence_number=1,
            leg_date=start.date(),
            start_date=start,
            end_date=end,
            from_location='A',
            to_location='B',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=100,
            salary='500.00',
            nollon='0.00',
            advance_amount='100.00',
            expenses='50.00',
            fuel_liters='0.00',
            fuel_cost='0.00',
        )

    def test_driver_accounting_includes_night_allowance(self):
        month = '2026-05'
        url = reverse('driver-accounting-list')
        response = self.client.get(url, {'month': month}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        record = response.data[0]
        self.assertEqual(record['total_available_custody'], Decimal('100.00'))
        self.assertEqual(record['remaining_custody'], Decimal('50.00'))
        settings = SystemSettings.get_settings()
        expected_nights = 1
        expected_night_allowance = float(settings.night_allowance_rate) * expected_nights
        self.assertAlmostEqual(float(record['total_night_allowance']), expected_night_allowance, places=2)
        expected_final_salary = 500.0 + expected_night_allowance - max(0, 100.0 - 50.0)
        self.assertAlmostEqual(float(record['final_salary']), expected_final_salary, places=2)

    def test_driver_accounting_assigns_cross_month_nights_to_their_month(self):
        cross_month_journey = Journey.objects.create(
            journey_number='J2026-CROSS-MONTH',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.admin,
            status='completed',
            start_date=timezone.make_aware(datetime(2026, 4, 30, 22, 0)),
            end_date=timezone.make_aware(datetime(2026, 5, 2, 2, 0)),
        )
        Leg.objects.create(
            journey=cross_month_journey,
            sequence_number=1,
            leg_date=datetime(2026, 4, 30).date(),
            start_date=timezone.make_aware(datetime(2026, 4, 30, 22, 0)),
            end_date=timezone.make_aware(datetime(2026, 5, 1, 2, 0)),
            from_location='A', to_location='B', trip_type='company',
            company=self.company, route=self.route, distance_km=100,
            salary='500.00', nollon='0.00', advance_amount='0.00',
            expenses='0.00', fuel_liters='0.00', fuel_cost='0.00',
        )
        Leg.objects.create(
            journey=cross_month_journey,
            sequence_number=2,
            leg_date=datetime(2026, 5, 1).date(),
            start_date=timezone.make_aware(datetime(2026, 5, 1, 2, 0)),
            end_date=timezone.make_aware(datetime(2026, 5, 2, 2, 0)),
            from_location='B', to_location='C', trip_type='company',
            company=self.company, route=self.route, distance_km=100,
            salary='500.00', nollon='0.00', advance_amount='0.00',
            expenses='0.00', fuel_liters='0.00', fuel_cost='0.00',
        )

        may_accounting = update_driver_accounting(self.driver, 2026, 5)

        expected_night_allowance = SystemSettings.get_settings().night_allowance_rate * 2
        self.assertEqual(may_accounting.total_night_allowance, expected_night_allowance)

        april_response = self.client.get(
            reverse('driver-accounting-detail', args=[self.driver.id]),
            {'month': '2026-04'},
            format='json',
        )
        may_response = self.client.get(
            reverse('driver-accounting-detail', args=[self.driver.id]),
            {'month': '2026-05'},
            format='json',
        )
        april_journey = next(
            journey for journey in april_response.data['journeys']
            if journey['journey_number'] == cross_month_journey.journey_number
        )
        may_journey = next(
            journey for journey in may_response.data['journeys']
            if journey['journey_number'] == cross_month_journey.journey_number
        )
        self.assertEqual(len(april_journey['legs']), 1)
        self.assertEqual(len(may_journey['legs']), 1)
        self.assertEqual(april_journey['legs'][0]['sequence_number'], 1)
        self.assertEqual(may_journey['legs'][0]['sequence_number'], 2)

    def test_driver_accounting_detail_exposes_night_allowance(self):
        month = '2026-05'
        url = reverse('driver-accounting-detail', args=[self.driver.id])
        response = self.client.get(url, {'month': month}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['driver'], self.driver.id)
        self.assertIn('total_night_allowance', response.data)
        self.assertIn('night_allowance_rate', response.data)
        self.assertEqual(response.data['total_night_allowance'], str(SystemSettings.get_settings().night_allowance_rate))
        self.assertEqual(response.data['final_salary'], response.data['final_salary'])

    def test_driver_accounting_detail_shows_month_custody_and_only_month_journeys(self):
        response = self.client.get(
            reverse('driver-accounting-detail', args=[self.driver.id]),
            {'month': '2026-05'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['total_available_custody'], Decimal('100.00'))
        self.assertEqual(response.data['remaining_custody'], Decimal('50.00'))
        self.assertEqual(len(response.data['journeys']), 1)
        self.assertEqual(response.data['journeys'][0]['journey_id'], self.journey.id)
        self.assertEqual(response.data['journeys'][0]['journey_number'], self.journey.journey_number)
        self.assertEqual(response.data['journeys'][0]['total_custody'], Decimal('100.00'))

    def test_driver_accounting_includes_custody_from_sub_journeys(self):
        second_journey = Journey.objects.create(
            journey_number='J2026-SECOND',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.admin,
            status='completed',
            start_date=timezone.make_aware(datetime(2026, 5, 10, 8, 0)),
            end_date=timezone.make_aware(datetime(2026, 5, 10, 18, 0)),
        )
        Leg.objects.create(
            journey=second_journey,
            sequence_number=1,
            leg_date=datetime(2026, 5, 10).date(),
            start_date=second_journey.start_date,
            end_date=second_journey.end_date,
            from_location='B',
            to_location='C',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=80,
            salary='300.00',
            advance_amount='75.00',
            expenses='20.00',
            fuel_cost='30.00',
        )
        Leg.objects.create(
            journey=second_journey,
            sequence_number=2,
            leg_date=datetime(2026, 5, 10).date(),
            start_date=second_journey.start_date,
            end_date=second_journey.end_date,
            from_location='C',
            to_location='D',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=40,
            salary='100.00',
            advance_amount='25.00',
            expenses='5.00',
            fuel_cost='20.00',
        )

        response = self.client.get(
            reverse('driver-accounting-detail', args=[self.driver.id]),
            {'month': '2026-05'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Decimal(response.data['total_advance']), Decimal('200.00'))
        self.assertEqual(Decimal(response.data['total_fuel_cost']), Decimal('50.00'))
        journeys = {
            journey['journey_number']: journey
            for journey in response.data['journeys']
        }
        self.assertEqual(Decimal(journeys[self.journey.journey_number]['total_custody']), Decimal('100.00'))
        self.assertEqual(Decimal(journeys[second_journey.journey_number]['total_custody']), Decimal('100.00'))
        self.assertEqual(Decimal(journeys[second_journey.journey_number]['total_fuel_cost']), Decimal('50.00'))
        self.assertEqual(
            sum(Decimal(journey['total_fuel_cost']) for journey in journeys.values()),
            Decimal(response.data['total_fuel_cost']),
        )

    def test_driver_accounting_includes_finance_tab_fuel_transactions(self):
        station = FuelStation.objects.create(name='محطة حساب السواق')
        self.journey.legs.update(fuel_cost=Decimal('30.00'))
        FuelTransaction.objects.create(
            journey=self.journey,
            vehicle=self.vehicle,
            station=station,
            station_name=station.name,
            liters=Decimal('10.00'),
            price_per_liter=Decimal('12.00'),
            total=Decimal('120.00'),
            payment_date=datetime(2026, 5, 15).date(),
            created_by=self.admin,
        )

        response = self.client.get(
            reverse('driver-accounting-detail', args=[self.driver.id]),
            {'month': '2026-05'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Decimal(response.data['total_fuel_cost']), Decimal('120.00'))
        self.assertEqual(Decimal(response.data['journeys'][0]['total_fuel_cost']), Decimal('120.00'))
        self.assertEqual(
            sum(Decimal(journey['total_custody']) for journey in response.data['journeys']),
            Decimal(response.data['total_advance']),
        )

    def test_driver_custody_fuel_is_deducted_and_overrun_is_reimbursed(self):
        station = FuelStation.objects.create(name='محطة عهدة السائق')
        FuelTransaction.objects.create(
            journey=self.journey,
            vehicle=self.vehicle,
            station=station,
            station_name=station.name,
            liters=Decimal('10.00'),
            price_per_liter=Decimal('12.00'),
            total=Decimal('120.00'),
            amount_paid_at_purchase=Decimal('75.00'),
            funding_source='driver_custody',
            payment_method='cash',
            payment_date=datetime(2026, 5, 15).date(),
            created_by=self.admin,
        )

        accounting = update_driver_accounting(self.driver, 2026, 5)

        self.assertEqual(accounting.total_fuel_paid_from_custody, Decimal('75.00'))
        self.assertEqual(accounting.remaining_custody, Decimal('0.00'))
        self.assertEqual(accounting.custody_refund, Decimal('25.00'))
        self.assertEqual(
            accounting.final_salary,
            Decimal('500.00') + accounting.total_night_allowance + Decimal('25.00'),
        )

    def test_driver_accounting_uses_salary_plus_night_allowance_minus_remaining_custody(self):
        accounting = DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=5,
            total_salary=Decimal('500.00'),
            total_night_allowance=Decimal('20.00'),
            total_advance=Decimal('100.00'),
            total_advances_given=Decimal('50.00'),
            total_expenses=Decimal('30.00'),
        )

        accounting.calculate_final_salary()
        accounting.save()

        self.assertEqual(accounting.remaining_custody, Decimal('70.00'))
        self.assertEqual(accounting.final_salary, Decimal('400.00'))

    def test_driver_accounting_total_due_equals_remaining_custody_plus_advances_and_deductions(self):
        accounting = DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=5,
            opening_custody_balance=Decimal('50.00'),
            total_advance=Decimal('100.00'),
            total_expenses=Decimal('30.00'),
            total_advances_given=Decimal('40.00'),
            additional_deductions=Decimal('20.00'),
        )

        self.assertEqual(accounting.remaining_custody, Decimal('120.00'))
        self.assertEqual(accounting.total_due, Decimal('180.00'))

    def test_driver_accounting_adds_nollon_and_custody_refund_to_final_salary(self):
        accounting = DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=5,
            total_salary=Decimal('500.00'),
            total_night_allowance=Decimal('20.00'),
            total_nollon=Decimal('80.00'),
            custody_refund=Decimal('30.00'),
            total_advance=Decimal('100.00'),
            total_expenses=Decimal('150.00'),
        )

        accounting.calculate_final_salary()

        self.assertEqual(accounting.remaining_custody, Decimal('0.00'))
        self.assertEqual(accounting.final_salary, Decimal('630.00'))

    def test_driver_accounting_deducts_unpaid_advances_from_previous_month(self):
        Advance.objects.create(
            journey=self.journey,
            driver=self.driver,
            branch=self.branch,
            amount=Decimal('75.00'),
            reason='سلفة طارئة',
            given_at=timezone.make_aware(datetime(2026, 4, 15, 12, 0)),
            given_by=self.admin,
        )

        accounting = update_driver_accounting(self.driver, 2026, 5)

        self.assertEqual(accounting.total_advances_given, Decimal('75.00'))
        self.assertEqual(
            accounting.final_salary,
            Decimal('500.00') + SystemSettings.get_settings().night_allowance_rate - Decimal('50.00') - Decimal('75.00'),
        )

    def test_emergency_advance_request_is_not_deducted_until_approved(self):
        self.client.force_authenticate(user=self.driver)
        response = self.client.post(
            reverse('driver-advance-list'),
            {'amount': '75.00', 'reason': 'طلب سلفة طارئة'},
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        advance = Advance.objects.get(id=response.data['id'])
        self.assertIsNone(advance.journey)
        self.assertEqual(advance.driver, self.driver)
        self.assertEqual(advance.request_status, 'pending')
        accounting_period = advance.given_at.year, advance.given_at.month
        self.assertEqual(
            update_driver_accounting(self.driver, *accounting_period).total_advances_given,
            Decimal('0.00'),
        )
        self.branch.total_custody = Decimal('100.00')
        self.branch.save(update_fields=['total_custody'])

        self.client.force_authenticate(user=self.admin)
        approval = self.client.post(
            reverse('driver-advance-decision', args=[advance.id]),
            {'decision': 'approved', 'branch': self.branch.id},
            format='json',
        )

        self.assertEqual(approval.status_code, 200)
        self.branch.refresh_from_db()
        self.assertEqual(self.branch.remaining_custody, 25.0)
        self.assertEqual(
            update_driver_accounting(self.driver, *accounting_period).total_advances_given,
            Decimal('75.00'),
        )

    def test_driver_cannot_request_an_emergency_advance_above_configured_limit(self):
        self.client.force_authenticate(user=self.driver)
        response = self.client.post(
            reverse('driver-advance-list'),
            {'amount': str(SystemSettings.get_settings().max_advance + Decimal('1.00')), 'reason': 'طلب طارئ'},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Advance.objects.filter(driver=self.driver).exists())

    def test_paying_accounting_marks_fully_deducted_advances(self):
        advance = Advance.objects.create(
            journey=self.journey,
            driver=self.driver,
            branch=self.branch,
            amount=Decimal('75.00'),
            reason='سلفة طارئة',
            given_at=timezone.make_aware(datetime(2026, 4, 15, 12, 0)),
            given_by=self.admin,
        )
        accounting = update_driver_accounting(self.driver, 2026, 5)

        response = self.client.patch(
            reverse('mark-accounting-paid', args=[accounting.id]),
            {'payment_notes': 'تم الصرف'},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        advance.refresh_from_db()
        self.assertTrue(advance.is_deducted)
        updated_accounting = update_driver_accounting(self.driver, 2026, 5)
        self.assertEqual(updated_accounting.total_advances_given, Decimal('0.00'))

    def test_driver_accounting_carries_over_remaining_custody_to_next_month(self):
        first_month = DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=4,
            total_salary=Decimal('500.00'),
            total_night_allowance=Decimal('20.00'),
            total_advance=Decimal('100.00'),
            total_expenses=Decimal('50.00'),
            total_advances_given=Decimal('0.00'),
        )
        first_month.calculate_final_salary()
        first_month.save()

        # Next month should inherit remaining custody from April.
        next_month = update_driver_accounting(self.driver, 2026, 5)
        self.assertEqual(next_month.opening_custody_balance, Decimal('50.00'))
        # May includes an additional advance of 100 and expenses of 50, so the remaining custody becomes 100.
        self.assertEqual(next_month.remaining_custody, Decimal('100.00'))

    def test_driver_accounting_carries_custody_over_months_without_accounting_rows(self):
        previous_journey = Journey.objects.create(
            journey_number='J2026-OLD-CUSTODY',
            driver=self.driver,
            vehicle=self.vehicle,
            branch=self.branch,
            created_by=self.admin,
            status='completed',
            start_date=timezone.make_aware(datetime(2026, 3, 10, 8, 0)),
            end_date=timezone.make_aware(datetime(2026, 3, 10, 18, 0)),
        )
        Leg.objects.create(
            journey=previous_journey,
            sequence_number=1,
            leg_date=datetime(2026, 3, 10).date(),
            start_date=previous_journey.start_date,
            end_date=previous_journey.end_date,
            from_location='A',
            to_location='B',
            trip_type='company',
            company=self.company,
            route=self.route,
            distance_km=100,
            salary=Decimal('500.00'),
            advance_amount=Decimal('200.00'),
            expenses=Decimal('50.00'),
        )

        june_accounting = update_driver_accounting(self.driver, 2026, 6)

        self.assertEqual(june_accounting.opening_custody_balance, Decimal('200.00'))
        self.assertEqual(june_accounting.remaining_custody, Decimal('200.00'))

    def test_driver_accounting_history_filters_by_payment_status(self):
        DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=4,
            total_salary=Decimal('100.00'),
            total_night_allowance=Decimal('10.00'),
            total_advance=Decimal('10.00'),
            total_advances_given=Decimal('5.00'),
            total_expenses=Decimal('0.00'),
            is_paid=True,
        )
        DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=5,
            total_salary=Decimal('200.00'),
            total_night_allowance=Decimal('20.00'),
            total_advance=Decimal('20.00'),
            total_advances_given=Decimal('10.00'),
            total_expenses=Decimal('0.00'),
            is_paid=False,
        )

        response = self.client.get(reverse('driver-accounting-history', args=[self.driver.id]), {'status': 'pending'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['month'], 5)
        self.assertFalse(response.data[0]['is_paid'])

    def test_driver_accounting_detail_includes_journey_driver_and_branch_info(self):
        month = '2026-05'
        url = reverse('driver-accounting-detail', args=[self.driver.id])
        response = self.client.get(url, {'month': month}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['journeys'])
        journey_detail = response.data['journeys'][0]
        self.assertEqual(journey_detail['driver_username'], self.driver.username)
        self.assertEqual(journey_detail['branch_name'], self.branch.name)
        self.assertTrue(journey_detail['legs'])
        self.assertEqual(journey_detail['legs'][0]['from_location'], 'A')
        self.assertEqual(journey_detail['legs'][0]['to_location'], 'B')

    def test_open_driver_violation_is_deducted_and_settlement_removes_it(self):
        violation = TrafficViolation.objects.create(
            violation_number='VIOL-2026-05',
            vehicle=self.vehicle,
            driver=DriverProfile.objects.get(user=self.driver),
            violation_type='speeding',
            violation_date=datetime(2026, 5, 10).date(),
            location='القاهرة',
            amount=Decimal('500.00'),
            responsibility='driver',
            driver_amount=Decimal('500.00'),
            garage_amount=Decimal('0.00'),
            created_by=self.admin,
        )
        entry = DriverLedgerEntry.objects.create(
            driver=violation.driver,
            violation=violation,
            amount=Decimal('500.00'),
            description='تحميل مخالفة VIOL-2026-05',
            created_by=self.admin,
        )

        accounting = update_driver_accounting(self.driver, 2026, 5)
        accounting.total_salary = Decimal('500.00')
        accounting.calculate_final_salary()
        accounting.save()

        self.assertEqual(accounting.traffic_deductions, Decimal('500.00'))
        self.assertEqual(accounting.total_due, Decimal('550.00'))
        self.assertEqual(accounting.final_salary, Decimal('0.00'))

        entry.status = 'settled'
        entry.save(update_fields=['status'])
        accounting = update_driver_accounting(self.driver, 2026, 5)
        accounting.total_salary = Decimal('500.00')
        accounting.calculate_final_salary()
        accounting.save()

        self.assertEqual(accounting.traffic_deductions, Decimal('0.00'))
        self.assertEqual(accounting.final_salary, Decimal('500.00'))

    def test_driver_accounting_includes_additional_deductions_in_final_salary(self):
        accounting = DriverAccounting.objects.create(
            driver=self.driver,
            year=2026,
            month=5,
            total_salary=Decimal('500.00'),
            total_night_allowance=Decimal('20.00'),
            total_advance=Decimal('0.00'),
            total_advances_given=Decimal('0.00'),
            total_expenses=Decimal('50.00'),
            additional_deductions=Decimal('30.00'),
        )
        accounting.calculate_final_salary()
        self.assertEqual(accounting.final_salary, Decimal('490.00'))

from django.test import TestCase
from .serializers import CreateUserSerializer


class CreateUserSerializerTests(TestCase):
    def test_create_driver_without_username_or_password(self):
        data = {
            'first_name': 'Ahmed',
            'last_name': 'Ali',
            'role': 'driver',
            'phone': '01234567890',
            'license_number': 'ABC123',
            'license_expiry': '2030-01-01',
            'hire_date': '2024-01-01',
            'base_salary': '5000',
        }

        serializer = CreateUserSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

        user = serializer.save()
        self.assertEqual(user.role, 'driver')
        self.assertTrue(user.username)
        self.assertTrue(user.check_password('Driver@123456'))
