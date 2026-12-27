"""
A lightweight shim so tests that call `import requests` and target
http://127.0.0.1:8000/... will be routed to Django's test Client
when running under the test runner (manage.py test).

If the URL host is not localhost, delegates to the real `requests`.
This avoids having to change many external test files.
"""
from urllib.parse import urlparse

# Try to import the system `requests` package from site-packages, not the
# local shim file. Temporarily remove the project root from `sys.path`
# so Python resolves the real installed package.
import importlib
import sys
import os

_real_requests = None
_this_dir = os.path.abspath(os.path.dirname(__file__))
_project_root = os.path.abspath(os.path.join(_this_dir, '..'))
_saved_sys_path = list(sys.path)
# Search sys.path for an installed `requests` package directory outside the project root
_found = None
for p in sys.path:
    try:
        ap = os.path.abspath(p)
    except Exception:
        continue
    if ap == _project_root:
        continue
    candidate = os.path.join(ap, 'requests')
    if os.path.isdir(candidate):
        init_py = os.path.join(candidate, '__init__.py')
        if os.path.exists(init_py):
            _found = init_py
            _found_pkg_dir = ap
            break

if _found:
    # Load the installed requests package from its file location under a private name
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('_real_requests_pkg', _found)
        module = importlib.util.module_from_spec(spec)
        sys.modules['_real_requests_pkg'] = module
        spec.loader.exec_module(module)
        _real_requests = module
    except Exception:
        _real_requests = None
else:
    _real_requests = None

# restore sys.path (no-op if we didn't modify it)
sys.path = _saved_sys_path


class SimpleResponse:
    def __init__(self, status_code, content, headers=None):
        self.status_code = status_code
        self._content = content or b''
        self.headers = headers or {}

    @property
    def ok(self):
        return 200 <= int(self.status_code) < 400

    @property
    def text(self):
        try:
            return self._content.decode('utf-8')
        except Exception:
            return str(self._content)

    def json(self):
        import json
        return json.loads(self.text)


def options(url, **kwargs):
    return request('options', url, **kwargs)


def head(url, **kwargs):
    return request('head', url, **kwargs)


def _is_localhost(url):
    p = urlparse(url)
    host = p.hostname or ''
    return host in ('127.0.0.1', 'localhost')


def _call_django_client(method, url, **kwargs):
    # Import Django test client lazily to avoid startup cost outside tests
    from django.test import Client
    from django.conf import settings

    client = Client()
    p = urlparse(url)
    path = p.path or '/'
    if p.query:
        path = path + '?' + p.query

    # requests usually sends json via json=, map to content-type
    data = kwargs.get('data')
    json_data = kwargs.get('json')
    headers = kwargs.get('headers') or {}

    content_type = headers.get('Content-Type') or headers.get('content-type')
    if json_data is not None:
        import json
        body = json.dumps(json_data)
        content_type = content_type or 'application/json'
    elif data is not None:
        body = data
    else:
        body = None

    # Django test client methods: get/post/patch/delete
    method = method.lower()
    func = getattr(client, method)

    if body is not None:
        # send raw body if provided
        response = func(path, data=body, content_type=content_type, **{
            k: v for k, v in headers.items() if k.lower() not in ('content-type',)
        })
    else:
        response = func(path, **{
            k: v for k, v in headers.items() if k.lower() not in ('content-type',)
        })

    # Build SimpleResponse
    return SimpleResponse(response.status_code, getattr(response, 'content', b''), headers=response.headers)


def request(method, url, **kwargs):
    if _is_localhost(url):
        return _call_django_client(method, url, **kwargs)
    if _real_requests:
        return _real_requests.request(method, url, **kwargs)
    raise RuntimeError('requests not available')


def get(url, **kwargs):
    return request('get', url, **kwargs)


def post(url, **kwargs):
    return request('post', url, **kwargs)


def put(url, **kwargs):
    return request('put', url, **kwargs)


def patch(url, **kwargs):
    return request('patch', url, **kwargs)


def delete(url, **kwargs):
    return request('delete', url, **kwargs)


# If the real requests module is available, expose commonly-used
# attributes so downstream libraries (e.g. rest_framework.test)
# can access `requests.packages`, `Session`, etc.
if _real_requests:
    try:
        packages = _real_requests.packages
    except Exception:
        # Fallback: try to expose urllib3._collections so DRF can access
        try:
            import urllib3
            import types
            packages = types.SimpleNamespace(urllib3=types.SimpleNamespace(_collections=getattr(urllib3, '_collections', None)))
        except Exception:
            packages = None
    try:
        Session = _real_requests.Session
    except Exception:
        Session = None
    try:
        exceptions = _real_requests.exceptions
    except Exception:
        exceptions = None


def __getattr__(name: str):
    # Delegate unknown attributes to the real requests package when possible.
    if _real_requests:
        val = getattr(_real_requests, name, None)
        if val is not None:
            return val
    raise AttributeError(name)
