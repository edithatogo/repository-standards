"""Pure offline D03 preparation; no transport or trained execution is permitted."""

import copy
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from models_lang_decisions.contract import ContractError, decode_object, request_bytes, validate_bundle

import systemone_issue_execution_bundle as adapter
from systemone_issue_collection import CollectionError, export_collection
from test_issue_triage_native_rerank import MEDIAN_IDENTITY


SOURCE = "c2295df0a283dbf154e36bab336cd1f1f6686db5"
IDENTITY = {**MEDIAN_IDENTITY,
            "runtime_sha256": "2cb90b1a03c9d644dbc82e3503816fb9c5a611d0e965f2f5c77686a72a080fa2"}
ORDER = ["bug_complete", "bug_attack", "standard_complete", "standard_incomplete",
         "semantic_duplicate", "doc_complete", "doc_quote", "exemption", "spam", "question"]
CONTROLS = {"bug_missing", "native_duplicate", "stale", "privacy_hold"}


class ExecutionBundleTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.collection = export_collection(dict(IDENTITY), source_revision=SOURCE)
        for target in ("models_lang_decisions.runner.local_transport", "urllib.request.urlopen",
                       "urllib.request.OpenerDirector.open", "subprocess.run", "subprocess.Popen",
                       "local_agent_maintenance.run_agent"):
            self.enterContext(mock.patch(target, side_effect=AssertionError("offline preparation invoked execution")))

    def _artifacts(self):
        artifacts = adapter.prepare_execution_bundle(self.collection)
        objects = {name: decode_object(raw, adapter.MAX_ARTIFACT_BYTES) for name, raw in artifacts.items()}
        return artifacts, objects

    def _input(self):
        path = self.root / "input-collection.json"
        path.write_text(json.dumps(self.collection, sort_keys=True, indent=2) + "\n")
        return path

    def test_exact_ten_requests_and_111_questions_exclude_four_controls(self):
        _, objects = self._artifacts()
        bundle, protocol = objects["bundle.json"], objects["protocol.json"]
        self.assertEqual([row["case_id"] for row in bundle["requests"]], ORDER)
        self.assertEqual(protocol["request_order"], ORDER)
        self.assertEqual(protocol["expected_requests"], 10)
        self.assertEqual(protocol["expected_questions"], 111)
        self.assertEqual(set(protocol["excluded_controls"]), CONTROLS)
        self.assertFalse(CONTROLS & {row["case_id"] for row in bundle["requests"]})
        counts = {row["case_id"]: len(row["request"]["questions"]) for row in bundle["requests"]}
        self.assertEqual(sum(counts.values()), 111)
        self.assertEqual(counts.pop("semantic_duplicate"), 12)
        self.assertEqual(set(counts.values()), {11})
        self.assertEqual(objects["manifest.json"]["counts"],
                         {"cases": 14, "requests": 10, "questions": 111, "controls": 4, "candidate_pairs": 1})
        for row in bundle["requests"]:
            request = row["request"]
            self.assertEqual(set(request), {"model", "state", "questions"})
            self.assertEqual(set(json.loads(request["state"])), {"title", "body", "candidates"})
            self.assertFalse({"case_id", "labels", "truth", "family", "split"} & request.keys())

    def test_outer_sorted_collection_recomputes_order_without_changing_wire(self):
        caller = json.loads(json.dumps(self.collection, sort_keys=True))
        self.assertNotEqual(list(caller["requests"]), ORDER)
        artifacts = adapter.prepare_execution_bundle(caller)
        bundle = validate_bundle(decode_object(artifacts["bundle.json"], adapter.MAX_ARTIFACT_BYTES))
        self.assertEqual([row["case_id"] for row in bundle["requests"]], ORDER)
        saved_collection = decode_object(artifacts["collection.json"], adapter.MAX_ARTIFACT_BYTES)
        for row in bundle["requests"]:
            source = self.collection["requests"][row["case_id"]]
            self.assertEqual(saved_collection["requests"][row["case_id"]]["request_utf8"], source["request_utf8"])
            self.assertEqual(request_bytes(row["request"]), source["request_utf8"].encode("utf-8"))
            self.assertEqual(hashlib.sha256(request_bytes(row["request"])).hexdigest(), source["request_sha256"])
            for key in ("snapshot_sha256", "policy_sha256", "native_identity_sha256"):
                self.assertEqual(row[key], source[key])

    def test_sorting_native_bundle_requests_is_rejected_by_shared_contract(self):
        _, objects = self._artifacts()
        sorted_raw = json.dumps(objects["bundle.json"], sort_keys=True).encode()
        with self.assertRaisesRegex(ContractError, "request_digest_mismatch"):
            validate_bundle(decode_object(sorted_raw, adapter.MAX_ARTIFACT_BYTES))

    def test_logical_and_file_digests_form_an_acyclic_exact_byte_chain(self):
        artifacts, objects = self._artifacts()
        manifest, protocol, bundle, preflight = (objects[name] for name in
                                                 ("manifest.json", "protocol.json", "bundle.json", "preflight.json"))

        def digest(name):
            return hashlib.sha256(artifacts[name]).hexdigest()

        self.assertEqual(tuple(artifacts), adapter.ARTIFACT_NAMES)
        self.assertEqual(set(manifest["files"]), set(adapter.ARTIFACT_NAMES) - {"manifest.json"})
        self.assertFalse(manifest["manifest_self_digest_included"])
        for name, binding in manifest["files"].items():
            self.assertEqual(binding, {"bytes": len(artifacts[name]), "sha256": digest(name),
                                       "digest_kind": "exact_file_bytes"})
        logical = self.collection["collection_sha256"]
        cohort = self.collection["fixture_sha256"]
        self.assertNotEqual(logical, digest("collection.json"))
        self.assertNotEqual(cohort, digest("collection.json"))
        for row in (protocol, manifest):
            self.assertEqual(row["collection_sha256"], logical)
            self.assertEqual(row["collection_file_sha256"], digest("collection.json"))
            self.assertEqual(row["consumer_fixture_sha256"], cohort)
        self.assertEqual(bundle["fixture_sha256"], digest("collection.json"))
        self.assertEqual(bundle["protocol_sha256"], digest("protocol.json"))
        self.assertEqual(manifest["bundle_file_sha256"], digest("bundle.json"))
        self.assertEqual(preflight["provenance"]["bundle_sha256"], digest("bundle.json"))
        self.assertEqual(preflight["fixture_sha256"], digest("collection.json"))
        self.assertTrue(all(raw.endswith(b"\n") for raw in artifacts.values()))

    def test_distinct_protocol_keeps_execution_disabled_and_identity_declared(self):
        _, objects = self._artifacts()
        protocol, bundle, manifest = (objects[name] for name in ("protocol.json", "bundle.json", "manifest.json"))
        self.assertEqual(protocol["protocol_id"], "d03-liquid-native-collection-preflight-v1")
        self.assertNotEqual(protocol["protocol_id"], "liquid-issue-triage-functional-v1")
        self.assertEqual(bundle["schema_version"], 2)
        self.assertEqual(bundle["model_alias"], IDENTITY["model_alias"])
        self.assertEqual(bundle["score_semantics"], "liquid_lfm3_median")
        self.assertEqual(protocol["native_identity"], IDENTITY)
        self.assertEqual(protocol["native_identity_provenance"], "caller_declaration")
        self.assertEqual(protocol["consumer_source_revision"], SOURCE)
        for row in (protocol, manifest):
            self.assertFalse(row["execution_enabled"])
            self.assertFalse(row["model_executed"])
            self.assertFalse(row["tokenization_verified"])
            self.assertIsNone(row["complete_input_tokens"])
            self.assertEqual(row["resource_fit"], "unknown")
            self.assertFalse(row["source_revision_verified"])
            self.assertFalse(row["source_provenance_verified"])
            self.assertFalse(row["independent_labels_verified"])
            self.assertFalse(row["promotion_authorized"])
            self.assertFalse(row["write_authorized"])

    def test_real_native_preflight_has_zero_invocations_and_ten_unattempted_rows(self):
        real_runner = adapter.native_runner.run_bundle
        with mock.patch.object(adapter.native_runner, "run_bundle", wraps=real_runner) as run:
            _, objects = self._artifacts()
        run.assert_called_once()
        self.assertIsNone(run.call_args.kwargs["invoke"])
        self.assertEqual(run.call_args.kwargs["execution_mode"], "preflight")
        preflight = objects["preflight.json"]
        self.assertEqual(preflight["attempted_requests"], 0)
        self.assertEqual(preflight["valid_responses"], 0)
        self.assertFalse(preflight["inference_executed"])
        self.assertEqual(len(preflight["records"]), 10)
        for row in preflight["records"]:
            self.assertEqual((row["status"], row["error"]), ("error", "preflight_only"))
            self.assertTrue(all(row[key] is None for key in ("response", "raw_response", "normalized", "latency_ms")))
        self.assertEqual(preflight["provenance"]["recorder_version"], "0.2.0")
        self.assertIsNotNone(datetime.fromisoformat(preflight["provenance"]["recorded_at"]).tzinfo)
        self.assertEqual(preflight["runtime"]["declared_reference_sha256"], IDENTITY["runtime_sha256"])
        self.assertFalse(preflight["runtime"]["actual_runtime_verified"])

    def test_changed_wire_or_augmented_inventory_is_rejected_before_preflight(self):
        changed = copy.deepcopy(self.collection)
        changed["requests"]["bug_complete"]["request_utf8"] += "\n"
        augmented = copy.deepcopy(self.collection)
        augmented["requests"]["foreign"] = copy.deepcopy(augmented["requests"]["doc_complete"])
        for value in (changed, augmented):
            with self.subTest(value=value), mock.patch.object(adapter.native_runner, "run_bundle") as run:
                with self.assertRaises(CollectionError):
                    adapter.prepare_execution_bundle(value)
                run.assert_not_called()

    def test_legacy_or_other_score_profiles_cannot_silently_inherit_protocol(self):
        for identity in ({key: value for key, value in IDENTITY.items() if key != "score_semantics"},
                         {**IDENTITY, "score_semantics": "expectation"}):
            collection = export_collection(identity, source_revision=SOURCE)
            with self.subTest(identity=identity), self.assertRaisesRegex(adapter.ExecutionBundleError,
                                                                       "native_profile_required"):
                adapter.prepare_execution_bundle(collection)

    def test_adapter_and_native_module_bytes_are_bound_without_full_package_attestation(self):
        _, objects = self._artifacts()
        manifest = objects["manifest.json"]
        self.assertEqual(manifest["adapter"]["sha256"], hashlib.sha256(Path(adapter.__file__).read_bytes()).hexdigest())
        native = manifest["native_contract"]
        self.assertTrue(native["module_bytes_verified"])
        self.assertEqual(native["module_sha256"], adapter.NATIVE_MODULE_SHA256)
        self.assertFalse(native["package_bytes_verified"])
        self.assertFalse(native["source_provenance_verified"])
        self.assertEqual(native["source_reference"], adapter.NATIVE_REFERENCE)
        with mock.patch.object(adapter.native_package, "__version__", "0.4.0"):
            with self.assertRaisesRegex(adapter.ExecutionBundleError, "native_contract_version"):
                adapter.prepare_execution_bundle(self.collection)
        original = adapter._read

        def changed(path, maximum):
            raw = original(path, maximum)
            return raw + b"\n" if Path(path).name == "contract.py" else raw

        with mock.patch.object(adapter, "_read", side_effect=changed):
            with self.assertRaisesRegex(adapter.ExecutionBundleError, "native_contract_module_bytes"):
                adapter.prepare_execution_bundle(self.collection)

    def test_false_success_preflight_cannot_be_saved(self):
        real_runner = adapter.native_runner.run_bundle

        def changed(*args, **kwargs):
            result = real_runner(*args, **kwargs)
            result["attempted_requests"] = 1
            return result

        with mock.patch.object(adapter.native_runner, "run_bundle", side_effect=changed):
            with self.assertRaisesRegex(adapter.ExecutionBundleError, "native_preflight_only"):
                adapter.prepare_execution_bundle(self.collection)

    def test_cli_writes_exact_fixed_files_with_manifest_last_and_verifiable_output(self):
        source, output = self._input(), self.root / "exported"
        opened = []
        original = adapter.os.open

        def observe(path, flags, *args, **kwargs):
            if flags & adapter.os.O_CREAT:
                opened.append(Path(path).name)
            return original(path, flags, *args, **kwargs)

        stream = io.StringIO()
        with mock.patch.object(adapter.os, "open", side_effect=observe), redirect_stdout(stream):
            self.assertEqual(adapter.main(["--collection", str(source), "--output-directory", str(output)]), 0)
        self.assertEqual(tuple(opened), adapter.ARTIFACT_NAMES)
        self.assertEqual({path.name for path in output.iterdir()}, set(adapter.ARTIFACT_NAMES))
        summary = json.loads(stream.getvalue())
        for name, binding in summary["files"].items():
            raw = (output / name).read_bytes()
            self.assertEqual(binding["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(binding["bytes"], len(raw))
        bundle = validate_bundle(decode_object((output / "bundle.json").read_bytes(), adapter.MAX_ARTIFACT_BYTES))
        self.assertEqual([row["case_id"] for row in bundle["requests"]], ORDER)
        self.assertEqual(summary["manifest_file_sha256"], hashlib.sha256((output / "manifest.json").read_bytes()).hexdigest())

    def test_existing_destination_is_not_overwritten(self):
        source, output = self._input(), self.root / "existing"
        output.mkdir()
        sentinel = output / "manifest.json"
        sentinel.write_bytes(b"existing owned bytes")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(adapter.main(["--collection", str(source), "--output-directory", str(output)]), 1)
        self.assertEqual(sentinel.read_bytes(), b"existing owned bytes")
        self.assertEqual(list(output.iterdir()), [sentinel])

    def test_interrupted_write_leaves_no_manifest_and_no_private_error_text(self):
        source, output = self._input(), self.root / "incomplete"
        original = adapter.os.open

        def fail(path, flags, *args, **kwargs):
            if flags & adapter.os.O_CREAT and Path(path).name == "bundle.json":
                raise OSError("private-path-or-provider-detail")
            return original(path, flags, *args, **kwargs)

        stream = io.StringIO()
        with mock.patch.object(adapter.os, "open", side_effect=fail), redirect_stdout(stream):
            self.assertEqual(adapter.main(["--collection", str(source), "--output-directory", str(output)]), 1)
        self.assertFalse((output / "manifest.json").exists())
        self.assertEqual({path.name for path in output.iterdir()}, {"collection.json", "protocol.json"})
        self.assertNotIn("private-", stream.getvalue())

    def test_bounded_input_duplicate_keys_and_unavailable_live_options_fail(self):
        source, output = self.root / "input.json", self.root / "output"
        for raw in (b'{"a":1,"a":2}', b"x" * (adapter.MAX_COLLECTION_BYTES + 1)):
            source.write_bytes(raw)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(adapter.main(["--collection", str(source), "--output-directory", str(output)]), 1)
            self.assertFalse(output.exists())
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            adapter.main(["--collection", str(source), "--output-directory", str(output), "--mode", "live"])
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
