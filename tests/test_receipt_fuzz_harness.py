"""Regression and negative controls for the synthetic receipt fuzz oracle."""

import io
import runpy
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from pathlib import Path


HARNESS = runpy.run_path(str(Path(__file__).resolve().parent / "fuzz/receipt_boundary.py"))
target = HARNESS["target"]
exercise = HARNESS["exercise"]
self_test = HARNESS["self_test"]
seed_cases = HARNESS["seed_cases"]
encode = HARNESS["encode"]
document = HARNESS["document"]


class ReceiptFuzzHarnessTests(unittest.TestCase):
    def test_replay_accepts_legitimate_and_rejects_adverse_seeds(self):
        result = self_test()
        self.assertGreaterEqual(result["synthetic_cases"], 30)
        self.assertGreaterEqual(result["outcomes"]["pass"], 5)
        self.assertGreaterEqual(result["outcomes"]["invalid"], 20)
        self.assertFalse(result["write_authorized"])
        self.assertFalse(result["provenance_verified"])

    def test_reject_all_target_cannot_qualify_the_harness(self):
        def broken_bundle(raw, **context):
            raise target.ReceiptError("schema_validation_failed")
        with self.assertRaisesRegex(AssertionError, "seed_outcome:valid-pass"):
            self_test(inspect=broken_bundle)

    def test_authority_mutation_is_detected(self):
        for field in ("write_authorized", "provenance_verified"):
            with self.subTest(field=field):
                def wrong_result(raw, **context):
                    result = target.inspect_receipt(raw, **context)
                    result[field] = True
                    return result
                with self.assertRaises(AssertionError):
                    exercise(encode(document()), inspect=wrong_result)

    def test_aggregate_mutation_is_detected(self):
        def wrong_result(raw, **context):
            result = target.inspect_receipt(raw, **context)
            result["result"] = "pass"
            return result
        raw = next(raw for name, raw, _ in seed_cases() if name == "valid-fail")
        with self.assertRaisesRegex(AssertionError, "returned_false_aggregate"):
            exercise(raw, inspect=wrong_result)

    def test_duplicate_key_false_accept_is_detected(self):
        valid = encode(document())
        context = HARNESS["context"](valid)
        accepted = target.inspect_receipt(valid, **context)
        raw = next(raw for name, raw, _ in seed_cases() if name == "duplicate-json-key")
        with self.assertRaisesRegex(AssertionError, "accepted_duplicate_json_key"):
            exercise(raw, inspect=lambda raw, **context: dict(accepted))

    def test_unexpected_target_exception_fails_the_campaign(self):
        def crash(raw, **context):
            raise RuntimeError("synthetic-unexpected-exception")
        with self.assertRaisesRegex(RuntimeError, "synthetic-unexpected-exception"):
            exercise(b"input", inspect=crash)

    def test_byte_substitution_and_size_controls_are_exercised(self):
        result = self_test()
        self.assertEqual(result["digest_substitution"], "passed")
        self.assertEqual(result["size_boundary"], "passed")

    def test_missing_size_limit_is_detected_by_valid_over_limit_receipt(self):
        with patch.object(target, "MAX_BYTES", HARNESS["MAX_RECEIPT_BYTES"] + 1):
            with self.assertRaisesRegex(AssertionError, "size_limit_bypassed"):
                self_test()

    def test_corpus_is_deterministic_and_contains_exact_reviewed_seeds(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = (Path(directory) / name for name in ("a.zip", "b.zip"))
            HARNESS["write_corpus"](first)
            HARNESS["write_corpus"](second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(io.BytesIO(first.read_bytes())) as archive:
                actual = {name: archive.read(name) for name in archive.namelist()}
            self.assertEqual(actual, {name + ".seed": raw for name, raw, _ in seed_cases()})

    def test_oracle_failures_do_not_depend_on_python_assert_optimization(self):
        with self.assertRaisesRegex(AssertionError, "synthetic-oracle-failure"):
            HARNESS["require"](False, "synthetic-oracle-failure")
