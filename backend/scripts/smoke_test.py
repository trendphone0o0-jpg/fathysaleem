import urllib.request

def fetch(url):
    try:
        resp = urllib.request.urlopen(url, timeout=5)
        print(f"URL: {url} STATUS: {resp.status}")
        body = resp.read().decode(errors='replace')
        print(body[:2000])
    except Exception as e:
        print(f"URL: {url} ERROR: {e}")

if __name__ == '__main__':
    fetch('http://127.0.0.1:8000/')
    print('\n---\n')
    fetch('http://127.0.0.1:8000/api/maintenance/maintenance/1/spare-parts/')
