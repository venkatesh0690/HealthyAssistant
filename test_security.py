"""Defensive regression checks for HealthyAssistant's local trust boundaries."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

from security import validate_record, valid_cookie, session_cookie


class HouseholdBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.path = Path(cls.directory.name) / 'household.db'
        cls.server = subprocess.Popen([sys.executable, 'server.py'], env=dict(os.environ, PORT='0', GROCERY_DB=str(cls.path)),
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        address = urlsplit(cls.server.stdout.readline().split()[1])
        cls.port, cls.token = address.port, address.fragment
        cls.origin = 'http://' + address.netloc

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait()
        cls.server.stdout.close()
        cls.directory.cleanup()

    def request(self, path, headers=None, data=None, method=None):
        connection = http.client.HTTPConnection(urlsplit(self.origin).hostname, self.port, timeout=5)
        try:
            m = method if method is not None else ('POST' if data is not None else 'GET')
            connection.request(m, path,
                               None if data is None else (data if isinstance(data, (str, bytes)) else json.dumps(data)),
                               headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def login(self):
        status, headers, body = self.request('/api/session', {'Authorization':'Bearer '+self.token}, {})
        self.assertEqual(status, 200)
        cookie = headers['Set-Cookie']
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=Strict', cookie)
        self.assertNotIn(self.token.encode(), body)
        return cookie.split(';')[0]

    def test_session_and_origin(self):
        cookie = self.login()
        self.assertEqual(self.request('/api', {'Cookie':cookie})[0], 200)
        for origin in (None,'http://other.invalid','null'):
            headers = {'Cookie':cookie}
            if origin: headers['Origin'] = origin
            self.assertEqual(self.request('/api/diary/catalog', headers, {})[0], 403)
        self.assertEqual(self.request('/api/diary/catalog', {'Cookie':cookie,'Origin':self.origin}, {})[0], 200)

    def test_direct_api_stays_authenticated(self):
        self.assertEqual(self.request('/api')[0],403)
        self.assertEqual(self.request('/api',{'Authorization':'Bearer '+self.token})[0],200)

    def test_host_and_resource_headers(self):
        self.assertEqual(self.request('/', {'Host':'other.invalid'})[0],403)
        status, headers, _ = self.request('/')
        self.assertEqual(status,200)
        self.assertIn("frame-ancestors 'none'",headers['Content-Security-Policy'])
        self.assertEqual(headers['Referrer-Policy'],'no-referrer')
        self.assertEqual(headers['X-Content-Type-Options'],'nosniff')

    def test_ledger_only_writable_by_diary(self):
        status, _, _ = self.request('/api', {'Authorization':'Bearer '+self.token},
                                    {'key':'diary-use/regression','base':0,'value':{}})
        self.assertEqual(status,400)

    def test_numeric_record_fields(self):
        with self.assertRaises(ValueError):
            validate_record('trip/2026-11/rice', {'count':'one','price':0})
        validate_record('trip/2026-11/rice', {'count':1,'price':0})

    def test_session_expiry(self):
        from unittest.mock import patch
        with patch('security.time.time',return_value=100):
            value=session_cookie(b'test')
            self.assertTrue(valid_cookie(b'test',value))
            self.assertFalse(valid_cookie(b'other',value))
        self.assertFalse(valid_cookie(b'test',value))

    @unittest.skipUnless(os.name=='posix','POSIX modes only')
    def test_private_database(self):
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)

    def test_unsupported_http_methods(self):
        for method in ('PUT', 'DELETE', 'PATCH'):
            status, headers, _ = self.request('/', method=method)
            self.assertEqual(status, 405)
            self.assertIn('Allow', headers)

    def test_head_request(self):
        status, headers, body = self.request('/', method='HEAD')
        self.assertEqual(status, 200)
        self.assertEqual(body, b'')
        self.assertIn('Content-Security-Policy', headers)

    def test_oversized_payload_rejection(self):
        cookie = self.login()
        large_body = 'a' * 70000
        status, _, _ = self.request('/api/diary/catalog', {'Cookie': cookie, 'Origin': self.origin, 'Content-Length': str(len(large_body))}, data=large_body)
        self.assertEqual(status, 413)

    def test_malformed_json_rejection(self):
        cookie = self.login()
        status, _, _ = self.request('/api/diary/catalog', {'Cookie': cookie, 'Origin': self.origin}, data='{invalid json')
        self.assertEqual(status, 400)

    def test_path_traversal_rejection(self):
        for malicious in ('/../server.py', '/..%2Fserver.py', '/etc/passwd', '/../'):
            status, _, _ = self.request(malicious)
            self.assertIn(status, (400, 403, 404))

    def test_query_string_in_assets(self):
        status, _, body = self.request('/diary.html?version=1.0')
        self.assertEqual(status, 200)
        self.assertIn(b'Regional meal diary', body)

    def test_sql_injection_defense(self):
        cookie = self.login()
        # Attempt SQL injection through diary action parameter
        status, _, body = self.request('/api/diary/portion', {'Cookie': cookie, 'Origin': self.origin},
                                       {'food': "steamed rice' OR '1'='1", 'unit': "cup'; DROP TABLE records; --"})
        self.assertIn(status, (200, 400))
        # Verify records table was not dropped
        status, _, _ = self.request('/api', {'Cookie': cookie})
        self.assertEqual(status, 200)

    def test_prototype_pollution_keys_rejected(self):
        with self.assertRaises(ValueError):
            validate_record('trip/2026-11/rice', {'count': 1, 'price': 0, '__proto__': {'polluted': True}})
        with self.assertRaises(ValueError):
            validate_record('profile', {'size': 3, 'budget': 12000, 'diet': 'Vegetarian', 'habit': 'Cook at home', 'allergies': [], 'constructor': {}})

    def test_cookie_tampering_rejected(self):
        test_key = b'sample_session_key_32_bytes_len!'
        cookie_val = session_cookie(test_key)
        self.assertTrue(valid_cookie(test_key, cookie_val))
        # Tamper payload
        tampered_payload = '9999999999' + cookie_val[10:]
        self.assertFalse(valid_cookie(test_key, tampered_payload))
        # Tamper signature
        tampered_sig = cookie_val[:-4] + '0000'
        self.assertFalse(valid_cookie(test_key, tampered_sig))
        # Empty/non-string
        self.assertFalse(valid_cookie(test_key, ''))
        self.assertFalse(valid_cookie(test_key, None))


if __name__=='__main__':
    unittest.main()
