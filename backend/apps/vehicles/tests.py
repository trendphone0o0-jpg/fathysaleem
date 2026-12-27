from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.test.utils import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image as PILImage
from rest_framework.test import APIClient

from apps.branches.models import Branch
from apps.companies.models import Company
from apps.maintenance.models import Maintenance
from apps.reports.models import EntityComplianceRecord, EntityDocument
from apps.traffic.models import TrafficDocument, TrafficViolation
from .models import Vehicle, Trailer, TrailerAssignment


class Vehicle360Tests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='vehicle-360-user', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        branch = Branch.objects.create(name='Vehicle 360 Branch', code='V360')
        self.vehicle = Vehicle.objects.create(
            plate_number='V360-1', make='Mercedes', model='Actros', year=2024, branch=branch,
        )

    def test_vehicle_360_collects_cross_module_data(self):
        Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='فحص شامل',
            start_date='2026-09-10T10:00:00Z',
            parts_cost=Decimal('100.00'),
            created_by=self.user,
        )
        TrafficDocument.objects.create(
            document_type='vehicle_license',
            document_number='LIC-360',
            vehicle=self.vehicle,
            issue_date=date.today(),
            expiry_date=date.today() + timedelta(days=20),
            issuing_authority='المرور',
        )
        TrafficViolation.objects.create(
            violation_number='VIO-360',
            vehicle=self.vehicle,
            violation_type='speeding',
            violation_date=date.today(),
            location='القاهرة',
            amount='500.00',
            created_by=self.user,
        )
        vehicle_type = ContentType.objects.get_for_model(Vehicle)
        document = EntityDocument.objects.create(
            title='وثيقة تأمين عامة',
            document_type='insurance',
            content_type=vehicle_type,
            object_id=self.vehicle.id,
            expires_at=date.today() + timedelta(days=30),
            uploaded_by=self.user,
        )
        EntityComplianceRecord.objects.create(
            requirement_code='annual_inspection',
            title='الفحص السنوي',
            content_type=vehicle_type,
            object_id=self.vehicle.id,
            status='due_soon',
            due_date=date.today() + timedelta(days=15),
            reference_document=document,
            checked_by=self.user,
        )

        response = self.client.get(f'/api/vehicles/{self.vehicle.id}/360/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['profile']['plate_number'], 'V360-1')
        self.assertEqual(response.data['maintenance']['count'], 1)
        self.assertEqual(len(response.data['traffic']['documents']), 1)
        self.assertEqual(len(response.data['traffic']['violations']), 1)
        self.assertEqual(len(response.data['documents']), 1)
        self.assertEqual(len(response.data['compliance']), 1)

    def test_vehicle_360_includes_installed_serial_parts_and_component_history(self):
        from apps.spare_parts.models import (
            MaintenanceSparePartUsage,
            SparePart,
            SparePartCategory,
            SparePartUnit,
        )

        category = SparePartCategory.objects.create(name='Engine Components', code='ENG')
        spare_part = SparePart.objects.create(
            code='ENG-001',
            name='محرك',
            category=category,
            tracking_mode='serialized',
            unit_price=Decimal('25000.00'),
        )
        installed_unit = SparePartUnit.objects.create(
            spare_part=spare_part,
            category=category,
            serial_number='ENG-000001',
            barcode='ENG-000001',
            status='installed',
            vehicle=self.vehicle,
        )
        maintenance = Maintenance.objects.create(
            vehicle=self.vehicle,
            type='repair',
            description='تركيب محرك',
            start_date='2026-09-10T10:00:00Z',
            created_by=self.user,
        )
        usage = MaintenanceSparePartUsage.objects.create(
            maintenance=maintenance,
            spare_part=spare_part,
            quantity_used=1,
            unit_cost=Decimal('25000.00'),
            total_cost=Decimal('25000.00'),
            movement_type='installed',
            destination_location='vehicle',
        )
        usage.part_units.add(installed_unit)

        response = self.client.get(f'/api/vehicles/{self.vehicle.id}/360/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['components']['installed']), 1)
        self.assertEqual(
            response.data['components']['installed'][0]['serial_number'],
            installed_unit.serial_number,
        )
        self.assertEqual(len(response.data['components']['history']), 1)
        self.assertEqual(
            response.data['components']['history'][0]['serial_numbers'],
            [installed_unit.serial_number],
        )
        self.assertEqual(
            response.data['components']['history'][0]['total_cost'],
            Decimal('25000.00'),
        )

    def test_new_vehicle_defaults_to_available(self):
        response = self.client.post('/api/vehicles/', {
            'plate_number': 'V360-AVAILABLE',
            'make': 'Mercedes',
            'model': 'Actros',
            'year': 2024,
            'branch': self.vehicle.branch_id,
            'status': 'maintenance',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['status'], 'in_garage')
        self.assertEqual(Vehicle.objects.get(pk=response.data['id']).status, 'in_garage')

    def test_vehicle_and_trailer_images_can_be_uploaded(self):
        image_buffer = BytesIO()
        PILImage.new('RGB', (2, 2), color='blue').save(image_buffer, format='PNG')
        image_content = image_buffer.getvalue()

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                vehicle_response = self.client.post('/api/vehicles/', {
                    'plate_number': 'V360-IMAGE',
                    'make': 'Mercedes',
                    'model': 'Actros',
                    'year': 2024,
                    'branch': self.vehicle.branch_id,
                    'image': SimpleUploadedFile('vehicle.png', image_content, content_type='image/png'),
                }, format='multipart')
                trailer_response = self.client.post('/api/vehicles/trailers/', {
                    'plate_number': '123456',
                    'manufacture_year': 2024,
                    'branch': self.vehicle.branch_id,
                    'image': SimpleUploadedFile('trailer.png', image_content, content_type='image/png'),
                }, format='multipart')

        self.assertEqual(vehicle_response.status_code, 201, vehicle_response.data)
        self.assertIn('/media/vehicles/', vehicle_response.data['image'])
        self.assertEqual(trailer_response.status_code, 201, trailer_response.data)
        self.assertIn('/media/trailers/', trailer_response.data['image'])
        self.assertNotIn('vin_number', trailer_response.data)

    def test_trailer_plate_accepts_letters_and_numbers(self):
        response = self.client.post('/api/vehicles/trailers/', {
            'plate_number': 'أ ب ج 123',
            'manufacture_year': 2024,
            'branch': self.vehicle.branch_id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)

        invalid_response = self.client.post('/api/vehicles/trailers/', {
            'plate_number': 'TR@123',
            'manufacture_year': 2024,
            'branch': self.vehicle.branch_id,
        }, format='json')
        self.assertEqual(invalid_response.status_code, 400)
        self.assertIn('plate_number', invalid_response.data)

    def test_company_and_branch_images_can_be_uploaded(self):
        image_buffer = BytesIO()
        PILImage.new('RGB', (2, 2), color='green').save(image_buffer, format='PNG')
        image_content = image_buffer.getvalue()

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                branch_response = self.client.post('/api/branches/', {
                    'name': 'Image Branch',
                    'code': 'IMGB',
                    'address': 'عنوان الفرع',
                    'image': SimpleUploadedFile('branch.png', image_content, content_type='image/png'),
                }, format='multipart')
                company_response = self.client.post('/api/companies/', {
                    'name': 'Image Company',
                    'contact_person': 'مسؤول الشركة',
                    'address': 'عنوان الشركة',
                    'image': SimpleUploadedFile('company.png', image_content, content_type='image/png'),
                }, format='multipart')

        self.assertEqual(branch_response.status_code, 201, branch_response.data)
        self.assertIn('/media/branches/', branch_response.data['image'])
        self.assertTrue(Branch.objects.get(pk=branch_response.data['id']).image)
        self.assertEqual(company_response.status_code, 201, company_response.data)
        self.assertIn('/media/companies/', company_response.data['image'])
        self.assertTrue(Company.objects.get(pk=company_response.data['id']).image)

    def test_trailer_assignment_preserves_history_and_releases_current_link(self):
        trailer = Trailer.objects.create(
            plate_number='T360-1',
            manufacture_year=2023,
            branch=self.vehicle.branch,
        )
        response = self.client.get(f'/api/vehicles/{self.vehicle.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['trailer_plate'])

        response = self.client.post('/api/vehicles/trailer-assignments/', {
            'vehicle': self.vehicle.id,
            'trailer': trailer.id,
            'notes': 'تعيين للتشغيل',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        assignment_id = response.data['id']
        response = self.client.get(f'/api/vehicles/{self.vehicle.id}/')
        self.assertEqual(response.data['trailer_plate'], 'T360-1')
        self.vehicle.refresh_from_db()
        trailer.refresh_from_db()
        self.assertEqual(self.vehicle.trailer_id, trailer.id)
        self.assertEqual(trailer.status, 'in_journey')

        response = self.client.post(f'/api/vehicles/trailer-assignments/{assignment_id}/release/')
        self.assertEqual(response.status_code, 200)
        self.vehicle.refresh_from_db()
        trailer.refresh_from_db()
        assignment = TrailerAssignment.objects.get(pk=assignment_id)
        self.assertIsNotNone(assignment.released_at)
        self.assertIsNone(self.vehicle.trailer_id)
        response = self.client.get(f'/api/vehicles/{self.vehicle.id}/')
        self.assertIsNone(response.data['trailer_plate'])
        self.assertEqual(trailer.status, 'available')