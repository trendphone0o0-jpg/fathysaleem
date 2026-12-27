import os
import django
from django.utils import timezone
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.authentication.models import User, DriverProfile
from apps.branches.models import Branch
from apps.vehicles.models import Vehicle
from apps.companies.models import Company, Route
from apps.journeys.models import Journey, Leg
from apps.authentication.views import update_driver_accounting

# Clean up any existing temporary objects
User.objects.filter(username__startswith='dbg_acc_').delete()
Branch.objects.filter(name__startswith='dbg_acc_').delete()
Company.objects.filter(name__startswith='dbg_acc_').delete()
Vehicle.objects.filter(plate_number__startswith='dbg_acc_').delete()
Journey.objects.filter(journey_number__startswith='DBG_ACC_').delete()

admin = User.objects.create_user(username='dbg_acc_admin', password='pass', role='manager', is_staff=True)
branch = Branch.objects.create(name='dbg_acc_branch', code='DBG', address='addr')
company = Company.objects.create(name='dbg_acc_company', contact_person='cp', phone='01000000000', address='addr')
route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
vehicle = Vehicle.objects.create(plate_number='dbg_acc_1', make='Make', model='Model', year=2020, branch=branch, status='ready')
driver = User.objects.create_user(username='dbg_acc_driver', password='drvpass', role='driver')
DriverProfile.objects.create(user=driver, license_number='L500', license_expiry='2030-01-01', hire_date='2020-01-01', status='available')

start = timezone.localtime(timezone.now()).replace(hour=22, minute=0, second=0, microsecond=0)
end = start + timedelta(hours=4)
journey = Journey.objects.create(journey_number='DBG_ACC_1', driver=driver, vehicle=vehicle, branch=branch, created_by=admin, status='on_way', start_date=start, end_date=end)
leg = Leg.objects.create(
    journey=journey,
    sequence_number=1,
    leg_date=start.date(),
    start_date=start,
    end_date=end,
    from_location='Cairo',
    to_location='Giza',
    trip_type='company',
    company=company,
    route=route,
    distance_km=120,
    salary=500,
    nollon=50,
    advance_amount=100,
    expenses=50,
    fuel_liters=0,
    fuel_cost=0,
    odometer_start=1000,
    odometer_end=1120,
)

print('journey status', journey.status)
print('journey start_date', journey.start_date, journey.start_date.tzinfo)
print('leg start_date', leg.start_date, leg.start_date.tzinfo)
print('local start_date', timezone.localtime(leg.start_date))
print('local year month', timezone.localtime(leg.start_date).year, timezone.localtime(leg.start_date).month)

acct = update_driver_accounting(driver, timezone.localtime(leg.start_date).year, timezone.localtime(leg.start_date).month)
print('acct id', acct.id)
print('acct driver', acct.driver.username)
print('acct year month', acct.year, acct.month)
print('acct total_salary', acct.total_salary)
print('acct total_expenses', acct.total_expenses)
print('acct total_advance', acct.total_advance)
print('acct total_night_allowance', acct.total_night_allowance)
print('acct total_advances_given', acct.total_advances_given)
print('acct final_salary', acct.final_salary)

# Print leg filter details
from apps.authentication.views import Leg as LegModel
all_legs = list(Leg.objects.filter(journey__driver=driver, journey__status__in=['completed', 'on_way']).select_related('journey'))
print('all_legs count', len(all_legs))
for l in all_legs:
    print('leg', l.id, l.start_date, l.start_date.tzinfo, timezone.localtime(l.start_date).year, timezone.localtime(l.start_date).month, l.salary, l.expenses, l.advance_amount)
