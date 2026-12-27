import requests

resp = requests.options('http://127.0.0.1:8000/api/auth/login/')
print('OPTIONS status:', resp.status_code)
print('All headers:')
for k, v in resp.headers.items():
    print(f'  {k}: {v}')
