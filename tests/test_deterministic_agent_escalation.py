"""Exercise the actual router shell with bounded, local GitHub observations."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/deterministic-agent-escalation.yml"
GH_FIXTURE = r'''import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
with Path(os.environ["GH_CALLS"]).open("a", encoding="utf-8") as stream:
    stream.write(json.dumps(args) + "\n")
fixture = json.loads(Path(os.environ["GH_FIXTURE"]).read_text(encoding="utf-8"))
if args[:2] == ["api", "-X"]:
    status = next(item.split("=", 1)[1] for item in args if item.startswith("status="))
    response = fixture[status]
elif args[:2] == ["workflow", "run"]:
    response = fixture["dispatch"]
elif args[:2] == ["run", "list"]:
    # Permit the old count query only to demonstrate its error-to-zero regression.
    response = {"exit_code": 1, "body": ""}
else:
    raise AssertionError(args)
body = response.get("body", "")
print(body if isinstance(body, str) else json.dumps(body))
if response.get("exit_code", 0):
    print("untrusted provider diagnostic", file=sys.stderr)
sys.exit(response.get("exit_code", 0))
'''


def inventory(status: str, count: int, *, first_id: int = 1, total: int | None = None) -> dict:
    return {
        "total_count": count if total is None else total,
        "workflow_runs": [{"id": first_id + index, "status": status} for index in range(count)],
    }


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq"), "native bash and jq required")
class DeterministicAgentEscalationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        cls.step = next(step for step in cls.workflow["jobs"]["route"]["steps"] if "run" in step)

    def run_router(self, *, queued=None, running=None, api_failure=None, dispatch_exit=0, env=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bin").mkdir()
            (root / "config").mkdir()
            (root / ".github/workflows").mkdir(parents=True)
            (root / "config/workflow-pairing-registry.json").write_text(json.dumps({
                "deterministic_to_agent": {"policy-gate.yml": "agent-ci-failure-fixer.yml"},
            }), encoding="utf-8")
            (root / ".github/workflows/agent-ci-failure-fixer.yml").write_text(
                "on:\n  workflow_dispatch:\n    inputs:\n      pr_number:\n", encoding="utf-8",
            )
            gh = root / "bin/gh"
            gh.write_text(f"#!{sys.executable}\n{GH_FIXTURE}", encoding="utf-8")
            gh.chmod(0o700)
            fixture = {
                "queued": {"body": inventory("queued", 0) if queued is None else queued},
                "in_progress": {"body": inventory("in_progress", 0) if running is None else running},
                "dispatch": {"exit_code": dispatch_exit},
            }
            if api_failure:
                fixture[api_failure]["exit_code"] = 1
            (root / "fixture.json").write_text(json.dumps(fixture), encoding="utf-8")
            script = root / "router.sh"
            script.write_text(self.step["run"], encoding="utf-8")
            environment = os.environ | {
                "PATH": f"{root / 'bin'}:{os.environ['PATH']}",
                "GH_TOKEN": "fixture-token-must-not-be-retained",
                "GH_FIXTURE": str(root / "fixture.json"),
                "GH_CALLS": str(root / "calls.jsonl"),
                "RUNNER_TEMP": str(root),
                "REPO_NAME": "edithatogo/repository-standards",
                "GITHUB_REPOSITORY_ID": "1318044577",
                "GITHUB_RUN_ID": "200",
                "GITHUB_RUN_ATTEMPT": "1",
                "GITHUB_SHA": "a" * 40,
                "EVENT_NAME": "workflow_run",
                "INPUT_SOURCE_WF": "",
                "INPUT_PR_NUMBER": "",
                "INPUT_DRY_RUN": "false",
                "RUN_PATH": ".github/workflows/policy-gate.yml",
                "RUN_PR_NUMBER": "37",
                "RUN_ID": "100",
                "RUN_ATTEMPT": "2",
                "RUN_HEAD_SHA": "b" * 40,
                "RUN_HEAD_REPOSITORY": "edithatogo/repository-standards",
                "RUN_HEAD_REPOSITORY_ID": "1318044577",
                "RUN_EVENT": "push",
            } | (env or {})
            result = subprocess.run(
                ["bash", str(script)], cwd=root, env=environment,
                capture_output=True, text=True, timeout=15, check=False,
            )
            calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
            receipt_path = root / "deterministic-agent-escalation.json"
            receipt = json.loads(receipt_path.read_text()) if receipt_path.is_file() else None
            if receipt is not None:
                self.assertEqual(receipt_path.stat().st_mode & 0o777, 0o600)
                self.assertNotIn("fixture-token", receipt_path.read_text())
                self.assertNotIn("untrusted provider diagnostic", receipt_path.read_text())
            return result, calls, receipt

    def assert_no_dispatch(self, calls):
        self.assertFalse(any(call[:2] == ["workflow", "run"] for call in calls), calls)

    def test_unavailable_capacity_is_not_zero(self):
        for status in ("queued", "in_progress"):
            with self.subTest(status=status):
                result, calls, receipt = self.run_router(api_failure=status)
                self.assertNotEqual(result.returncode, 0)
                self.assert_no_dispatch(calls)
                self.assertEqual(receipt["disposition"], "capacity_unavailable")
                self.assertIsNone(receipt["capacity"]["exact_count"])
                self.assertEqual(receipt["source"]["run_id"], "100")

    def test_incomplete_or_malformed_inventory_never_admits(self):
        invalid = [
            "not-json", {}, {"total_count": 1, "workflow_runs": []},
            {"total_count": -1, "workflow_runs": []},
            {"total_count": True, "workflow_runs": []},
            {"total_count": 0.5, "workflow_runs": []},
            inventory("in_progress", 1),
            {"total_count": 1, "workflow_runs": [{"id": True, "status": "queued"}]},
            {"total_count": 1, "workflow_runs": [{"id": 0, "status": "queued"}]},
            {"total_count": 2, "workflow_runs": [{"id": 1, "status": "queued"}] * 2},
            inventory("queued", 11, total=30),
        ]
        for response in invalid:
            with self.subTest(response=response):
                result, calls, receipt = self.run_router(queued=response)
                self.assertNotEqual(result.returncode, 0)
                self.assert_no_dispatch(calls)
                self.assertEqual(receipt["disposition"], "capacity_unavailable")
                self.assertEqual(receipt["capacity"]["observation"], "unavailable")

    def test_duplicate_run_across_status_observations_is_held(self):
        result, calls, receipt = self.run_router(
            queued=inventory("queued", 1), running=inventory("in_progress", 1),
        )
        self.assertNotEqual(result.returncode, 0)
        self.assert_no_dispatch(calls)
        self.assertEqual(receipt["disposition"], "capacity_unavailable")

    def test_each_status_requires_exactly_one_response(self):
        combined = json.dumps(inventory("queued", 0)) + "\n" + json.dumps(inventory("in_progress", 0))
        result, calls, receipt = self.run_router(queued=combined, running="")
        self.assertNotEqual(result.returncode, 0)
        self.assert_no_dispatch(calls)
        self.assertEqual(receipt["disposition"], "capacity_unavailable")

    def test_full_and_truncated_at_capacity_observations_are_retained(self):
        cases = [
            (inventory("queued", 6), inventory("in_progress", 6, first_id=100), 12, 12),
            (inventory("queued", 12), inventory("in_progress", 0), 12, 12),
            (inventory("queued", 12, total=100), inventory("in_progress", 0), None, 12),
        ]
        for queued, running, exact, lower_bound in cases:
            with self.subTest(total=queued["total_count"], exact=exact):
                result, calls, receipt = self.run_router(queued=queued, running=running)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_no_dispatch(calls)
                self.assertEqual(receipt["disposition"], "deferred_capacity")
                self.assertEqual(receipt["capacity"]["exact_count"], exact)
                self.assertEqual(receipt["capacity"]["observed_lower_bound"], lower_bound)
                self.assertEqual(receipt["source"]["head_sha"], "b" * 40)
                self.assertFalse(receipt["dispatch"]["attempted"])

    def test_complete_filtered_inventory_below_threshold_allows_only_dry_run(self):
        result, calls, receipt = self.run_router(
            queued=inventory("queued", 5), running=inventory("in_progress", 6, first_id=100),
            env={"INPUT_DRY_RUN": "true"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_no_dispatch(calls)
        self.assertEqual(receipt["disposition"], "dry_run")
        self.assertEqual(receipt["capacity"], {
            "threshold": 12, "statuses": ["queued", "in_progress"],
            "observation": "complete", "exact_count": 11, "observed_lower_bound": 11,
        })
        self.assertEqual(calls, [
            ["api", "-X", "GET", "repos/edithatogo/repository-standards/actions/runs",
             "-f", f"status={status}", "-F", "per_page=12"]
            for status in ("queued", "in_progress")
        ])

    def test_dispatch_preserves_source_identity_and_existing_arguments(self):
        result, calls, receipt = self.run_router()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls[-1], [
            "workflow", "run", "agent-ci-failure-fixer.yml", "-R", "edithatogo/repository-standards",
            "--ref", "main", "-f", "dry_run=false", "-f", "pr_number=37",
        ])
        self.assertEqual(receipt["source"], {
            "workflow": "policy-gate.yml", "path": ".github/workflows/policy-gate.yml",
            "run_id": "100", "run_attempt": "2", "head_sha": "b" * 40, "event": "push",
            "head_repository": "edithatogo/repository-standards", "head_repository_id": "1318044577",
        })
        self.assertEqual(receipt["router"], {
            "run_id": "200", "run_attempt": "1", "head_sha": "a" * 40, "event": "workflow_run",
        })
        self.assertEqual(receipt["disposition"], "dispatch_acknowledged")
        self.assertEqual(receipt["dispatch"], {
            "attempted": True, "acknowledged": True, "execution_verified": False,
        })
        self.assertEqual(receipt["authority"], "observation_only")

    def test_ambiguous_dispatch_failure_is_retained_without_retry(self):
        result, calls, receipt = self.run_router(dispatch_exit=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sum(call[:2] == ["workflow", "run"] for call in calls), 1)
        self.assertEqual(receipt["disposition"], "dispatch_unconfirmed")
        self.assertEqual(receipt["dispatch"], {
            "attempted": True, "acknowledged": False, "execution_verified": False,
        })
        self.assertEqual(receipt["exit_code"], 1)

    def test_manual_input_precedence_is_preserved(self):
        result, calls, receipt = self.run_router(env={
            "EVENT_NAME": "workflow_dispatch", "INPUT_SOURCE_WF": "path/policy-gate.yml",
            "INPUT_PR_NUMBER": "99", "RUN_PATH": "", "RUN_ID": "", "RUN_ATTEMPT": "",
            "RUN_HEAD_SHA": "", "RUN_EVENT": "", "RUN_HEAD_REPOSITORY": "",
            "RUN_HEAD_REPOSITORY_ID": "",
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls[-1][-1], "pr_number=99")
        self.assertIsNone(receipt["source"]["run_id"])
        self.assertEqual(receipt["source"]["workflow"], "policy-gate.yml")
        self.assertEqual(receipt["router"]["event"], "workflow_dispatch")

    def test_unroutable_sources_retain_no_dispatch_dispositions(self):
        for path, expected in (("", "no_source"), (".github/workflows/unmapped.yml", "no_mapping")):
            with self.subTest(path=path):
                result, calls, receipt = self.run_router(env={"RUN_PATH": path})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_no_dispatch(calls)
                self.assertEqual(receipt["disposition"], expected)

    def test_receipt_fields_are_bounded_without_retaining_raw_provider_output(self):
        result, calls, receipt = self.run_router(env={"RUN_PATH": "x" * 4000, "RUN_PR_NUMBER": "9" * 4000})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_no_dispatch(calls)
        self.assertIsNone(receipt["source"]["path"])
        self.assertIsNone(receipt["source"]["workflow"])
        self.assertIsNone(receipt["pr_number"])
        self.assertLess(len(json.dumps(receipt)), 8192)

    def test_disposition_artifact_is_retained_on_failure_with_existing_pin(self):
        job = self.workflow["jobs"]["route"]
        upload = next(step for step in job["steps"] if str(step.get("uses", "")).startswith("actions/upload-artifact@"))
        self.assertEqual(upload["uses"], "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9")
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/deterministic-agent-escalation.json")
        self.assertEqual(upload["with"]["retention-days"], 30)
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "read"})
        self.assertEqual(job["timeout-minutes"], 5)


if __name__ == "__main__":
    unittest.main()
