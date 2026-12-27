import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

from apps.branches.models import Branch
from apps.spare_parts.models import Warehouse

branches = Branch.objects.all()
print("الفروع الموجودة:")
for b in branches:
    print(f"  - {b.name}")

print("\nالمخازن الموجودة:")
for w in Warehouse.objects.all():
    print(f"  - {w.name} (الفرع: {w.branch.name})")
