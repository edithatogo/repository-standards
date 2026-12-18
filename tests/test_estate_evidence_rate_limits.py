"""A shared bounded capture stops requesting after an observed GitHub rate limit."""
from __future__ import annotations

import io
import json
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from threading import Event
from unittest.mock import Mock, call, patch

import estate_evidence as e


def headers(values):
    result = Message()
    for key, value in values.items():
        result[key] = value
    return result


def http_error(status, values=None, body=None):
    return urllib.error.HTTPError('https://api.github.com/repos/owner/example', status,
                                  'sensitive-remote-message', headers(values or {}),
                                  io.BytesIO(json.dumps(body or {}).encode()))


class Response(io.BytesIO):
    status = 200

    def __init__(self, value, values=None):
        super().__init__(json.dumps(value).encode())
        self.headers = headers(values or {})


class RateLimitTests(unittest.TestCase):
    def api(self):
        api = e.API('synthetic-only')
        api._opener = Mock()
        return api

    def test_rate_signal_stops_this_request_and_all_later_endpoints_without_sleep(self):
        cases = ((429, {}, {}),
                 (429, {'retry-after': '3600'}, {}),
                 (403, {'x-ratelimit-remaining': '0', 'x-ratelimit-reset': '9999999999'}, {}),
                 (403, {'retry-after': '120', 'x-ratelimit-remaining': '300'}, {}),
                 (403, {}, {'message': 'You have exceeded a secondary rate limit. Please wait.'}),
                 (403, {}, {'message': 'API rate limit exceeded for a synthetic fixture.'}))
        for status, values, body in cases:
            with self.subTest(status=status, values=values):
                api = self.api()
                api._opener.open.side_effect = http_error(status, values, body)
                with patch.object(e.time, 'sleep') as sleep:
                    first = api.get('/repos/owner/example')
                    second = api.get('/repos/owner/another')
                    third = api.request('PATCH', '/repos/owner/example/issues/1', {'body': 'fixture'})
                self.assertEqual(first.status, status)
                self.assertEqual([first.reason, second.reason, third.reason], ['rate_limited'] * 3)
                self.assertEqual(api._opener.open.call_count, 1)
                self.assertEqual(api.requests, 1)
                sleep.assert_not_called()
                self.assertNotIn('sensitive', repr(first))
                self.assertNotIn('synthetic-only', repr(second))

    def test_success_with_zero_remaining_preserves_that_observation_and_holds_followups(self):
        api = self.api()
        api._opener.open.return_value = Response({'id': 1}, {'x-ratelimit-remaining': '0'})
        first = api.get('/repos/owner/example')
        second = api.get('/repos/owner/another')
        self.assertEqual((first.status, first.value, first.reason), (200, {'id': 1}, None))
        self.assertEqual(second.reason, 'rate_limited')
        self.assertEqual(api._opener.open.call_count, 1)

    def test_permission_only_403_does_not_poison_the_rest_of_the_capture(self):
        api = self.api()
        api._opener.open.side_effect = [http_error(403, body={'message': 'Resource not accessible by integration'}),
                                       Response({'id': 2})]
        with patch.object(e.time, 'sleep') as sleep:
            first = api.get('/repos/owner/example/branches/main/protection')
            second = api.get('/repos/owner/another')
        self.assertEqual(first.reason, 'http_403')
        self.assertEqual(second.value, {'id': 2})
        self.assertEqual(api._opener.open.call_count, 2)
        sleep.assert_not_called()

    def test_transient_server_errors_retain_their_bounded_retry_and_recovery(self):
        api = self.api()
        api._opener.open.side_effect = [http_error(500), http_error(502), Response({'id': 1})]
        with patch.object(e.time, 'sleep') as sleep:
            result = api.get('/repos/owner/example')
        self.assertEqual(result.value, {'id': 1})
        self.assertEqual(api._opener.open.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(1), call(2)])

    def test_repeated_server_error_stays_a_failure_and_does_not_set_a_rate_hold(self):
        api = self.api()
        api._opener.open.side_effect = [http_error(503) for _ in range(4)] + [Response({'id': 2})]
        with patch.object(e.time, 'sleep') as sleep:
            result = api.get('/repos/owner/example')
            recovered = api.get('/repos/owner/another')
        self.assertEqual(result.reason, 'http_503')
        self.assertEqual(recovered.value, {'id': 2})
        self.assertEqual(api._opener.open.call_count, 5)
        self.assertEqual(sleep.call_args_list, [call(1), call(2), call(4)])

    def test_the_hold_is_shared_by_all_capture_workers(self):
        api = self.api()
        api._opener.open.side_effect = http_error(429)
        with patch.object(e.time, 'sleep') as sleep:
            api.get('/repos/owner/example')
            with ThreadPoolExecutor(max_workers=4) as executor:
                results = list(executor.map(api.get, [f'/repos/owner/repo-{index}' for index in range(16)]))
        self.assertTrue(all(result.reason == 'rate_limited' for result in results))
        self.assertEqual(api._opener.open.call_count, 1)
        sleep.assert_not_called()

    def test_an_already_inflight_server_error_cannot_retry_after_another_worker_sets_the_hold(self):
        api = self.api()
        entered, limited = Event(), Event()

        def open_response(request, timeout):
            if request.full_url.endswith('/inflight'):
                entered.set()
                self.assertTrue(limited.wait(2), 'fixture failed to release the inflight response')
                raise http_error(503)
            raise http_error(429)

        api._opener.open.side_effect = open_response
        with patch.object(e.time, 'sleep') as sleep, ThreadPoolExecutor(max_workers=2) as executor:
            pending = executor.submit(api.get, '/repos/owner/inflight')
            self.assertTrue(entered.wait(2))
            try:
                self.assertEqual(api.get('/repos/owner/limited').reason, 'rate_limited')
            finally:
                limited.set()
            self.assertEqual(pending.result(timeout=2).reason, 'rate_limited')
        self.assertEqual(api._opener.open.call_count, 2)
        sleep.assert_not_called()

    def test_partial_pages_keep_observed_rows_but_never_claim_complete_after_rate_limit(self):
        api = self.api()
        api._opener.open.side_effect = [Response([{'id': 1}], {'Link': '<https://api.github.com/next>; rel="next"'}),
                                       http_error(429)]
        with patch.object(e.time, 'sleep'):
            result = e.pages(api, '/repos/owner/example/rulesets')
        self.assertEqual(result.items, [{'id': 1}])
        self.assertFalse(result.complete)
        self.assertEqual(result.problems, ['rate_limited'])
        self.assertEqual(api.get('/repos/owner/another').reason, 'rate_limited')
        self.assertEqual(api._opener.open.call_count, 2)


if __name__ == '__main__':
    unittest.main()
