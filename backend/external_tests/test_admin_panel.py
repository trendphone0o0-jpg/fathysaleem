import requests

# Test Django admin login (CSRF protected, but let's see)
session = requests.Session()

# First get CSRF token
resp = session.get('http://127.0.0.1:8000/admin/')
print('Admin page status:', resp.status_code)
print('Content length:', len(resp.text))

# Try to login to admin
login_data = {
    'username': 'admin',
    'password': 'admin',
    'csrfmiddlewaretoken': ''  # Would need token
}
resp = session.post('http://127.0.0.1:8000/admin/', data=login_data)
print('Admin login attempt:', resp.status_code)
