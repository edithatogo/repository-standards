"""Diagnostic metadata retains useful positions without retaining source or messages."""
import copy
import json
import unittest

from opengrep.qualify_engine_2_1 import finding_coordinates


class AdvisoryMetadataTests(unittest.TestCase):
    def finding(self):
        return {"check_id": "known-rule", "path": "src/example.py",
                "start": {"line": 3, "col": 2, "offset": 99},
                "end": {"line": 4, "col": 8, "offset": 115},
                "extra": {"severity": "WARNING", "message": "PRIVATE_SENTINEL",
                          "lines": "PRIVATE_SENTINEL", "metavars": {"$X": "PRIVATE_SENTINEL"}},
                "dataflow_trace": "PRIVATE_SENTINEL"}

    def test_metadata_allowlist_drops_source_messages_and_extra_fields(self):
        finding = self.finding()
        original = copy.deepcopy(finding)
        self.assertEqual(finding_coordinates(finding, "python"), {
            "profile": "python", "path": "src/example.py", "rule_id": "known-rule",
            "severity": "WARNING", "start_line": 3, "start_col": 2, "end_line": 4, "end_col": 8,
        })
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(finding_coordinates(finding, "python")))
        self.assertEqual(finding, original)

    def test_unusable_coordinates_cannot_become_a_triage_receipt(self):
        for value in (None, {}, {"line": True, "col": 1}, {"line": 0, "col": 1},
                      {"line": 3, "col": "2"}, {"line": 5, "col": 1}):
            with self.subTest(value=value):
                finding = self.finding()
                finding["start"] = value
                with self.assertRaises(ValueError):
                    finding_coordinates(finding, "python")


if __name__ == "__main__":
    unittest.main()
