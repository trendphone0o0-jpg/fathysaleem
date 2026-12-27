import urllib.request, json

def post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={'Content-Type':'application/json'})
    try:
        resp = urllib.request.urlopen(req, timeout=5)
        return resp.read().decode()
    except urllib.error.HTTPError as e:
        return f'HTTPError {e.code}: {e.read().decode()}'
    except Exception as e:
        return str(e)

if __name__ == '__main__':
    login_url = 'http://127.0.0.1:8000/api/auth/login/'
    credentials = {'username':'admin','password':'admin'}
    print('Logging in...')
    resp = post(login_url, credentials)
    print(resp)
    try:
        data = json.loads(resp)
        token = data.get('token')
        if token:
            print('Token:', token)
            # call maintenance spare parts
            import urllib.request
            url = 'http://127.0.0.1:8000/api/maintenance/maintenance/1/spare-parts/'
            req = urllib.request.Request(url, headers={'Authorization': f'Token {token}'})
            try:
                r = urllib.request.urlopen(req, timeout=5)
                print('Maintenance spare parts status', r.status)
                print(r.read().decode())
            except Exception as e:
                print('Error fetching spare parts with token:', e)
    except Exception as e:
        print('Login response not JSON or failed:', e)
