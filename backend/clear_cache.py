import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'garage.settings')
django.setup()

# Clear all compiled Python files
import subprocess
result = subprocess.run(['find', '.', '-name', '__pycache__', '-type', 'd'], 
                       capture_output=True, text=True)
dirs = result.stdout.strip().split('\n')
for d in dirs:
    if d:
        subprocess.run(['rm', '-rf', d])
        print(f'Removed: {d}')

print('\nCache cleared. Restart Django server to see changes.')
