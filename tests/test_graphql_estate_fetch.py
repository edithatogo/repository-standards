"""Batch transport must not turn unavailable workflow evidence into absence."""

import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import audit_estate_conformance as audit


# Keep the transport boundary testable with either supported import spelling.
TRANSPORT = audit if hasattr(audit, "urlopen") else audit.urllib.request


def response(body):
    return io.BytesIO(json.dumps(body).encode())


def blob(text):
    return {"text": text, "isTruncated": False}


class GraphQLEstateTests(unittest.TestCase):
    def test_empty_batch_does_not_request(self):
        with patch.object(TRANSPORT, "urlopen") as send:
            self.assertEqual(audit.GitHub("").texts("owner/repo", [], "main"), [])
        send.assert_not_called()

    def test_variables_and_json_transport_preserve_special_characters(self):
        paths = ['.github/workflows/quoted"name.yml', '.github/workflows/back\\slash.yml']
        body = {"data": {"repository": {"file0": blob("first"), "file1": blob("")}}}
        with patch.object(TRANSPORT, "urlopen", return_value=response(body)) as send:
            actual = audit.GitHub("").texts("owner/repo", paths, 'feature/quoted"branch')
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "https://api.github.com/graphql")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(payload["variables"], {
            "owner": "owner", "name": "repo",
            "expression0": 'feature/quoted"branch:' + paths[0],
            "expression1": 'feature/quoted"branch:' + paths[1],
        })
        self.assertNotIn('quoted"', payload["query"])
        self.assertIn("isTruncated", payload["query"])
        self.assertEqual(actual, ["first", ""])

    def test_batches_are_bounded_and_preserve_order_and_missing_files(self):
        paths = [f".github/workflows/{number}.yml" for number in range(81)]
        bodies = []
        for offset in range(0, len(paths), 40):
            fields = {
                f"file{index}": blob(str(offset + index))
                for index in range(min(40, len(paths) - offset))
            }
            bodies.append(response({"data": {"repository": fields}}))
        with patch.object(TRANSPORT, "urlopen", side_effect=bodies) as send:
            self.assertEqual(audit.GitHub("").texts("owner/repo", paths, "main"),
                             [str(number) for number in range(81)])
        self.assertEqual(send.call_count, 3)
        body = {"data": {"repository": {"file0": None, "file1": blob("present")}}}
        with patch.object(TRANSPORT, "urlopen", return_value=response(body)):
            self.assertEqual(audit.GitHub("").texts("owner/repo", paths[:2], "main"),
                             ["", "present"])

    def test_errors_only_and_partial_errors_are_redacted_and_rejected(self):
        marker = "private-remote-error-fixture"
        for body in (
            {"errors": [{"message": marker}]},
            {"data": {"repository": {"file0": blob("partial")}},
             "errors": [{"message": marker}]},
        ):
            with self.subTest(body=body):
                with patch.object(TRANSPORT, "urlopen", return_value=response(body)):
                    with self.assertRaisesRegex(RuntimeError, "unavailable") as raised:
                        audit.GitHub("").texts("owner/repo", ["ci.yml"], "main")
                self.assertNotIn(marker, str(raised.exception))

    def test_missing_or_malformed_data_and_truncated_blobs_are_rejected(self):
        bodies = [None, {}, [], {"data": None}, {"data": {}},
                  {"data": {"repository": None}},
                  {"data": {"repository": {}}}]
        for field in ({}, [], {"text": None, "isTruncated": False},
                      {"text": 7, "isTruncated": False},
                      {"text": "partial", "isTruncated": True}):
            bodies.append({"data": {"repository": {"file0": field}}})
        for body in bodies:
            with self.subTest(body=body):
                with patch.object(TRANSPORT, "urlopen", return_value=response(body)):
                    with self.assertRaisesRegex(RuntimeError, "unavailable"):
                        audit.GitHub("").texts("owner/repo", ["ci.yml"], "main")

    def test_graphql_http_errors_do_not_use_rest_not_found_tolerance(self):
        error = HTTPError("https://api.github.com/graphql", 404, "fixture", {}, None)
        self.addCleanup(error.close)
        client = audit.GitHub("")
        with patch.object(TRANSPORT, "urlopen", side_effect=error), \
             patch.object(audit.time, "sleep") as sleep:
            with self.assertRaises(HTTPError):
                client.texts("owner/repo", ["ci.yml"], "main")
        sleep.assert_not_called()
        self.assertEqual(client.metrics["tolerated_errors"], 0)

    def test_default_rest_not_found_tolerance_is_preserved(self):
        error = HTTPError("https://api.github.com/fixture", 404, "fixture", {}, None)
        self.addCleanup(error.close)
        client = audit.GitHub("")
        with patch.object(TRANSPORT, "urlopen", side_effect=error):
            self.assertIsNone(client.get("/fixture"))
        self.assertEqual(client.metrics["tolerated_errors"], 1)

    def test_error_in_later_batch_does_not_return_partial_workflows(self):
        first = {"data": {"repository": {f"file{i}": blob("first") for i in range(40)}}}
        later = {"errors": [{"message": "unavailable"}]}
        with patch.object(TRANSPORT, "urlopen", side_effect=[response(first), response(later)]):
            with self.assertRaises(RuntimeError):
                audit.GitHub("").texts("owner/repo", [f"{i}.yml" for i in range(41)], "main")

    def test_audit_records_unavailable_without_fabricating_controls(self):
        client = audit.GitHub("")
        client.tree = Mock(return_value=[{"path": ".github/workflows/ci.yml", "type": "blob"}])
        body = {"data": {"repository": {"file0": blob("partial")}},
                "errors": [{"message": "private-remote-error-fixture"}]}
        entry = {"repository": "owner/repo", "default_branch": "main", "profile": "python"}
        with patch.object(TRANSPORT, "urlopen", return_value=response(body)):
            result = audit.audit_safely(client, entry, {}, {})
        self.assertEqual(result["scan_error"], {"type": "RuntimeError", "status": None})
        self.assertEqual(result["controls"], {})
        self.assertEqual(result["violations"], ["scan_unavailable"])
        self.assertNotIn("private-remote-error-fixture", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
