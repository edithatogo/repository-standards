"""Behavioral contracts for the estate client's retry/refusal paths."""

import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import audit_estate_conformance as audit


class EstateRequestRetryTests(unittest.TestCase):
    def error(self, code: int, headers: dict[str, str] | None = None) -> HTTPError:
        error = HTTPError("https://example.invalid", code, "fixture", headers or {}, None)
        self.addCleanup(error.close)
        return error

    def test_tolerated_response_is_not_retried(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=self.error(404)), \
             patch.object(audit.time, "sleep") as sleep:
            self.assertIsNone(client.get("/fixture"))
        sleep.assert_not_called()
        self.assertEqual(client.metrics, {"requests": 1, "retries": 0, "tolerated_errors": 1})

    def test_fail_fast_permission_denial_never_sleeps(self) -> None:
        client = audit.GitHub("")
        error = self.error(403)
        with patch.object(audit, "urlopen", side_effect=error), \
             patch.object(audit.time, "sleep") as sleep:
            with self.assertRaises(HTTPError) as raised:
                client.get("/fixture", tolerated={404}, fail_fast={403})
        self.assertIs(raised.exception, error)
        sleep.assert_not_called()
        self.assertEqual(client.metrics, {"requests": 1, "retries": 0, "tolerated_errors": 0})

    def test_retriable_server_error_uses_exponential_backoff(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=[
            self.error(503), io.BytesIO(b'{"ok": true}')
        ]), patch.object(audit.time, "sleep") as sleep:
            self.assertEqual(client.get("/fixture"), {"ok": True})
        sleep.assert_called_once_with(1)
        self.assertEqual(client.metrics, {"requests": 2, "retries": 1, "tolerated_errors": 0})

    def test_retry_after_is_capped_and_preserves_existing_metric_semantics(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=[
            self.error(429, {"Retry-After": "120"}), io.BytesIO(b'{}')
        ]), patch.object(audit.time, "sleep") as sleep:
            self.assertEqual(client.get("/fixture"), {})
        sleep.assert_called_once_with(60)
        self.assertEqual(client.metrics, {"requests": 2, "retries": 0, "tolerated_errors": 0})

    def test_timeout_is_retried(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=[
            TimeoutError(), io.BytesIO(b'{}')
        ]), patch.object(audit.time, "sleep") as sleep:
            self.assertEqual(client.get("/fixture"), {})
        sleep.assert_called_once_with(1)
        self.assertEqual(client.metrics, {"requests": 2, "retries": 1, "tolerated_errors": 0})

    def test_exhaustion_stops_after_four_attempts(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=self.error(503)), \
             patch.object(audit.time, "sleep") as sleep:
            with self.assertRaises(HTTPError):
                client.get("/fixture")
        self.assertEqual([call.args for call in sleep.call_args_list], [(1,), (2,), (4,)])
        self.assertEqual(client.metrics, {"requests": 4, "retries": 3, "tolerated_errors": 0})

    def test_nonretriable_error_is_preserved(self) -> None:
        client = audit.GitHub("")
        with patch.object(audit, "urlopen", side_effect=self.error(401)), \
             patch.object(audit.time, "sleep") as sleep:
            with self.assertRaises(HTTPError):
                client.get("/fixture")
        sleep.assert_not_called()
        self.assertEqual(client.metrics["requests"], 1)


if __name__ == "__main__":
    unittest.main()
