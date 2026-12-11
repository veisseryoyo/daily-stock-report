import os
import unittest
from unittest.mock import MagicMock, patch

import script


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self.payload = payload or {}
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise script.requests.HTTPError(str(self.status_code))

    def json(self):
        return self.payload


class ReportTests(unittest.TestCase):
    def env(self, **overrides):
        base = {'FINNHUB_KEY': 'k', 'DISCORD_WEBHOOK': 'https://discord.test/wh'}
        base.update(overrides)
        return patch.dict(os.environ, base, clear=True)

    def test_quote_success(self):
        with self.env(), patch.object(script.requests, 'get', return_value=FakeResponse({'c': 25.0, 'd': 0.5, 'dp': 2.0})) as get:
            self.assertEqual(script.get_stock_data('T'), (25.0, 0.5, 2.0))
            self.assertEqual(get.call_args.kwargs['timeout'], script.TIMEOUT)

    def test_quote_rejects_empty_or_bad_payload(self):
        for payload in ({}, {'c': 0}, {'c': -3, 'd': 0, 'dp': 0}, {'c': 25, 'd': None, 'dp': 0}):
            with self.env(), patch.object(script.requests, 'get', return_value=FakeResponse(payload)):
                with self.assertRaises(ValueError):
                    script.get_stock_data('T')

    def test_quote_http_error_propagates(self):
        with self.env(), patch.object(script.requests, 'get', return_value=FakeResponse(status=500)):
            with self.assertRaises(script.requests.HTTPError):
                script.get_stock_data('T')

    def test_missing_keys_fail_fast(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                script.get_stock_data('T')
            with self.assertRaises(RuntimeError):
                script.send_to_discord('x')

    def test_message_math(self):
        msg = script.build_message('T', 24, 25.0, 0.5, 2.0, today='11/12/2026')
        self.assertIn('דוח יומי: T (11/12/2026)', msg)
        self.assertIn('$600.00', msg)
        self.assertIn('$12.00', msg)
        self.assertIn('🚀', msg)
        self.assertNotIn('🚀', script.build_message('T', 24, 25.0, -0.5, -2.0, today='11/12/2026'))

    def test_main_no_send_when_quote_fails(self):
        with self.env(), patch.object(script, 'get_stock_data', side_effect=ValueError), \
             patch.object(script, 'send_to_discord') as send:
            self.assertEqual(script.main(), 1)
            send.assert_not_called()

    def test_main_reports_discord_failure(self):
        with self.env(), patch.object(script, 'get_stock_data', return_value=(25.0, 0.5, 2.0)), \
             patch.object(script, 'send_to_discord', side_effect=script.requests.HTTPError('500')):
            self.assertEqual(script.main(), 1)

    def test_main_success(self):
        with self.env(REPORT_SYMBOL='T', REPORT_SHARES='24'), \
             patch.object(script, 'get_stock_data', return_value=(25.0, 0.5, 2.0)), \
             patch.object(script, 'send_to_discord') as send:
            self.assertEqual(script.main(), 0)
            self.assertEqual(send.call_count, 1)

    def test_bad_share_count(self):
        with self.env(REPORT_SHARES='abc'):
            self.assertEqual(script.main(), 1)


if __name__ == '__main__':
    unittest.main()
