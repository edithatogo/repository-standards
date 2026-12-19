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

    def test_ci_preflight_has_no_fallback_or_execution_even_with_a_consistent_packet(self):
        import conductor_hosted as sandbox
        import maintenance_rollout as rollout
        from unittest.mock import Mock

        policy = rollout.policy()
        self.assertIsNone(policy.pop("ci_diagnosis_sha256"))
        self.assertEqual(rollout.policy(policy), policy)  # older producers
        for bad in ("main", True, "e" * 64 + "\n", "A" * 64):
            with self.assertRaises(ValueError):
                rollout.policy(dict(policy, ci_diagnosis_sha256=bad))

        image = "ghcr.io/edithatogo/diagnostic@sha256:" + "d" * 64
        candidate = dict(bench.ci_spec(image), model_id="synthetic/diagnostic", revision="1" * 40,
                         **{k: "e" * 64 for k in bench.models.RECEIPTS})
        packet = dict(schema_version=1, task="ci_diagnosis", image=image, limits=bench.LIMITS,
                      unit_seconds=3000, issued_at=100, expires_at=200, expected=candidate)
        pin = bench.mc.digest(packet)
        self.assertEqual(rollout.policy(dict(policy, ci_diagnosis_sha256=pin))["ci_diagnosis_sha256"], pin)

        def check(data, *, evidence=candidate, at=150, trusted=None, digest=None):
            return bench.ci_preview(data, digest or bench.mc.digest(data), evidence, trusted=trusted or Mock(),
                                    clock=lambda: at)

        with (patch.object(sandbox, "stage") as stage, patch.object(sandbox, "isolated") as run,
              patch.object(bench, "hosted", side_effect=AssertionError)):
            trusted = Mock()
            report = check(packet, trusted=trusted)
            self.assertEqual(trusted.call_count, 2)
            self.assertEqual(report["status"], "held")
            self.assertEqual(report["inference_invocations"], 0)
            self.assertFalse(report["evidence_authenticated"] or report["admission_authorized"]
                             or report["inference_authorized"] or report["write_authorized"])
            self.assertNotIn(image, str(report))
            for change in ({"task": "coding"}, {"schema_version": True}, {"issued_at": True},
                           {"issued_at": 151}, {"expires_at": 150}, {"expires_at": 86501},
                           {"limits": dict(bench.LIMITS, max_candidates=True)}, {"unit_seconds": 3001},
                           {"image": "ghcr.io/other/image@sha256:" + "d" * 64},
                           {"image": image + ":latest"}, {"worker": "injected"}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    check(dict(packet, **change))
            for bad in ({"evidence": dict(candidate, role="coding")}, {"digest": "b" * 64},
                        {"trusted": Mock(side_effect=[None, ValueError])}):
                with self.assertRaises(ValueError):
                    check(packet, **bad)
            with self.assertRaises(ValueError):
                bench.ci_preview(packet, pin, candidate, trusted=Mock(), clock=iter([150, 200]).__next__)
            stage.assert_not_called()
            run.assert_not_called()

    def test_ci_dispatch_checks_live_source_before_accepting_even_a_preview(self):
        import os
        import maintenance_credential as auth
        from unittest.mock import Mock

        sha = "b" * 40
        env = dict(GITHUB_REPOSITORY=auth.CENTRAL, GITHUB_REPOSITORY_ID="1318044577", GITHUB_ACTIONS="true",
                   GITHUB_REF="refs/heads/main", RUNNER_ENVIRONMENT="github-hosted", RUNNER_OS="Linux",
                   RUNNER_ARCH="X64", GITHUB_WORKFLOW_REF=auth.WORKFLOW, GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID="19", GITHUB_JOB="ci-diagnosis",
                   GITHUB_WORKFLOW_SHA=sha, GITHUB_SHA=sha, GH_TOKEN="fixture", CI_TASK="ci_diagnosis",
                   F06_CI_PACKET="not parsed", F06_CI_EVIDENCE="not parsed")
        meta = dict(id=1318044577, full_name=auth.CENTRAL, private=False, default_branch="main",
                    owner={"id": auth.OWNER_ID})
        ref = dict(ref="refs/heads/main", object={"type": "commit", "sha": sha})
        run = dict(id=19, run_attempt=1, event="workflow_dispatch", head_sha=sha, head_branch="main",
                   workflow_id=438583437, path=".github/workflows/estate-merge-conflicts.yml", status="in_progress")
        root = "/repos/" + auth.CENTRAL
        records = {root: meta, root + "/git/ref/heads/main": ref, root + "/actions/runs/19": run}

        def get(method, path, **kwargs):
            self.assertEqual(method, "GET")
            return records[path]

        reader = Mock()
        reader.request_json.side_effect = get
        with (patch("maintenance_inventory._build_client", return_value=reader),
              patch.object(bench.subprocess, "check_output", return_value=sha),
              patch.object(bench.mc, "load", return_value={"benchmark_sha256": "e" * 64}),
              patch.object(bench, "ci_preview", side_effect=AssertionError), patch.dict(os.environ, env, clear=True)):
            self.assertEqual(bench.ci_dispatch()["holds"], ["ci_pin_missing"])
            self.assertNotIn("GH_TOKEN", os.environ)
            for key, bad in (("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_EVENT_NAME", "schedule"),
                             ("GITHUB_SHA", "c" * 40), ("CI_TASK", "maintenance_benchmark"),
                             ("GITHUB_JOB", "coding-comparison"), ("RUNNER_ENVIRONMENT", "self-hosted"),
                             ("GITHUB_REPOSITORY_ID", "1"), ("RUNNER_ARCH", "ARM64")):
                with patch.dict(os.environ, {**env, key: bad}), self.assertRaises(ValueError):
                    bench.ci_dispatch()
            for target, bad in ((run, {"workflow_id": 1}), (run, {"run_attempt": 2}),
                                (run, {"head_sha": "0" * 40}), (meta, {"private": True}),
                                (ref["object"], {"sha": "0" * 40})):
                with patch.dict(os.environ, env), patch.dict(target, bad), self.assertRaises(ValueError):
                    bench.ci_dispatch()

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
