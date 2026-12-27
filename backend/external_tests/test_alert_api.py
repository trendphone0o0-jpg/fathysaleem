import os
import django
import json

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from rest_framework.test import APIRequestFactory, force_authenticate
from django.contrib.auth import get_user_model
from apps.settings.views import get_oil_alerts
from apps.settings.models import VehicleOilLevel

User = get_user_model()

# إنشاء مستخدم اختبار
user, _ = User.objects.get_or_create(username='testuser')

# إنشاء request factory
factory = APIRequestFactory()

# إنشاء GET request
request = factory.get('/api/settings/oil-alerts/')
force_authenticate(request, user=user)

# استدعاء الـ view
print("🔍 اختبار get_oil_alerts endpoint...\n")
response = get_oil_alerts(request)

print(f"Status Code: {response.status_code}")
print(f"Response Data:")
print(json.dumps(response.data, ensure_ascii=False, indent=2))

# تحقق من النتائج
if response.status_code == 200:
    data = response.data
    print(f"\n✅ النتيجة:")
    print(f"  - إجمالي التنبيهات: {data.get('total', 0)}")
    print(f"  - تنبيهات حرجة: {data.get('critical_count', 0)}")
    print(f"  - تنبيهات تحذير: {data.get('warning_count', 0)}")
    print(f"  - عدد التنبيهات المرجعة: {len(data.get('alerts', []))}")
else:
    print(f"\n❌ خطأ: {response.data}")
