from apps.authentication.models import User
from apps.vehicles.models import Vehicle
from apps.branches.models import Branch
from apps.companies.models import Company, Route
from apps.journeys.serializers import CreateJourneySerializer
from rest_framework.test import APIRequestFactory

# Prefer a user who has a DriverProfile
from apps.authentication.models import DriverProfile
dp = DriverProfile.objects.filter(status='available').first()
u = dp.user if dp else User.objects.filter(is_staff=True).first()
if not u:
    print('No suitable user found')
else:
    # Select a vehicle with a status that indicates availability
    v = Vehicle.objects.exclude(status__in=['in_journey', 'maintenance', 'retired']).first()
    b = Branch.objects.first()
    c = Company.objects.first()
    r = Route.objects.filter(company=c).first() if c else None
    if not (v and b and c and r):
        print('Missing fixture: vehicle, branch, company, or route')
    else:
        factory = APIRequestFactory()
        req = factory.post('/')
        req.user = u
        data = {'driver': u.id, 'vehicle': v.id, 'branch': b.id, 'company': c.id, 'route': r.id}
        s = CreateJourneySerializer(data=data, context={'request': req})
        valid = s.is_valid()
        print('is_valid=', valid)
        print('errors=', s.errors)
        if valid:
            j = s.save()
            print('created', j.id, j.journey_number)
