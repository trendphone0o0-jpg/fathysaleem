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

admin = User.objects.create_user(username='admin3', password='adminpass', role='manager', is_staff=True)
branch = Branch.objects.create(name='B3', code='B3', address='addr')
company = Company.objects.create(name='C3', contact_person='cp', phone='01000000000', address='addr')
route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
vehicle = Vehicle.objects.create(plate_number='P3', make='Make', model='M', year=2020, branch=branch, status='ready')
driver = User.objects.create_user(username='drv3', password='drvpass', role='driver')
DriverProfile.objects.create(user=driver, license_number='L300', license_expiry='2030-01-01', hire_date='2020-01-01', status='available')
start = timezone.now().replace(hour=22, minute=0, second=0, microsecond=0)
end = start + timedelta(hours=4)
journey = Journey.objects.create(journey_number='J2026Y', driver=driver, vehicle=vehicle, branch=branch, created_by=admin, status='completed', start_date=start, end_date=end)
leg = Leg.objects.create(
    journey=journey,
    sequence_number=1,
    leg_date=start.date(),
    start_date=start,
    end_date=end,
    from_location='A',
    to_location='B',
    trip_type='company',
    company=company,
    route=route,
    distance_km=100,
    salary=500,
    nollon=0,
    advance_amount=100,
    expenses=50,
    fuel_liters=0,
    fuel_cost=0,
    odometer_start=0,
    odometer_end=1000
)
print('leg start_date', leg.start_date, type(leg.start_date))
print('leg start_date year/month', leg.start_date.year, leg.start_date.month)

from apps.journeys.models import Leg as Leg2
legs = Leg2.objects.filter(journey__driver=driver, journey__status__in=['completed', 'on_way'], start_date__year=start.year, start_date__month=start.month)
print('query count', legs.count())
print('query sql', legs.query)
print('query values', list(legs.values('id', 'salary', 'advance_amount', 'expenses', 'start_date')))

acct = update_driver_accounting(driver, start.year, start.month)
print('acct total_salary', acct.total_salary)
print('acct total_night_allowance', acct.total_night_allowance)
print('acct total_expenses', acct.total_expenses)
print('acct total_advance', acct.total_advance)
print('acct total_advances_given', acct.total_advances_given)
print('acct final_salary', acct.final_salary)
