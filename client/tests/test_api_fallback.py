"""The official server's workers.dev name not answering (some ISPs and firewalls block *.workers.dev: Discord "Can't
connect Steam account", 23 Dec 2026): the app tries acrdaily.com, the same Worker, and keeps it once it answers."""
import io
import json
import unittest
import urllib.error
from unittest import mock

from acr_daily import api as api_mod

WORKER = 'https://acr-daily.acr-daily-server.workers.dev'


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener(blocked):
    """urlopen where the hosts in blocked time out; the rest answer {"ok": host}."""
    seen = []

    def urlopen(req, timeout=None):
        seen.append(req.full_url)
        host = req.full_url.split('/')[2]
        if host in blocked:
            raise urllib.error.URLError('timed out')
        return Resp(json.dumps({'ok': host}).encode())
    return urlopen, seen


class Fallback(unittest.TestCase):
    def setUp(self):
        api_mod.Api._use_site, api_mod.Api._site_failed = False, 0.0
        self.addCleanup(setattr, api_mod.Api, '_use_site', False)
        self.addCleanup(setattr, api_mod.Api, '_site_failed', 0.0)
        self.a = api_mod.Api({'server': WORKER})

    def test_workers_dev_blocked_goes_to_acrdaily_and_stays(self):
        urlopen, seen = opener({'acr-daily.acr-daily-server.workers.dev'})
        with mock.patch('urllib.request.urlopen', urlopen):
            self.assertEqual(self.a._req('POST', '/auth/exchange', {'code': 'x'}), {'ok': 'acrdaily.com'})
            self.assertEqual(self.a.base, 'https://acrdaily.com')
            self.assertEqual(self.a._req('GET', '/api/version'), {'ok': 'acrdaily.com'})
        self.assertEqual(seen, [WORKER + '/auth/exchange', 'https://acrdaily.com/auth/exchange',
                                'https://acrdaily.com/api/version'])

    def test_both_down_no_second_try_for_a_while(self):
        urlopen, seen = opener({'acr-daily.acr-daily-server.workers.dev', 'acrdaily.com'})
        with mock.patch('urllib.request.urlopen', urlopen):
            with self.assertRaises(api_mod.ApiError) as e:
                self.a._req('GET', '/api/version')
            self.assertTrue(e.exception.unreachable)
            self.assertEqual(self.a.base, WORKER)
            with self.assertRaises(api_mod.ApiError):
                self.a._req('GET', '/api/version')
        self.assertEqual(seen, [WORKER + '/api/version', 'https://acrdaily.com/api/version', WORKER + '/api/version'])

    def test_switched_by_another_request_while_waiting(self):
        urlopen, seen = opener({'acr-daily.acr-daily-server.workers.dev'})

        def slow(req, timeout=None):                      # (another request switches while the sign-in still waits)
            if req.full_url == WORKER + '/auth/exchange':
                self.assertEqual(self.a._req('GET', '/api/version'), {'ok': 'acrdaily.com'})
            return urlopen(req, timeout)
        with mock.patch('urllib.request.urlopen', slow):
            self.assertEqual(self.a._req('POST', '/auth/exchange', {'code': 'x'}), {'ok': 'acrdaily.com'})
        self.assertEqual(self.a.base, 'https://acrdaily.com')
        self.assertEqual(seen[-1], 'https://acrdaily.com/auth/exchange')

    def test_http_error_is_an_answer(self):
        def urlopen(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, 'nf', {}, io.BytesIO(b'{"error":"no"}'))
        with mock.patch('urllib.request.urlopen', urlopen):
            with self.assertRaises(api_mod.ApiError) as e:
                self.a._req('GET', '/api/x')
        self.assertEqual(e.exception.code, 404)
        self.assertFalse(api_mod.Api._use_site)

    def test_own_server_never_switched(self):
        a = api_mod.Api({'server': 'http://127.0.0.1:8787'})
        urlopen, seen = opener({'127.0.0.1:8787'})
        with mock.patch('urllib.request.urlopen', urlopen):
            with self.assertRaises(api_mod.ApiError):
                a._req('GET', '/api/version')
        self.assertEqual(seen, ['http://127.0.0.1:8787/api/version'])


if __name__ == '__main__':
    unittest.main()
