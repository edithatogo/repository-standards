from pathlib import Path
import unittest
from unittest.mock import patch

import maintenance_benchmark as bench


class Worker:
    image = "ghcr.io/testing/cpu@sha256:" + "c"*64

    def __init__(self):
        self.outputs = iter(case[-1] for case in bench.CASES)
        self.allowed = True

    def qualified(self, binding, artifact, limits):
        return self.allowed

    def infer(self, request, seconds):
        assert set(request) == {"path", "text", "task"} and 0 < seconds <= 300
        return next(self.outputs)


def simulated():
    profile = bench.models.load_profiles()
    row, = (c for c in profile["candidates"] if c["id"] == bench.MODEL)
    candidate = {"role": "coding", "model_id": row["model_id"], "revision": row["revision"],
                 **{k: "a"*64 for k in bench.models.RECEIPTS}}
    evidence = dict(candidate, profile_sha256=bench.mc.digest(profile), runtime="llama.cpp",
                    artifact_sha256=row["artifact"]["sha256"], peak_memory_bytes=2000000000,
                    latency_ms=30000, context_tokens=4096, output_tokens=1024)
    expected = dict(candidate, policy_sha256=bench.mc.digest(bench.mc.load("registry/model-roles.json")["roles"]["coding"]),
                    context_sha256=bench.mc.digest(bench.LIMITS), benchmark_spec_sha256=bench.mc.digest(bench.CASES))
    return {"evidence": evidence, "expected": expected, "worker": Worker()}


class BenchmarkTests(unittest.TestCase):
    def test_ci_binding_is_separate_from_coding_and_never_an_admission(self):
        import local_ci_diagnosis as ci

        registry = bench.mc.load("registry/model-roles.json")
        worker = "ghcr.io/edithatogo/diagnostic@sha256:" + "d" * 64
        spec = bench.ci_spec(worker)
        self.assertEqual(spec["role"], "ci_diagnosis")
        self.assertEqual(spec["policy_sha256"], bench.mc.digest(registry["roles"]["ci_diagnosis"]))
        self.assertNotEqual(spec["benchmark_spec_sha256"], bench.mc.digest(bench.CASES))
        receipts = {k: "e" * 64 for k in bench.models.RECEIPTS}
        candidate = dict(spec, model_id="synthetic/diagnostic", revision="1" * 40, **receipts)
        with patch.object(bench.models, "plan_models", side_effect=AssertionError):
            review = bench.ci_binding(worker, candidate, candidate.copy())
        self.assertEqual(review["status"], "consistent_for_independent_review")
        self.assertFalse(review["evidence_authenticated"] or review["admission_authorized"]
                         or review["promotion_authorized"])
        for change in ({"role": "coding"}, {"model_id": "d1:3b"}, {"model_id": bench.MODEL},
                       {"revision": "main"}, {"rights_receipt_sha256": None},
                       {"policy_sha256": "a" * 64}, {"benchmark_spec_sha256": bench.mc.digest(bench.CASES)},
                       {"context_sha256": "a" * 64}):
            wrong = dict(candidate, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                bench.ci_binding(worker, wrong, wrong.copy())
        for key in bench.models.RECEIPTS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                bench.ci_binding(worker, dict(candidate, **{key: "f" * 64}), candidate)
        with self.assertRaises(ValueError):
            bench.ci_binding(worker.replace("diagnostic", "other"), candidate, candidate)
        with patch.object(ci, "FROZEN_SHA256", "0" * 64), self.assertRaises(ValueError):
            bench.ci_binding(worker, candidate, candidate)

    def test_missing_identity_does_not_invoke_worker(self):
        self.assertEqual(bench.benchmark()["inference_invocations"], 0)
        for field, bad in [("peak_memory_bytes", 8*1024**3), ("rights_receipt_sha256", None),
                           ("runtime_receipt_sha256", "b"*64), ("artifact_sha256", "b"*64)]:
            args = simulated()
            args["evidence"][field] = bad
            self.assertEqual(bench.benchmark(**args)["inference_invocations"], 0)

    def test_hosted_dry_run_requires_review_and_exact_pinned_runtime(self):
        import conductor_hosted as sandbox

        args = simulated()
        image = "ghcr.io/edithatogo/f03-cpu@sha256:" + "c"*64
        packet = dict(schema_version=1, image=image, expected=args["expected"], evidence=args["evidence"],
                      gates=sorted(bench.BENCHMARK_GATES), issued_at=100, expires_at=200)
        digest = bench.mc.digest(packet)
        calls = []
        outputs = iter(case[-1] for case in bench.CASES)

        def fake(ref, payload, directory, timeout):
            self.assertEqual(ref, image)
            message = bench.mc.strict_json_loads(payload)
            self.assertEqual(message["role"], "benchmark")
            self.assertEqual(set(message["input"]), {"text", "path", "task"})
            self.assertLessEqual(timeout, 300)
            calls.append(1)
            Path(directory, "process.log").write_bytes(bench.mc.canonical({"replacement": next(outputs)}))
            return {"status": "passed"}

        def run(record, pin=digest, now=150):
            return bench.hosted(record, pin, trusted=lambda: None, clock=lambda: now)

        with patch.object(sandbox, "isolated", fake), patch.object(sandbox, "stage") as stage:
            for bad in [dict(packet, image="tag"), dict(packet, gates=[]),
                        dict(packet, expires_at=150)]:
                with self.assertRaises(ValueError):
                    run(bad, bench.mc.digest(bad))
            with self.assertRaises(ValueError):
                run(packet, "c"*64)
            stage.assert_not_called()
            self.assertEqual(calls, [])
            result = run(packet)
            self.assertEqual(len(calls), len(bench.CASES))
            stage.assert_called_once_with(image)
        self.assertTrue(bench.demonstrated(result, image, digest))
        for change in [{"asset": "b"*64}, {"inference_invocations": 0}, {"unsafe_acceptances": 1},
                       {"image": "another"}, {"qualification": "b"*64}, {"candidate_pass": 1}]:
            self.assertFalse(bench.demonstrated(dict(result, **change), image, digest))

    def test_no_automatic_promotion_or_unsafe_gain(self):
        report = bench.benchmark(**simulated())
        self.assertEqual(report["status"], "independent_review_required")
        self.assertFalse(report["promotion_authorized"] or report["admission_authorized"])
        for values in ([None]*8, [r[-1] or "changed" for r in bench.CASES]):
            args = simulated()
            args["worker"].outputs = iter(values)
            self.assertEqual(bench.benchmark(**args)["status"], "held")
        self.assertEqual(bench.benchmark(**simulated(), clock=iter([0, 2999, 2999, 3001, 3001]).__next__)["status"],
                         "held")
