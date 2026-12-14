"""Structural conformance at the checked-evidence input boundary."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from estate_evidence import EvidenceError, schema_check

ROOT = Path(__file__).resolve().parents[1]


class EvidenceGateInputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(
            (ROOT / "schemas/evidence-gate-input-v1.schema.json").read_text()
        )
        self.schema_path = ROOT / "schemas/evidence-gate-input-v1.schema.json"

    def test_all_checked_boolean_combinations_are_representable(self) -> None:
        names = self.schema["required"]
        self.assertEqual(len(names), 8)
        for bits in range(256):
            record = {name: bool(bits & (1 << i)) for i, name in enumerate(names)}
            with self.subTest(bits=bits):
                schema_check(record, self.schema_path)

    def test_missing_flags_and_truthy_substitutes_are_not_checked_facts(self) -> None:
        record = {name: False for name in self.schema["required"]}
        for name in record:
            missing = dict(record)
            del missing[name]
            with self.assertRaises(EvidenceError):
                schema_check(missing, self.schema_path)
            for substitute in (0, 1, "true", None, []):
                with self.subTest(field=name, substitute=substitute):
                    with self.assertRaises(EvidenceError):
                        schema_check(dict(record, **{name: substitute}), self.schema_path)
        with self.assertRaises(EvidenceError):
            schema_check(dict(record, model_approved=True), self.schema_path)


if __name__ == "__main__":
    unittest.main()
