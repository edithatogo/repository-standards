"""Real Python boundary contracts; these checks do not qualify model recall."""
from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


SECURITY = Path(__file__).resolve().parents[1] / "security/offline-ai/security"
SPEC = importlib.util.spec_from_file_location(
    "_offline_dlp_key_contract", SECURITY / "__init__.py",
    submodule_search_locations=[str(SECURITY)],
)
PACKAGE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PACKAGE
SPEC.loader.exec_module(PACKAGE)
DLP = importlib.import_module(SPEC.name + ".local_dlp")
BOUNDARY = importlib.import_module(SPEC.name + ".agent_boundary")
CANARY = "CANARY-ABCDEFGH"


class SensitiveKey:
    def __repr__(self):
        return CANARY


class CustomInt(int):
    def __repr__(self):
        return CANARY


class CustomString(str):
    pass


def unsupported_keys():
    return ((CANARY,), ((CANARY,),), frozenset({CANARY}), SensitiveKey(),
            CustomInt(1), CustomString(CANARY))


class OfflineDLPKeyTests(unittest.TestCase):
    def setUp(self):
        unavailable = patch.object(
            DLP, "_engine", side_effect=DLP.DLPUnavailable("Model unavailable"))
        self.engine = unavailable.start()
        self.addCleanup(unavailable.stop)

    def test_unsupported_keys_block_ingress_before_a_sink_or_transform(self):
        for key in unsupported_keys():
            for guard in (BOUNDARY.guarded_invoke, BOUNDARY.guarded_transform):
                for payload in ({key: None}, [{key: None}], ({key: None},)):
                    with self.subTest(key_type=type(key).__name__, guard=guard.__name__,
                                      payload_type=type(payload).__name__):
                        target = Mock(return_value=None)
                        with self.assertRaises(DLP.DLPUnavailable) as caught:
                            guard(target, payload)
                        target.assert_not_called()
                        self.assertNotIn(CANARY, str(caught.exception))
        self.engine.assert_not_called()

    def test_unsupported_result_keys_cannot_escape_guarded_boundaries(self):
        for key in unsupported_keys():
            for guard in (BOUNDARY.guarded_invoke, BOUNDARY.guarded_transform):
                with self.subTest(key_type=type(key).__name__, guard=guard.__name__):
                    target = Mock(return_value={key: None})
                    with self.assertRaises(DLP.DLPUnavailable) as caught:
                        guard(target, None)
                    target.assert_called_once_with(None)
                    self.assertNotIn(CANARY, str(caught.exception))
        self.engine.assert_not_called()

    def test_unsupported_key_rejection_precedes_value_inspection(self):
        with patch.object(DLP, "redact_sensitive_data", return_value="[REDACTED]") as redact:
            with self.assertRaises(DLP.DLPUnavailable) as caught:
                DLP.sanitize_context({(CANARY,): CANARY})
            redact.assert_not_called()
        self.assertEqual(str(caught.exception), "Unsupported dictionary key at DLP boundary")

    def test_builtin_scalar_keys_retain_their_types_without_a_model(self):
        for key in (None, False, True, 0, -17, 2.5):
            with self.subTest(key_type=type(key).__name__, key=key):
                observed = []
                BOUNDARY.guarded_invoke(observed.append, {key: None})
                self.assertEqual(observed, [{key: None}])
                self.assertIs(type(next(iter(observed[0]))), type(key))
        self.engine.assert_not_called()

    def test_string_keys_still_require_redaction(self):
        observed = []
        with patch.object(DLP, "redact_sensitive_data", return_value="[REDACTED]") as redact:
            BOUNDARY.guarded_invoke(observed.append, {CANARY: None})
            redact.assert_called_once_with(CANARY)
        self.assertEqual(observed, [{"[REDACTED]": None}])

    def test_redacted_key_collision_still_blocks_the_sink(self):
        target = Mock(return_value=None)
        with patch.object(DLP, "redact_sensitive_data", return_value="[REDACTED]"):
            with self.assertRaises(DLP.DLPUnavailable) as caught:
                BOUNDARY.guarded_invoke(target, {CANARY: None, CANARY + "2": None})
        target.assert_not_called()
        self.assertNotIn(CANARY, str(caught.exception))

    def test_unavailable_model_still_blocks_string_keys(self):
        target = Mock(return_value=None)
        with self.assertRaises(DLP.DLPUnavailable) as caught:
            BOUNDARY.guarded_invoke(target, {CANARY: None})
        target.assert_not_called()
        self.engine.assert_called_once_with()
        self.assertNotIn(CANARY, str(caught.exception))

    def test_tuple_values_keep_the_existing_recursive_contract(self):
        payload = (None, [1, True], {2: 3.5})
        self.assertEqual(DLP.sanitize_context(payload), payload)
        self.engine.assert_not_called()


if __name__ == "__main__":
    unittest.main()
