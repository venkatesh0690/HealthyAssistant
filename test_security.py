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

    def request(self, path, headers=None, data=None):
        connection = http.client.HTTPConnection('localhost', self.port, timeout=5)
        try:
            connection.request('POST' if data is not None else 'GET', path,
                               None if data is None else json.dumps(data), headers or {})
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


if __name__=='__main__':
    unittest.main()
