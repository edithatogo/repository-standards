"""Structural conformance at the checked-evidence input boundary."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


class EvidenceGateInputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(
            (ROOT / "schemas/evidence-gate-input-v1.schema.json").read_text()
        )
        Draft202012Validator.check_schema(self.schema)
        self.validator = Draft202012Validator(self.schema)

    def test_all_checked_boolean_combinations_are_representable(self) -> None:
        names = self.schema["required"]
        self.assertEqual(len(names), 8)
        for bits in range(256):
            record = {name: bool(bits & (1 << i)) for i, name in enumerate(names)}
            with self.subTest(bits=bits):
                self.validator.validate(record)

    def test_missing_flags_and_truthy_substitutes_are_not_checked_facts(self) -> None:
        record = {name: False for name in self.schema["required"]}
        for name in record:
            missing = dict(record)
            del missing[name]
            self.assertFalse(self.validator.is_valid(missing))
            for substitute in (0, 1, "true", None, []):
                with self.subTest(field=name, substitute=substitute):
                    self.assertFalse(
                        self.validator.is_valid(dict(record, **{name: substitute}))
                    )
        self.assertFalse(self.validator.is_valid(dict(record, model_approved=True)))


if __name__ == "__main__":
    unittest.main()
