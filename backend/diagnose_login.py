import requests
import json

print("=== FULL DIAGNOSTICS ===\n")

# 1. Check backend directly
print("1. Backend direct (127.0.0.1:8000):")
r = requests.post('http://127.0.0.1:8000/api/auth/login/',
                  json={'username':'admin','password':'admin'})
print(f"   Status: {r.status_code}")
print(f"   Body: {r.text[:200]}")

# 2. Check via frontend proxy
print("\n2. Frontend proxy (localhost:3000):")
r = requests.post('http://localhost:3000/api/auth/login/',
                  json={'username':'admin','password':'admin'})
print(f"   Status: {r.status_code}")
print(f"   Body: {r.text[:200]}")

# 3. Check CORS headers on direct
print("\n3. CORS check on direct:")
r = requests.options('http://127.0.0.1:8000/api/auth/login/')
print(f"   OPTIONS status: {r.status_code}")
for k,v in r.headers.items():
    if 'access' in k.lower():
        print(f"   {k}: {v}")

# 4. Check frontend dev server response
print("\n4. Frontend dev server status:")
try:
    r = requests.get('http://localhost:3000/', timeout=3)
    print(f"   Frontend root: {r.status_code}")
except Exception as e:
    print(f"   Error: {e}")
