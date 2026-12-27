import requests

# Simulate browser request with Origin header (CORS preflight)
headers = {
    'Content-Type': 'application/json',
    'Origin': 'http://localhost:3000',
    'Referer': 'http://localhost:3000/',
}

resp = requests.post('http://127.0.0.1:8000/api/auth/login/',
                     json={'username': 'admin', 'password': 'admin'},
                     headers=headers)
print('Status:', resp.status_code)
print('Response:', resp.text[:500])

# Check CORS headers in response
print('\nCORS headers in response:')
for k, v in resp.headers.items():
    if 'access' in k.lower():
        print(f'  {k}: {v}')
