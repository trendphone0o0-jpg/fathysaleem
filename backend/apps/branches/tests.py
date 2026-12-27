from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.reports.models import EntityTimelineEvent
from apps.journeys.models import Advance

from .models import Branch, BranchBankAccount, BranchContact, BranchPhoneNumber, CustodyTransaction
from .services import post_custody, reverse_custody_posting


class BranchCreationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username='branch-creator'))

    def test_create_branch_accepts_valid_eleven_digit_phone(self):
        response = self.client.post(
            '/api/branches/',
            {
                'name': 'Alexandria Branch',
                'code': 'ALX',
                'address': 'Alexandria',
                'phone': '01012345678',
                'total_custody': '0.00',
                'custody_alert_threshold': 20,
                'is_headquarters': False,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(Branch.objects.get(code='ALX').phone, '01012345678')

    def test_create_branch_rejects_phone_with_non_digit_characters(self):
        response = self.client.post(
            '/api/branches/',
            {
                'name': 'Alexandria Branch',
                'code': 'ALX',
                'address': 'Alexandria',
                'phone': '010-12345678',
                'total_custody': '0.00',
                'custody_alert_threshold': 20,
                'is_headquarters': False,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.data)
        self.assertFalse(Branch.objects.filter(code='ALX').exists())

    def test_branch_accepts_multiple_contacts_phones_and_bank_accounts(self):
        response = self.client.post('/api/branches/', {
            'name': 'Branch With Contacts',
            'code': 'BWC',
            'address': 'Test address',
            'phone': '01012345678',
            'phone_numbers': [
                {'phone_number': '01012345678', 'phone_type': 'primary'},
                {'phone_number': '01087654321', 'phone_type': 'secondary'},
            ],
            'contacts': [
                {'name': 'Branch Manager', 'job_title': 'Manager'},
                {'name': 'Accountant', 'job_title': 'Accountant'},
            ],
            'bank_accounts': [
                {'bank_name': 'Main Bank', 'account_number': '00123456'},
                {'bank_name': 'Second Bank', 'account_number': '98765432'},
            ],
            'total_custody': '0.00',
            'custody_alert_threshold': 20,
            'is_headquarters': False,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content.decode())
        branch = Branch.objects.get(code='BWC')
        self.assertEqual(branch.phone_numbers.count(), 2)
        self.assertEqual(branch.contacts.count(), 2)
        self.assertEqual(branch.bank_accounts.count(), 2)
        self.assertEqual(response.data['phone'], '01012345678')
        self.assertEqual(len(response.data['contacts']), 2)
        self.assertEqual(len(response.data['bank_accounts']), 2)


class CustodyBusinessEventTests(TestCase):
    def test_manual_top_up_increases_branch_balance_and_records_transaction(self):
        user = get_user_model().objects.create_user(username='custody-topup')
        branch = Branch.objects.create(
            name='Top-up Branch',
            code='TOP',
            total_custody=Decimal('1000.00'),
        )
        client = APIClient()
        client.force_authenticate(user)

        response = client.post(
            f'/api/branches/{branch.pk}/add-custody/',
            {'amount': '250.00', 'notes': 'تمويل الفرع'},
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertEqual(branch.remaining_custody, 1250.0)
        self.assertEqual(branch.funded_custody, Decimal('1250.00'))
        self.assertEqual(response.data['transaction_type'], 'add')
        self.assertEqual(response.data['notes'], 'تمويل الفرع')
        self.assertIsNotNone(response.data['created_at'])
        self.assertEqual(CustodyTransaction.objects.filter(branch=branch).count(), 1)

        second_response = client.post(
            f'/api/branches/{branch.pk}/add-custody/',
            {'amount': '50.00', 'notes': 'إضافة لاحقة'},
            format='json',
        )
        branch.refresh_from_db()
        branch_response = client.get('/api/branches/').data
        branch_results = branch_response.get('results', branch_response) if isinstance(branch_response, dict) else branch_response
        branch_data = next(item for item in branch_results if item['id'] == branch.pk)
        status_response = client.get(f'/api/branches/{branch.pk}/custody-status/')
        summary_response = client.get('/api/branches/summary/')
        summary_branch = next(
            item for item in summary_response.data['branches']
            if item['id'] == branch.pk
        )

        self.assertEqual(second_response.status_code, 201, second_response.content.decode())
        self.assertEqual(branch.funded_custody, Decimal('1300.00'))
        self.assertEqual(branch.remaining_custody, 1300.0)
        self.assertEqual(branch_data['funded_custody'], 1300.0)
        self.assertEqual(status_response.data['total_custody'], 1300.0)
        self.assertEqual(summary_branch['total_custody'], 1300.0)
        self.assertEqual(CustodyTransaction.objects.filter(branch=branch, transaction_type='add').count(), 2)

    def test_manual_top_up_rejects_non_positive_amount(self):
        user = get_user_model().objects.create_user(username='custody-topup-invalid')
        branch = Branch.objects.create(name='Invalid Top-up Branch', code='INV')
        client = APIClient()
        client.force_authenticate(user)

        response = client.post(
            f'/api/branches/{branch.pk}/add-custody/',
            {'amount': '0'},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(CustodyTransaction.objects.filter(branch=branch).count(), 0)

    def test_custody_transaction_records_timeline_event(self):
        user = get_user_model().objects.create_user(username='custody-actor')
        branch = Branch.objects.create(name='Event Branch', code='EVT')

        custody_transaction = branch.add_custody_transaction(
            amount=Decimal('2500.00'),
            journey_number='J-EVENT-1',
            transaction_type='deduct',
            notes='Journey expense',
            actor=user,
            source='test.custody',
        )

        self.assertIsInstance(custody_transaction, CustodyTransaction)
        event = EntityTimelineEvent.objects.get(
            event_type='custody.expense_recorded',
            content_type=ContentType.objects.get_for_model(branch),
            object_id=branch.pk,
        )
        self.assertEqual(event.actor, user)
        self.assertEqual(event.metadata['transaction_id'], custody_transaction.pk)
        self.assertEqual(event.metadata['amount'], '2500.00')
        self.assertEqual(event.metadata['source'], 'test.custody')

    def test_signed_custody_posting_is_idempotent_and_reversible(self):
        branch = Branch.objects.create(
            name='Ledger Branch', code='LED', total_custody=Decimal('1000.00')
        )
        posting = post_custody(
            branch=branch,
            amount=Decimal('250.00'),
            journey_number='J-LEDGER-1',
            source_key='journey:1:completion:custody',
            transaction_type='deduct',
        )
        duplicate = post_custody(
            branch=branch,
            amount=Decimal('999.00'),
            journey_number='J-LEDGER-1',
            source_key='journey:1:completion:custody',
            transaction_type='deduct',
        )
        self.assertEqual(posting.pk, duplicate.pk)
        self.assertEqual(CustodyTransaction.objects.count(), 1)
        self.assertEqual(posting.signed_amount, Decimal('-250.00'))
        self.assertEqual(branch.remaining_custody, 750.0)

        reversal = reverse_custody_posting(
            posting=posting,
            source_key='journey:1:completion:custody:reversal',
        )
        self.assertEqual(reversal.signed_amount, Decimal('250.00'))
        self.assertEqual(reversal.reversal_of_id, posting.pk)
        self.assertEqual(CustodyTransaction.objects.count(), 2)
        self.assertEqual(branch.remaining_custody, 1000.0)

    def test_branch_custody_withdrawal_creates_driver_advance_and_deducts_balance(self):
        User = get_user_model()
        manager = User.objects.create_user(username='branch-custody-manager', role='manager')
        driver = User.objects.create_user(username='branch-custody-driver', role='driver')
        branch = Branch.objects.create(
            name='Driver Advance Branch',
            code='DAB',
            total_custody=Decimal('500.00'),
        )
        client = APIClient()
        client.force_authenticate(manager)

        response = client.post(
            f'/api/branches/{branch.pk}/withdraw-custody/',
            {'driver_id': driver.pk, 'amount': '125.00', 'reason': 'سلفة طارئة'},
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.content.decode())
        advance = Advance.objects.get(pk=response.data['advance']['id'])
        posting = CustodyTransaction.objects.get(pk=response.data['transaction']['id'])
        self.assertEqual(advance.driver, driver)
        self.assertEqual(advance.branch, branch)
        self.assertEqual(advance.request_status, 'approved')
        self.assertFalse(advance.is_deducted)
        self.assertEqual(posting.transaction_type, 'deduct')
        self.assertEqual(posting.driver, driver)
        self.assertEqual(posting.signed_amount, Decimal('-125.00'))
        self.assertEqual(branch.remaining_custody, 375.0)
        self.assertEqual(response.data['transaction']['branch_remaining_custody'], 375.0)

    def test_branch_custody_withdrawal_rejects_amount_over_balance(self):
        User = get_user_model()
        manager = User.objects.create_user(username='branch-custody-manager-low', role='manager')
        driver = User.objects.create_user(username='branch-custody-driver-low', role='driver')
        branch = Branch.objects.create(
            name='Low Balance Branch',
            code='LBB',
            total_custody=Decimal('50.00'),
        )
        client = APIClient()
        client.force_authenticate(manager)

        response = client.post(
            f'/api/branches/{branch.pk}/withdraw-custody/',
            {'driver_id': driver.pk, 'amount': '75.00'},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Advance.objects.filter(branch=branch).exists())
        self.assertFalse(CustodyTransaction.objects.filter(branch=branch).exists())

    def test_branch_custody_report_filters_period_and_branch(self):
        branch = Branch.objects.create(
            name='Monthly Custody Branch',
            code='MCB',
            total_custody=Decimal('1000.00'),
        )
        other_branch = Branch.objects.create(
            name='Other Custody Branch',
            code='OCB',
            total_custody=Decimal('1000.00'),
        )
        may_posting = post_custody(
            branch=branch,
            amount=Decimal('200.00'),
            journey_number='MANUAL',
            source_key='monthly-report:add',
            transaction_type='add',
        )
        may_withdrawal = post_custody(
            branch=branch,
            amount=Decimal('50.00'),
            journey_number='ADV-1',
            source_key='monthly-report:withdrawal',
            transaction_type='deduct',
        )
        out_of_range = post_custody(
            branch=branch,
            amount=Decimal('20.00'),
            journey_number='MANUAL',
            source_key='monthly-report:outside',
            transaction_type='add',
        )
        other_branch_posting = post_custody(
            branch=other_branch,
            amount=Decimal('100.00'),
            journey_number='MANUAL',
            source_key='monthly-report:other-branch',
            transaction_type='add',
        )
        may_timestamp = timezone.make_aware(datetime(2026, 5, 10, 12, 0))
        out_of_range_timestamp = timezone.make_aware(datetime(2026, 6, 1, 0, 0))
        CustodyTransaction.objects.filter(pk=may_posting.pk).update(created_at=may_timestamp)
        CustodyTransaction.objects.filter(pk=may_withdrawal.pk).update(created_at=may_timestamp)
        CustodyTransaction.objects.filter(pk=out_of_range.pk).update(created_at=out_of_range_timestamp)
        CustodyTransaction.objects.filter(pk=other_branch_posting.pk).update(created_at=may_timestamp)

        user = get_user_model().objects.create_user(username='branch-custody-report')
        client = APIClient()
        client.force_authenticate(user)
        response = client.get('/api/reports/branch-custody/', {
            'start_date': '2026-05-01',
            'end_date': '2026-05-31',
            'branch_id': branch.pk,
        })

        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(response.data['summary']['additions'], '200.00')
        self.assertEqual(response.data['summary']['withdrawals'], '50.00')
        self.assertEqual(response.data['summary']['net_change'], '150.00')
        self.assertEqual(response.data['summary']['transaction_count'], 2)
        self.assertEqual(len(response.data['branches']), 1)
        self.assertEqual(len(response.data['transactions']), 2)