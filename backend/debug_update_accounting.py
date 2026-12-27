import os
os.environ['DJANGO_SETTINGS_MODULE'] = 'garage.settings'
import django
django.setup()
from apps.authentication.views import update_driver_accounting
from apps.authentication.models import User, DriverProfile
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from apps.vehicles.models import Vehicle
from apps.journeys.models import Journey, Leg
from apps.settings.models import SystemSettings
from django.utils import timezone
from datetime import datetime

# Cleanup any leftover debug objects
User.objects.filter(username__startswith='dbg_admin_').delete()
User.objects.filter(username__startswith='dbg_drv_').delete()
Branch.objects.filter(name__startswith='dbgB').delete()
Company.objects.filter(name__startswith='dbgC').delete()
Vehicle.objects.filter(plate_number__startswith='dbgP').delete()
Journey.objects.filter(journey_number__startswith='DBG_J2026_').delete()

admin = User.objects.create_user(username='dbg_admin_1', password='pass', role='manager', is_staff=True)
branch = Branch.objects.create(name='dbgB1', code='dbgB1', address='addr')
company = Company.objects.create(name='dbgC1', contact_person='cp', phone='01000000000', address='addr')
route = Route.objects.create(company=company, from_location='A', to_location='B', distance_km=100, fixed_salary=500)
vehicle = Vehicle.objects.create(plate_number='dbgP1', make='Make', model='Model', year=2020, branch=branch, status='ready')
driver = User.objects.create_user(username='dbg_drv_1', password='drvpass', role='driver')
DriverProfile.objects.create(user=driver, license_number='L200', license_expiry='2030-01-01', hire_date='2020-01-01', status='available')
start = timezone.make_aware(datetime(2026, 5, 1, 22, 0, 0))
end = timezone.make_aware(datetime(2026, 5, 2, 2, 0, 0))
journey = Journey.objects.create(journey_number='DBG_J2026_1', driver=driver, vehicle=vehicle, branch=branch, created_by=admin, status='completed', start_date=start, end_date=end)
leg = Leg.objects.create(journey=journey, sequence_number=1, leg_date=start.date(), start_date=start, end_date=end, from_location='A', to_location='B', trip_type='company', company=company, route=route, distance_km=100, salary='500.00', nollon='0.00', advance_amount='100.00', expenses='50.00', fuel_liters='0.00', fuel_cost='0.00', odometer_start=1000, odometer_end=1100)
print('journey nights', journey.nights_count)
print('journey night total', journey.night_allowance_total)
legs = Leg.objects.filter(journey__driver=driver, journey__status__in=['completed', 'on_way'], start_date__year=2026, start_date__month=5)
print('legs count', legs.count())
print('legs journey ids', [leg.journey_id for leg in legs])
print('legs values', list(legs.values('id','journey_id','start_date','end_date','salary','advance_amount','expenses')))
journey_ids = set(leg.journey_id for leg in legs)
print('journey_ids set', journey_ids)
journeys = Journey.objects.filter(id__in=journey_ids).prefetch_related('legs', 'advances')
print('journeys count', journeys.count())
for j in journeys:
    print('journey id', j.id, 'night_allowance_total', j.night_allowance_total, 'start', j.start_date, 'end', j.end_date)
acct = update_driver_accounting(driver, 2026, 5)
print('acct total', acct.total_night_allowance)
print('acct final', acct.final_salary)
print('settings rate', SystemSettings.get_settings().night_allowance_rate)
print('acct total_salary', acct.total_salary)
print('acct total_expenses', acct.total_expenses)
print('acct total_advance', acct.total_advance)
print('acct total_advances_given', acct.total_advances_given)
