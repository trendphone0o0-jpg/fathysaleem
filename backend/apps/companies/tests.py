from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.companies.models import Company, Route


class RouteListVisibilityTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='route-list-test', password='pass')
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.company = Company.objects.create(
            name='Route List Test Company',
            contact_person='Test User',
            address='Test address',
        )

    def create_route(self, index, is_active=True):
        return Route.objects.create(
            company=self.company,
            from_location=f'Origin {index}',
            to_location=f'Destination {index}',
            distance_km=10 + index,
            fixed_salary=100,
            is_active=is_active,
        )

    def test_unfiltered_route_list_includes_inactive_routes(self):
        active_route = self.create_route(1)
        inactive_route = self.create_route(2, is_active=False)

        response = self.client.get('/api/companies/routes/')

        self.assertEqual(response.status_code, 200)
        returned_ids = {route['id'] for route in response.data['results']}
        self.assertEqual(returned_ids, {active_route.id, inactive_route.id})

    def test_unfiltered_route_list_paginates_all_routes(self):
        for index in range(26):
            self.create_route(index)

        response = self.client.get('/api/companies/routes/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 26)
        self.assertEqual(len(response.data['results']), 20)
        self.assertIsNotNone(response.data['next'])
