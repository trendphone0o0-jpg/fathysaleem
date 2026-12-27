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
from django.utils import timezone as django_timezone
from datetime import datetime, timezone as dt_timezone

admin = User.objects.create_user(username='admin4', password='adminpass', role='manager', is_staff=True)
branch = Branch.objects.create(name='B4', code='B4', address='addr')
company = Company.objects.create(name='C4', contact_person='cp', phone='01000000000', address='addr')
route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
vehicle = Vehicle.objects.create(plate_number='P4', make='Make', model='M', year=2020, branch=branch, status='ready')
driver = User.objects.create_user(username='drv4', password='drvpass', role='driver')
DriverProfile.objects.create(user=driver, license_number='L400', license_expiry='2030-01-01', hire_date='2020-01-01', status='available')
start = timezone.localtime(timezone.now()).replace(hour=22, minute=0, second=0, microsecond=0)
end = start + timedelta(hours=4)
journey = Journey.objects.create(journey_number='J2026Z', driver=driver, vehicle=vehicle, branch=branch, created_by=admin, status='completed', start_date=start, end_date=end)
leg = Leg.objects.create(journey=journey, sequence_number=1, leg_date=start.date(), start_date=start, end_date=end, from_location='A', to_location='B', trip_type='company', company=company, route=route, distance_km=100, salary=500, nollon=0, advance_amount=100, expenses=50, fuel_liters=0, fuel_cost=0, odometer_start=0, odometer_end=1000)

print('leg.start_date', leg.start_date, repr(leg.start_date), type(leg.start_date))
print('leg.start_date tzname', leg.start_date.tzname())

year = leg.start_date.year
month = leg.start_date.month
print('year month', year, month)

# compute month boundaries
month_start = datetime(year=year, month=month, day=1, tzinfo=django_timezone.get_current_timezone())
if month == 12:
    next_month_start = datetime(year=year+1, month=1, day=1, tzinfo=django_timezone.get_current_timezone())
else:
    next_month_start = datetime(year=year, month=month+1, day=1, tzinfo=django_timezone.get_current_timezone())
print('month_start', month_start, month_start.utcoffset())
print('next_month_start', next_month_start, next_month_start.utcoffset())
print('month_start UTC', month_start.astimezone(dt_timezone.utc))
print('next_month_start UTC', next_month_start.astimezone(dt_timezone.utc))

legs = Leg.objects.filter(journey__driver=driver, journey__status__in=['completed','on_way'], start_date__gte=month_start.astimezone(dt_timezone.utc), start_date__lt=next_month_start.astimezone(dt_timezone.utc))
print('query count', legs.count())
print('query sql', legs.query)
print('query leg ids', list(legs.values_list('id', flat=True)))

acct = update_driver_accounting(driver, year, month)
print('acct totals', acct.total_salary, acct.total_expenses, acct.total_advance, acct.final_salary)
