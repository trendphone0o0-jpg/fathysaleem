import os
import django
from django.utils import timezone
from datetime import timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User, DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.companies.models import Company, Route
from apps.journeys.models import Journey, Leg
from apps.authentication.views import update_driver_accounting

admin = User.objects.create_user(username='admin2', password='adminpass', role='manager', is_staff=True)
branch = Branch.objects.create(name='B2', code='B2', address='addr')
company = Company.objects.create(name='C2', contact_person='cp', phone='01000000000', address='addr')
route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
vehicle = Vehicle.objects.create(plate_number='P2', make='Make', model='M', year=2020, branch=branch, status='ready')
driver = User.objects.create_user(username='drv2', password='drvpass', role='driver')
DriverProfile.objects.create(user=driver, license_number='L200', license_expiry='2030-01-01', hire_date='2020-01-01', status='available')
start = timezone.now().replace(hour=22, minute=0, second=0, microsecond=0)
end = start + timedelta(hours=4)
journey = Journey.objects.create(journey_number='J2026X', driver=driver, vehicle=vehicle, branch=branch, created_by=admin, status='completed', start_date=start, end_date=end)
Leg.objects.create(journey=journey, sequence_number=1, leg_date=start.date(), start_date=start, end_date=end, from_location='A', to_location='B', trip_type='company', company=company, route=route, distance_km=100, salary=500, nollon=0, advance_amount=100, expenses=50, fuel_liters=0, fuel_cost=0, odometer_start=0, odometer_end=1000)

acct = update_driver_accounting(driver, start.year, start.month)
print('total_salary', acct.total_salary)
print('total_night_allowance', acct.total_night_allowance)
print('total_expenses', acct.total_expenses)
print('total_advance', acct.total_advance)
print('total_advances_given', acct.total_advances_given)
print('final_salary', acct.final_salary)
print('day', start.year, start.month)
print('legs count', journey.legs.count())
print('legs year', journey.legs.first().start_date.year, journey.legs.first().start_date.month)
print('journey status', journey.status)
print('accounting id', acct.id)
