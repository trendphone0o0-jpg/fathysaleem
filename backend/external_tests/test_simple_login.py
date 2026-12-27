import requests

# Test login with same headers as browser would send
headers = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
}

resp = requests.post('http://127.0.0.1:8000/api/auth/login/',
                     json={'username': 'admin', 'password': 'admin'},
                     headers=headers)
print('Status:', resp.status_code)
print('Response:', resp.text[:300])
