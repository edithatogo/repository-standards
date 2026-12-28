"""Shared observer behavior, consumer isolation and real central intake fairness."""

from __future__ import annotations

import copy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import unquote

from _github_api import GitHubAPIError
import repository_maintenance as maintenance

ROOT = Path(__file__).resolve().parents[1]

SOURCE = "a" * 40
HEAD = "b" * 40
STANDARDS = "c" * 40
REPOSITORY = "edithatogo/pelican-bench"
REPOSITORY_ID = 1318907000


def raw_config() -> dict:
    return {
        "schema_version": 1,
        "repository": "edithatogo/pelican-bench",
        "repository_id": 1318907000,
        "default_branch": "main",
        "dependency_updates": {
            "owner": "renovate", "preset": "github>edithatogo/renovate-config",
            "automerge_scope": "reviewed_allowlist", "native_required_checks": True,
        },
        "required_checks": ["python (3.14)"],
        "preservation_directives": ["Read AGENTS.md and the owning track; preserve native checks."],
        "standards": {"repository": "edithatogo/repository-standards", "revision": STANDARDS},
        "agent": {
            "mode": "handoff_only",
            "max_prs_per_run": 2,
            "max_repair_iterations": 2,
            "track": "t20-maturity-drift-releases-and-maintenance",
        },
    }


def enrollment() -> dict:
    data = raw_config()
    return {**{key: value for key, value in data.items()
               if key not in {"schema_version", "repository", "standards"}},
            "schedule": "11,41 * * * *", "wakeup_workflows": ["CI"]}


def validate(value: dict, *, enrolled: dict | None = None, **identity):
    return maintenance.validate_config(value, enrollment() if enrolled is None else enrolled,
        **{"repository": REPOSITORY, "repository_id": REPOSITORY_ID,
           "default_branch": "main", "standards_revision": STANDARDS, **identity})


def config() -> maintenance.ObserverContext:
    return validate(raw_config())


def planned(number: int = 7, disposition: str = "inspect_merge_candidate") -> dict:
    return {"number": number, "head_sha": HEAD, "base_sha": SOURCE, "disposition": disposition}


def run() -> dict:
    return {
        "workflow_id": 2,
        "run_id": 3,
        "attempt": 1,
        "status": "completed",
        "conclusion": "success",
    }


def subject(number: int = 7, **changes) -> dict:
    return {
        "kind": "pr",
        "number": number,
        "head_sha": HEAD,
        "base_sha": SOURCE,
        "refs_stable": True,
        "historical_only": False,
        "run_coverage": {"complete": True},
        "state": "exact_runs_observed",
        "runs": [run()],
        **changes,
    }


def intake_result(subjects: list[dict] | None = None) -> dict:
    return {
        "state": "observed",
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "enumeration_complete": True,
        "subjects": [subject()] if subjects is None else subjects,
        "write_authorized": False,
        "rerun_authorized": False,
        "merge_authorized": False,
        "repair_verified": False,
        "all_checks_green_verified": False,
        "continuation_write_authorized": False,
    }


def archive_packet(receipt: dict, queue: dict | None = None, *, context=None) -> bytes:
    output = io.BytesIO()
    queue = maintenance.queue_document(context or config(), receipt, []) if queue is None else queue
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("maintenance-receipt.json", maintenance.encode(receipt))
        archive.writestr("agent-work-queue.json", maintenance.encode(queue))
    return output.getvalue()


def saved_position(number: int | None, source: str = SOURCE) -> bytes:
    receipt = maintenance.base_receipt(config(), source)
    receipt["pr_position_cursor"].update(last_attempted_pr=number, cycle_ceiling_pr=number)
    return archive_packet(receipt)


def observer_run(number: int = 80, *, context=None, **changes) -> dict:
    context = context or config()
    return {
        "id": number,
        "run_attempt": 1,
        "head_sha": SOURCE,
        "path": maintenance.WORKFLOW_PATH,
        "head_branch": context.default_branch,
        "event": "schedule",
        "status": "completed",
        "conclusion": "success",
        "repository": {"id": context.repository_id},
        "head_repository": {"id": context.repository_id},
        **changes,
    }


class CursorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = saved_position(7)
        self.runs = [observer_run()]
        self.calls: list[str] = []
        self.downloads: list[int] = []

    def get(self, path: str, **_query) -> dict:
        self.calls.append(path)
        if path.endswith("/repository-maintenance.yml/runs"):
            return {"workflow_runs": self.runs}
        if "/compare/" in path:
            source = path.rsplit("/", 1)[1].split("...")[0]
            return {
                "status": "ahead",
                "behind_by": 0,
                "base_commit": {"sha": source},
                "merge_base_commit": {"sha": source},
            }
        number = int(path.split("/runs/")[1].split("/")[0])
        return {
            "total_count": 1,
            "artifacts": [
                {
                    "id": number + 1000,
                    "expired": False,
                    "name": f"repository-maintenance-{number}-1",
                    "size_in_bytes": len(self.payload),
                }
            ],
        }

    def archive(self, artifact_id: int) -> bytes:
        self.downloads.append(artifact_id)
        return self.payload

    def restore(self, source: str = SOURCE) -> tuple[int | None, int | None, str]:
        return maintenance.restore_position(self.get, self.archive, config(), source)

    def test_restores_only_numeric_position_and_survives_new_main_commits(self) -> None:
        self.assertEqual(self.restore(), (7, 7, "restored"))
        self.assertEqual(self.restore("c" * 40), (7, 7, "restored"))
        self.assertTrue(any("/compare/" in path for path in self.calls))
        self.runs = [observer_run(head_sha="d" * 40)]
        self.assertEqual(self.restore(), (7, 7, "restored"))

    def test_pr_wrong_workflow_foreign_repo_or_failed_runs_are_never_downloaded(self) -> None:
        for changes in (
            {"event": "pull_request"},
            {"path": ".github/workflows/ci.yml"},
            {"head_branch": "feature"},
            {"conclusion": "failure"},
            {"repository": {"id": 9}},
            {"head_repository": {"id": 9}},
            {"id": True},
        ):
            with self.subTest(changes=changes):
                self.runs = [observer_run(**changes)]
                self.assertEqual(self.restore(), (None, None, "missing"))
        self.assertEqual(self.downloads, [])

    def test_wrong_pin_or_packet_binding_is_rejected(self) -> None:
        for mutate in (
            lambda item: item.update(repository="other/project"),
            lambda item: item.update(standards_revision="d" * 40),
            lambda item: item.update(write_authorized=True),
            lambda item: item["pr_position_cursor"].update(last_attempted_pr=True),
            lambda item: item["pr_position_cursor"].update(cycle_ceiling_pr=True),
            lambda item: item["pr_position_cursor"].update(cycle_ceiling_pr=6),
            lambda item: item["pr_position_cursor"].update(cycle_ceiling_pr=None),
            lambda item: item["pr_position_cursor"].update(last_attempted_pr=None),
            lambda item: item["pr_position_cursor"].pop("cycle_ceiling_pr"),
        ):
            receipt = maintenance.base_receipt(config(), SOURCE)
            receipt["pr_position_cursor"].update(last_attempted_pr=7, cycle_ceiling_pr=7)
            mutate(receipt)
            self.payload = archive_packet(receipt)
            self.assertEqual(self.restore(), (None, None, "invalid"))
        receipt = maintenance.base_receipt(config(), SOURCE)
        queue = maintenance.queue_document(config(), receipt, [])
        queue["receipt_sha256"] = "0" * 64
        self.payload = archive_packet(receipt, queue)
        self.assertEqual(self.restore(), (None, None, "invalid"))

    def test_missing_invalid_and_provider_unavailable_are_distinct(self) -> None:
        self.runs = []
        self.assertEqual(self.restore(), (None, None, "missing"))
        self.runs = [observer_run()]
        self.payload = b"not a ZIP archive"
        self.assertEqual(self.restore(), (None, None, "invalid"))
        forbidden = HTTPError("https://api.github.com", 403, "private error", None, None)
        self.addCleanup(forbidden.close)
        failing = Mock(side_effect=forbidden)
        self.assertEqual(
            maintenance.restore_position(failing, self.archive, config(), SOURCE),
            (None, None, "unavailable"),
        )
        not_found = HTTPError("https://api.github.com", 404, "missing", None, None)
        self.addCleanup(not_found.close)
        missing = Mock(side_effect=not_found)
        self.assertEqual(
            maintenance.restore_position(missing, self.archive, config(), SOURCE),
            (None, None, "missing"),
        )
        failing_download = Mock(side_effect=maintenance.ObservationError("command_unavailable"))
        self.assertEqual(
            maintenance.restore_position(self.get, failing_download, config(), SOURCE),
            (None, None, "unavailable"),
        )

    def test_failure_stage_is_reset_when_inspecting_the_next_run(self) -> None:
        self.runs = [observer_run(80), observer_run(79, event=[])]
        get = Mock(side_effect=[
            {"workflow_runs": self.runs},
            {"total_count": 0, "artifacts": []},
        ])
        scheduling = {}
        self.assertEqual(
            maintenance.restore_position(get, self.archive, config(), SOURCE, scheduling=scheduling),
            (None, None, "unavailable"),
        )
        self.assertEqual(scheduling, {"cursor_failure": {"stage": "runs"}})
        self.assertEqual(self.downloads, [])

    def test_probe_cap_is_fixed_and_bad_archives_are_never_extracted(self) -> None:
        self.runs = [observer_run(number) for number in range(80, 90)]
        self.payload = b"bad archive"
        self.assertEqual(self.restore(), (None, None, "invalid"))
        self.assertEqual(len(self.downloads), maintenance.MAX_CURSOR_PROBES)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("../outside.json", "PRIVATE_PROSE")
            archive.writestr("agent-work-queue.json", "{}")
        with self.assertRaisesRegex(maintenance.ObservationError, "cursor_archive_members"):
            maintenance.cursor_packet(output.getvalue(), config())
        with self.assertRaisesRegex(maintenance.ObservationError, "cursor_archive_size"):
            maintenance.cursor_packet(b"x" * (maintenance.MAX_CURSOR_ARCHIVE_BYTES + 1), config())

    def test_structured_provider_errors_distinguish_only_initial_cursor_404(self) -> None:
        for status, state in ((404, "missing"), (503, "unavailable"), (None, "unavailable")):
            with self.subTest(status=status):
                get = Mock(side_effect=GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status))
                self.assertEqual(maintenance.restore_position(get, self.archive, config(), SOURCE),
                                 (None, None, state))
                get.assert_called_once()
        for scope in ("artifacts", "comparison", "download"):
            with self.subTest(scope=scope):
                def get(path, **query):
                    if (scope == "artifacts" and path.endswith("/artifacts") or
                            scope == "comparison" and "/compare/" in path):
                        raise GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=404)
                    return self.get(path, **query)
                archive = (Mock(side_effect=GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=404))
                           if scope == "download" else self.archive)
                self.assertEqual(maintenance.restore_position(get, archive, config(), "d" * 40),
                                 (None, None, "unavailable"))

    def test_corrupt_deflate_stream_is_rejected_without_crashing_the_observer(self) -> None:
        raw = bytearray(self.payload)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            member = archive.infolist()[0]
            offset = member.header_offset + 30 + len(member.filename.encode()) + len(member.extra)
        raw[offset : offset + 3] = b"\xff\xff\xff"
        self.payload = bytes(raw)
        self.assertEqual(self.restore(), (None, None, "invalid"))

    def test_every_request_and_download_shares_one_budget_and_deadline(self) -> None:
        provider, download = Mock(return_value={}), Mock(return_value=b"zip")
        with patch.object(maintenance, "MAX_OBSERVATION_READS", 4):
            budget = maintenance.ReadBudget(provider, download)
            budget.reserve = 2
            budget.get("/fixture")
            budget.archive(7)
            with self.assertRaisesRegex(maintenance.ObservationError, "observation_request_budget"):
                budget.get("/not-issued")
            budget.reserve = 0
            budget.get("/final-ref-one")
            budget.get("/final-ref-two")
            self.assertEqual(budget.requests, 4)
            self.assertEqual(provider.call_count, 3)
        budget = maintenance.ReadBudget(provider, download)
        budget.deadline = 0
        with self.assertRaisesRegex(maintenance.ObservationError, "observation_time_budget"):
            budget.archive(8)
        self.assertEqual(download.call_count, 1)


class CentralFixture:
    """Native provider shapes for the central collector, including its cheap-branch trap."""

    def __init__(self, count: int = 8, *, context=None) -> None:
        self.context = context or config()
        self.paths = []
        self.source = SOURCE
        self.heads = {number: f"{number + 100:040x}" for number in range(1, count + 1)}
        self.previous: bytes | None = None
        self.calls = 0
        self.history_run = observer_run(context=self.context)

    def pr_rows(self) -> list[dict]:
        return [
            {
                "number": number,
                "isDraft": False,
                "isCrossRepository": False,
                "headRefName": f"feature-{number:02}",
                "headRefOid": sha,
                "baseRefName": self.context.default_branch,
                "baseRefOid": self.source,
                "labels": [],
                "reviewDecision": "",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}],
            }
            for number, sha in sorted(self.heads.items())
        ]

    def native_pr(self, number: int) -> dict:
        return {
            "number": number,
            "draft": False,
            "head": {
                "repo": {"id": self.context.repository_id},
                "ref": f"feature-{number:02}",
                "sha": self.heads[number],
            },
            "base": {"repo": {"id": self.context.repository_id}, "ref": self.context.default_branch, "sha": self.source},
        }

    def native_run(self, number: int | None = None, run_id: int = 3, workflow: int = 2) -> dict:
        return {
            "id": run_id,
            "workflow_id": workflow,
            "run_attempt": 1,
            "repository": {"id": self.context.repository_id},
            "head_repository": {"id": self.context.repository_id},
            "head_sha": self.source if number is None else self.heads[number],
            "head_branch": self.context.default_branch if number is None else f"feature-{number:02}",
            "event": "push" if number is None else "pull_request",
            "status": "completed",
            "conclusion": "failure" if number is None else "success",
            "created_at": "2026-12-15T00:00:00Z",
            "pull_requests": [] if number is None else [self.native_pr(number)],
            "path": ".github/workflows/ci.yml",
        }

    def get(self, path: str, **query) -> dict | list:
        self.calls += 1
        self.paths.append((path, query))
        root = "/repos/" + self.context.repository
        if path == root:
            return {
                "id": self.context.repository_id,
                "full_name": self.context.repository,
                "owner": {"login": "edithatogo"},
                "default_branch": self.context.default_branch,
                "private": False,
                "visibility": "public",
                "archived": False,
                "disabled": False,
                "fork": False,
            }
        if path.endswith("/repository-maintenance.yml/runs"):
            return {"workflow_runs": [self.history_run] if self.previous is not None else []}
        if path.endswith("/artifacts"):
            return {
                "total_count": 1,
                "artifacts": [
                    {
                        "id": 1080,
                        "name": "repository-maintenance-80-1",
                        "expired": False,
                        "size_in_bytes": len(self.previous or b""),
                    }
                ],
            }
        if "/compare/" in path:
            source = path.rsplit("/", 1)[1].split("...")[0]
            return {
                "status": "ahead",
                "behind_by": 0,
                "base_commit": {"sha": source},
                "merge_base_commit": {"sha": source},
            }
        if path.endswith(("/branches", "/pulls")):
            rows = (
                [{"name": self.context.default_branch, "commit": {"sha": self.source}}]
                + [
                    {"name": f"feature-{number:02}", "commit": {"sha": sha}}
                    for number, sha in self.heads.items()
                ]
                if path.endswith("/branches")
                else [self.native_pr(number) for number in sorted(self.heads)]
            )
            start = (query.get("page", 1) - 1) * query.get("per_page", 100)
            return rows[start : start + query.get("per_page", 100)]
        if "/git/ref/heads/" in path:
            ref = unquote(path.split("/git/ref/heads/", 1)[1])
            sha = self.source if ref == self.context.default_branch else self.heads[int(ref.removeprefix("feature-"))]
            return {"ref": "refs/heads/" + ref, "object": {"type": "commit", "sha": sha}}
        if path.endswith("/actions/runs"):
            sha = query["head_sha"]
            if sha == self.source:
                runs = [self.native_run(), self.native_run(run_id=5, workflow=8)]
            else:
                number = next(number for number, value in self.heads.items() if value == sha)
                runs = [self.native_run(number, run_id=number + 100)]
            return {"total_count": len(runs), "workflow_runs": runs}
        if path.endswith("/jobs"):
            return {"total_count": 0, "jobs": []}
        raise AssertionError("Unexpected fixture API path: " + path)

    def archive(self, artifact_id: int) -> bytes:
        if artifact_id != 1080 or self.previous is None:
            raise AssertionError("Unexpected fixture artifact")
        return self.previous


class PinnedCentralFairnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Exercise the actual central source under test on every run, including local CI.
        import pr_integration_plan
        import public_ci_failure_intake
        cls.planner, cls.intake = pr_integration_plan, public_ci_failure_intake
        for module in (cls.planner, cls.intake):
            if Path(module.__file__).resolve().parent != ROOT / "scripts":
                raise AssertionError("Fixture imported an unrelated source tree")

    def collect_fixture(self, fixture: CentralFixture) -> tuple[dict, dict]:
        before = fixture.calls
        receipt, queue = maintenance.collect(
            config(),
            fixture.source,
            self.planner,
            self.intake,
            fixture.get,
            lambda: json.dumps(fixture.pr_rows()).encode(),
            fixture.archive,
        )
        self.assertLessEqual(receipt["scheduling"]["intake_passes"], 2)
        self.assertLessEqual(receipt["scheduling"]["api_reads"], maintenance.MAX_OBSERVATION_READS)
        self.assertLessEqual(fixture.calls - before, maintenance.MAX_OBSERVATION_READS)
        self.assertFalse(receipt["snapshot_complete"])
        self.assertFalse(receipt["all_checks_green_verified"])
        fixture.previous = archive_packet(receipt, queue)
        return receipt, queue

    def test_empty_cycle_keeps_native_diagnostics_and_resumes_on_arrival(self) -> None:
        fixture = CentralFixture(count=0)
        fixture.previous = saved_position(7)
        receipt, queue = self.collect_fixture(fixture)
        self.assertEqual(receipt["scheduling"]["cursor_state"], "not_needed")
        self.assertFalse(any("/repository-maintenance.yml/runs" in p for p, _ in fixture.paths))
        self.assertEqual(len(receipt["default_branch_diagnostics"]), 2)
        self.assertEqual(receipt["state"], "observed")
        self.assertFalse(receipt["applicable_checks_complete"])
        self.assertEqual(queue["tasks"], [])
        fixture.heads[8] = HEAD
        receipt, _ = self.collect_fixture(fixture)
        self.assertEqual(receipt["scheduling"]["cursor_state"], "missing")
        self.assertEqual(receipt["scheduling"]["selected_pr"], 8)
        self.assertEqual(receipt["pr_position_cursor"]["last_attempted_pr"], 8)

    def test_real_central_branch_jump_starvation_is_repaired_for_every_pr(self) -> None:
        fixture = CentralFixture()
        continuation = None
        attempted = set()
        for _ in range(20):
            result = self.intake.inspect(
                fixture.get,
                "pelican-bench",
                continuation=continuation,
                checkpoint_at="2026-12-15T00:00:00Z",
            )
            self.assertLessEqual(result["api_requests"], 32)
            attempted.update(
                row["number"]
                for row in result["subjects"]
                if row.get("kind") == "pr" and maintenance.subject_attempted(row)
            )
            continuation = result["continuation_proposal"]
        self.assertTrue(
            {7, 8}.isdisjoint(attempted), "The original branch-jump regression must reproduce"
        )
        focused = []
        for expected in range(1, 9):
            receipt, queue = self.collect_fixture(fixture)
            self.assertEqual(receipt["pr_position_cursor"]["last_attempted_pr"], expected)
            self.assertEqual(queue["tasks"][0]["number"], expected)
            if receipt["scheduling"]["intake_passes"] == 2:
                focused.append(expected)
        self.assertTrue({7, 8}.issubset(focused))

    def test_numeric_position_survives_changed_heads_main_and_closed_cursor_pr(self) -> None:
        fixture = CentralFixture()
        for _ in range(6):
            self.collect_fixture(fixture)
        fixture.heads[6] = "e" * 40
        fixture.heads[7] = "f" * 40
        fixture.source = "c" * 40
        receipt, queue = self.collect_fixture(fixture)
        self.assertEqual(receipt["scheduling"]["cursor_state"], "restored")
        self.assertEqual(queue["tasks"][0]["number"], 7)
        self.assertEqual(queue["tasks"][0]["head_sha"], "f" * 40)
        self.assertEqual(queue["tasks"][0]["base_sha"], fixture.source)
        del fixture.heads[7]
        receipt, queue = self.collect_fixture(fixture)
        self.assertEqual(receipt["pr_position_cursor"]["last_attempted_pr"], 8)
        self.assertEqual(queue["tasks"][0]["number"], 8)

    def test_finite_cycle_revisits_stable_prs_despite_continuous_new_arrivals(self) -> None:
        fixture = CentralFixture()
        fixture.previous = saved_position(8)
        revisited = []
        ceilings = []
        for newcomer in range(9, 29):
            if newcomer > 9:
                del fixture.heads[newcomer - 1]
            fixture.heads[newcomer] = f"{newcomer + 100:040x}"
            receipt, queue = self.collect_fixture(fixture)
            revisited.append(queue["tasks"][0]["number"])
            ceilings.append(receipt["pr_position_cursor"]["cycle_ceiling_pr"])
        self.assertEqual(revisited[:8], list(range(1, 9)))
        self.assertEqual(revisited[8:16], list(range(1, 9)))
        self.assertEqual(ceilings[:8], [9] * 8)
        self.assertEqual(ceilings[8:16], [17] * 8)

    def test_new_stable_pr_joins_the_next_finite_cycle(self) -> None:
        fixture = CentralFixture()
        self.collect_fixture(fixture)
        fixture.heads[9] = f"{109:040x}"
        selected = []
        for _ in range(16):
            receipt, queue = self.collect_fixture(fixture)
            selected.append(queue["tasks"][0]["number"])
        self.assertEqual(selected[:7], list(range(2, 9)))
        self.assertEqual(selected[7:], list(range(1, 10)))
        self.assertEqual(receipt["pr_position_cursor"]["cycle_ceiling_pr"], 9)

    def test_outer_request_exhaustion_retains_partial_state_without_false_progress(self) -> None:
        fixture = CentralFixture()
        receipt = maintenance.base_receipt(config(), SOURCE)
        receipt["pr_position_cursor"].update(last_attempted_pr=6, cycle_ceiling_pr=8)
        fixture.previous = archive_packet(receipt)
        with patch.object(maintenance, "MAX_OBSERVATION_READS", 14):
            receipt, queue = self.collect_fixture(fixture)
        self.assertEqual(receipt["pr_position_cursor"]["last_attempted_pr"], 6)
        self.assertEqual(receipt["pr_position_cursor"]["cycle_ceiling_pr"], 8)
        self.assertEqual(queue["tasks"], [])
        self.assertIn("observation_request_budget", receipt["holds"])
        self.assertFalse(receipt["ci_inventory_complete"])
        self.assertFalse(receipt["applicable_checks_complete"])

    def test_outer_time_exhaustion_stops_without_an_artifact_claiming_observation(self) -> None:
        fixture = CentralFixture()
        with (
            patch.object(maintenance, "MAX_OBSERVATION_SECONDS", 0),
            self.assertRaisesRegex(maintenance.ObservationError, "observation_time_budget"),
        ):
            self.collect_fixture(fixture)


class AdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.planner = SimpleNamespace(
            load_observations=Mock(side_effect=json.loads),
            plan=Mock(
                return_value={
                    "mode": "plan_only",
                    "write_authorized": False,
                    "pull_requests": [planned()],
                }
            ),
        )
        self.intake = SimpleNamespace(
            inspect=Mock(return_value=intake_result()),
            CONCLUSIONS=frozenset({"success", "failure", "startup_failure"}),
            STATUSES=frozenset({"completed", "in_progress"}),
        )
        self.metadata = {
            "id": REPOSITORY_ID,
            "full_name": REPOSITORY,
            "default_branch": "main",
            "visibility": "public",
            "private": False,
            "archived": False,
            "disabled": False,
            "fork": False,
        }
        self.main_ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SOURCE}}
        self.paths: list[str] = []

    def get(self, path: str, **_query) -> dict:
        self.paths.append(path)
        if path.endswith("/actions/workflows/repository-maintenance.yml/runs"):
            return {"workflow_runs": []}
        if path == "/repos/" + REPOSITORY:
            return copy.deepcopy(self.metadata)
        self.assertEqual(path, "/repos/" + REPOSITORY + "/git/ref/heads/main")
        return copy.deepcopy(self.main_ref)

    def collect(self, raw: bytes = b'[{"number":7}]') -> tuple[dict, dict]:
        return maintenance.collect(
            config(), SOURCE, self.planner, self.intake, self.get, lambda: raw
        )

    def test_delegates_to_exact_central_policies_and_never_confers_authority(self) -> None:
        raw = b'[{"number":7,"title":"ignored provider prose"}]'
        receipt, queue = self.collect(raw)
        self.planner.load_observations.assert_called_once_with(raw)
        self.planner.plan.assert_called_once_with(json.loads(raw), "main")
        self.intake.inspect.assert_called_once()
        self.assertEqual(self.intake.inspect.call_args.args[1], "pelican-bench")
        self.assertRegex(
            self.intake.inspect.call_args.kwargs["checkpoint_at"],
            r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$",
        )
        self.assertEqual(
            queue["receipt_sha256"], hashlib.sha256(maintenance.encode(receipt)).hexdigest()
        )
        self.assertEqual(len(queue["tasks"]), 1)
        for item in (receipt, queue, queue["tasks"][0]):
            self.assertEqual(item["repository_id"], REPOSITORY_ID)
            self.assertEqual(item["source_revision"], SOURCE)
            self.assertEqual(item["standards_revision"], STANDARDS)
            self.assertEqual(item["agent_execution_status"], "not_executed")
            for flag in (
                "write_authorized",
                "merge_authorized",
                "rerun_authorized",
                "inference_authorized",
                "repair_verified",
                "all_checks_green_verified",
            ):
                self.assertIs(item[flag], False)
        self.assertIs(receipt["snapshot_complete"], False)
        self.assertIs(receipt["applicable_checks_complete"], False)
        self.assertNotIn("ignored provider prose", maintenance.encode([receipt, queue]).decode())
        self.assertEqual(
            [path for path in self.paths if "/actions/" not in path],
            [
                "/repos/" + REPOSITORY,
                "/repos/" + REPOSITORY + "/git/ref/heads/main",
            ]
            * 2,
        )

    def test_central_holds_and_unknown_state_never_become_agent_tasks(self) -> None:
        # Draft, fork, label/review holds and unknown mergeability are central policy outputs.
        for disposition in ("hold", "wait"):
            with self.subTest(disposition=disposition):
                self.planner.plan.return_value["pull_requests"] = [planned(disposition=disposition)]
                receipt, queue = self.collect()
                self.assertEqual(receipt["pull_requests"][0]["disposition"], disposition)
                self.assertEqual(queue["tasks"], [])

    def test_overflow_is_explicit_and_is_never_truncated_into_an_empty_or_complete_plan(
        self,
    ) -> None:
        receipt, queue = self.collect(json.dumps([{}] * 101).encode())
        self.assertEqual(
            receipt["pr_inventory"],
            {"state": "capped", "complete": False, "count": 101, "maximum": 100},
        )
        self.assertIn("pr_inventory_overflow", receipt["holds"])
        self.assertEqual(queue["tasks"], [])
        self.planner.plan.assert_not_called()
        self.intake.inspect.assert_not_called()

    def test_unknown_malformed_and_oversized_inventory_fail_without_echoing_input(self) -> None:
        for raw in (
            b"{}",
            b'[{"number":1,"number":2}]',
            b"[NaN]",
            b"\xff",
            b"[",
            b" " * (maintenance.MAX_INPUT_BYTES + 1),
            json.dumps([{}] * 102).encode(),
        ):
            with self.subTest(size=len(raw)), self.assertRaises(maintenance.ObservationError):
                self.collect(raw)
        self.planner.plan.side_effect = ValueError("secret provider prose")
        with self.assertRaisesRegex(maintenance.ObservationError, "^pr_observation_invalid$"):
            self.collect()

    def test_empty_inventory_is_complete_but_grants_no_ci_acceptance(self) -> None:
        self.planner.plan.return_value["pull_requests"] = []
        with patch.object(maintenance, "restore_position", wraps=maintenance.restore_position) as restore:
            receipt, queue = self.collect(b"[]")
        restore.assert_not_called()
        self.intake.inspect.assert_called_once()
        self.assertEqual(receipt["scheduling"]["cursor_state"], "not_needed")
        self.assertEqual(receipt["scheduling"]["api_reads"], 4)
        self.assertIsNone(receipt["scheduling"]["selected_pr"])
        self.assertEqual(receipt["state"], "observed")
        self.assertFalse(receipt["snapshot_complete"])
        self.assertTrue(receipt["pr_inventory"]["complete"])
        self.assertEqual(receipt["pr_inventory"]["count"], 0)
        self.assertFalse(receipt["applicable_checks_complete"])
        self.assertEqual(queue["tasks"], [])
        for packet in (receipt, queue):
            for key, value in maintenance.authority().items():
                self.assertEqual(packet[key], value)

    def test_empty_inventory_does_not_skip_ci_or_final_source_checks(self) -> None:
        self.planner.plan.return_value["pull_requests"] = []
        self.intake.inspect.side_effect = GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=503)
        receipt, queue = self.collect(b"[]")
        self.assertEqual(receipt["holds"], ["ci_observation_unavailable", "ci_inventory_incomplete"])
        self.assertEqual(receipt["state"], "held")
        self.assertEqual(queue["tasks"], [])
        self.assertNotIn("PRIVATE_PROVIDER_PROSE", maintenance.encode(receipt).decode())

        def advance(*_args, **_kwargs):
            self.main_ref["object"]["sha"] = "b" * 40
            return intake_result()

        self.intake.inspect.side_effect = advance
        with self.assertRaisesRegex(maintenance.ObservationError, "default_branch_revision_changed"):
            self.collect(b"[]")

    def test_empty_plan_alone_cannot_bypass_continuation_reads(self) -> None:
        self.planner.plan.return_value["pull_requests"] = []
        with patch.object(maintenance, "restore_position", wraps=maintenance.restore_position) as restore:
            receipt, _ = self.collect()
        restore.assert_called_once()
        self.assertEqual(receipt["scheduling"]["cursor_state"], "missing")

    def test_cursor_diagnostic_excludes_malformed_status_and_provider_text(self) -> None:
        for status in (True, 399, 600, "PRIVATE_PROVIDER_PROSE"):
            def fail(path, status=status, **query):
                if "/actions/" in path:
                    raise GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status)
                return self.get(path, **query)

            receipt, queue = maintenance.collect(
                config(), SOURCE, self.planner, self.intake, fail, lambda: b'[{"number":7}]'
            )
            self.assertEqual(receipt["scheduling"]["cursor_failure"], {"stage": "runs"})
            self.assertEqual(queue["tasks"], [])
            self.assertNotIn("PRIVATE_PROVIDER_PROSE", maintenance.encode([receipt, queue]).decode())

    def test_non_http_failure_cannot_become_first_deployment(self) -> None:
        failure = ValueError("PRIVATE_PROVIDER_PROSE")
        failure.code = 404
        scheduling = {}
        result = maintenance.restore_position(
            Mock(side_effect=failure), self.fail, config(), SOURCE, scheduling=scheduling
        )
        self.assertEqual(result, (None, None, "unavailable"))
        self.assertEqual(scheduling, {"cursor_failure": {"stage": "runs"}})

    def test_structured_intake_failure_yields_an_empty_held_queue(self) -> None:
        for status in (503, None):
            with self.subTest(status=status):
                self.intake.inspect.side_effect = GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status)
                receipt, queue = self.collect()
                self.assertEqual(receipt["state"], "held")
                self.assertIn("ci_observation_unavailable", receipt["holds"])
                self.assertEqual(queue["tasks"], [])
                self.assertNotIn("PRIVATE_PROVIDER_PROSE", maintenance.encode([receipt, queue]).decode())

    def test_structured_cursor_errors_hold_collection_except_first_deployment_404(self) -> None:
        for scope, status in (("initial", 404), ("initial", 503), ("initial", None),
                              ("artifacts", 404), ("comparison", 404), ("download", 404)):
            with self.subTest(scope=scope, status=status):
                cursor = CursorTests()
                cursor.setUp()
                cursor.payload = saved_position(7, source="d" * 40)
                def get(path, **query):
                    if (scope == "initial" and path.endswith("/repository-maintenance.yml/runs") or
                            scope == "artifacts" and path.endswith("/artifacts") or
                            scope == "comparison" and "/compare/" in path):
                        raise GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status)
                    if "/actions/" in path or "/compare/" in path:
                        return cursor.get(path, **query)
                    return self.get(path, **query)
                archive = (Mock(side_effect=GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status))
                           if scope == "download" else cursor.archive)
                receipt, queue = maintenance.collect(config(), SOURCE, self.planner, self.intake, get,
                                                      lambda: b'[{"number":7}]', archive)
                if (scope, status) == ("initial", 404):
                    self.assertEqual(receipt["scheduling"]["cursor_state"], "missing")
                    self.assertNotIn("cursor_failure", receipt["scheduling"])
                    self.assertEqual(receipt["state"], "observed")
                    self.assertEqual(len(queue["tasks"]), 1)
                else:
                    self.assertEqual(receipt["scheduling"]["cursor_state"], "unavailable")
                    failure = {"stage": "runs" if scope == "initial" else scope}
                    if status is not None:
                        failure["http_status"] = status
                    self.assertEqual(receipt["scheduling"]["cursor_failure"], failure)
                    self.assertEqual(receipt["state"], "held")
                    self.assertIn("pr_position_cursor_unavailable", receipt["holds"])
                    self.assertEqual(queue["tasks"], [])
                self.assertNotIn("PRIVATE_PROVIDER_PROSE", maintenance.encode([receipt, queue]).decode())

    def test_changed_repository_or_default_branch_identity_fails_closed(self) -> None:
        for key, value in (
            ("id", 17),
            ("id", True),
            ("full_name", "another/project"),
            ("default_branch", "release"),
            ("private", True),
            ("archived", True),
        ):
            previous = self.metadata[key]
            with self.subTest(key=key):
                self.metadata[key] = value
                with self.assertRaisesRegex(
                    maintenance.ObservationError, "repository_identity_changed"
                ):
                    self.collect()
            self.metadata[key] = previous
        self.main_ref["object"]["sha"] = "c" * 40
        with self.assertRaisesRegex(
            maintenance.ObservationError, "default_branch_revision_changed"
        ):
            self.collect()

    def test_default_branch_is_rechecked_after_collection(self) -> None:
        def changed_during_intake(*_args, **_kwargs):
            self.main_ref["object"]["sha"] = "c" * 40
            return intake_result()

        self.intake.inspect.side_effect = changed_during_intake
        with self.assertRaisesRegex(
            maintenance.ObservationError, "default_branch_revision_changed"
        ):
            self.collect()

    def test_pr_identity_mismatch_or_incomplete_ref_evidence_cannot_be_handed_off(self) -> None:
        cases = [
            ([], "unobserved"),
            ([subject(), subject()], "unobserved"),
            ([subject(head_sha="c" * 40)], "revision_changed"),
            ([subject(base_sha="c" * 40)], "revision_changed"),
            ([subject(refs_stable=False)], "refs_unverified"),
            ([subject(historical_only=True)], "refs_unverified"),
            ([subject(run_coverage={"complete": False})], "run_coverage_incomplete"),
            ([subject(state="unknown")], "unobserved"),
        ]
        for subjects, reason in cases:
            with self.subTest(reason=reason, subjects=subjects):
                self.intake.inspect.return_value = intake_result(subjects)
                receipt, queue = self.collect()
                self.assertEqual(receipt["pull_requests"][0]["ci_binding"], reason)
                self.assertEqual(queue["tasks"], [])

    def test_no_exact_ci_runs_becomes_only_a_coverage_inspection(self) -> None:
        self.intake.inspect.return_value = intake_result(
            [subject(state="no_exact_run_seen", runs=[])]
        )
        receipt, queue = self.collect()
        self.assertFalse(receipt["applicable_checks_complete"])
        self.assertEqual(queue["tasks"][0]["task_class"], "ci_coverage_inspection")
        self.assertFalse(queue["merge_authorized"])

    def test_incomplete_or_wrong_repository_intake_does_not_enqueue(self) -> None:
        for changes in (
            {"enumeration_complete": False},
            {"repository_id": 1},
            {"write_authorized": True},
            {"subjects": None},
            {"state": "excluded"},
        ):
            with self.subTest(changes=changes):
                self.intake.inspect.return_value = {**intake_result(), **changes}
                receipt, queue = self.collect()
                self.assertFalse(receipt["ci_inventory_complete"])
                self.assertEqual(queue["tasks"], [])
        self.intake.inspect.side_effect = ValueError("private provider message")
        receipt, queue = self.collect()
        self.assertNotIn("private provider message", maintenance.encode([receipt, queue]).decode())
        self.assertEqual(queue["tasks"], [])
        self.intake.inspect.side_effect = None
        self.intake.inspect.return_value = None
        receipt, queue = self.collect()
        self.assertIn("ci_observation_unavailable", receipt["holds"])
        self.assertEqual(queue["tasks"], [])

    def test_planner_cannot_upgrade_authority(self) -> None:
        self.planner.plan.return_value["write_authorized"] = True
        with self.assertRaisesRegex(maintenance.ObservationError, "planner_authority_changed"):
            self.collect()

    def test_queue_is_bounded_prioritized_and_repeated_tasks_have_stable_identity(self) -> None:
        rows = [
            planned(8, "inspect_merge_candidate"),
            planned(4, "inspect_conflict"),
            planned(9, "inspect_checks"),
        ]
        self.planner.plan.return_value["pull_requests"] = rows
        self.intake.inspect.return_value = intake_result([subject(row["number"]) for row in rows])
        _, queue = self.collect(json.dumps([{}] * 3).encode())
        _, repeated = self.collect(json.dumps([{}] * 3).encode())
        self.assertEqual([task["number"] for task in queue["tasks"]], [4, 9])
        self.assertEqual(queue["tasks"], repeated["tasks"])
        self.assertEqual(queue["max_repair_iterations"], 2)

    def test_artifacts_omit_raw_pr_text_labels_logs_and_provider_diagnostics(self) -> None:
        leak = "UNTRUSTED_SECRET_PROSE"
        self.planner.plan.return_value["pull_requests"][0].update(
            title=leak, body=leak, labels=[leak]
        )
        self.intake.inspect.return_value["subjects"][0]["runs"] = [
            {**run(), "diagnosis": leak, "name": leak, "path": leak, "logs": leak, "status": leak},
            {**run(), "workflow_id": leak},
        ]
        receipt, queue = self.collect(json.dumps([{"title": leak, "body": leak}]).encode())
        self.assertNotIn(leak, maintenance.encode([receipt, queue]).decode())
        self.assertEqual(receipt["pull_requests"][0]["diagnostics"][0]["diagnosis"], "unclassified")

    def test_run_diagnostics_are_bounded_and_main_subject_is_exact(self) -> None:
        rows = [
            subject(runs=[run()] * 100),
            {
                "kind": "branch",
                "ref": "main",
                "head_sha": SOURCE,
                "refs_stable": True,
                "historical_only": False,
                "runs": [run()],
            },
        ]
        self.intake.inspect.return_value = intake_result(rows)
        receipt, _ = self.collect()
        self.assertEqual(
            len(receipt["pull_requests"][0]["diagnostics"]), maintenance.MAX_RUNS_PER_SUBJECT
        )
        self.assertEqual(len(receipt["default_branch_diagnostics"]), 1)


class LocalBoundaryTests(unittest.TestCase):
    def test_config_retains_limits_and_requires_exact_central_enrollment(self) -> None:
        value = raw_config()
        self.assertEqual(validate(value).repository, REPOSITORY)
        for changes in (
            {"max_prs_per_run": 3}, {"max_repair_iterations": 3},
            {"max_prs_per_run": True}, {"mode": "execute"}, {"track": "T99"},
        ):
            candidate = raw_config()
            candidate["agent"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(maintenance.ObservationError):
                validate(candidate)
        for value in (None, {}, {**raw_config(), "repository_id": 2},
                      {**raw_config(), "schema_version": True},
                      {**raw_config(), "unexpected": "private prose"}):
            with self.subTest(value=value), self.assertRaises(maintenance.ObservationError):
                validate(value)

    def test_only_a_fixed_read_only_gh_command_is_invoked(self) -> None:
        with patch.object(maintenance, "run_bounded", return_value=b"[]") as call:
            self.assertEqual(maintenance.read_inventory(config()), b"[]")
        args = call.call_args.args[0]
        self.assertEqual(args[:4], ["gh", "pr", "list", "--repo"])
        self.assertEqual(args[4], REPOSITORY)
        self.assertEqual(args[args.index("--limit") + 1], "101")
        self.assertNotIn("title", args[-1])
        self.assertNotIn("body", args[-1])

    def test_subprocess_output_time_exit_and_error_prose_are_bounded(self) -> None:
        result = maintenance.run_bounded([sys.executable, "-c", "print('okay')"], maximum=10)
        self.assertEqual(result, b"okay\n")
        for code, kwargs, reason in (
            ("print('x' * 1000)", {"maximum": 20}, "command_output_budget"),
            ("import time; time.sleep(5)", {"timeout": 0.1}, "command_timeout"),
            (
                "import sys; print('private', file=sys.stderr); sys.exit(2)",
                {},
                "command_unavailable",
            ),
        ):
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(maintenance.ObservationError, "^" + reason + "$"),
            ):
                maintenance.run_bounded([sys.executable, "-c", code], **kwargs)

    def test_standards_revision_or_dirty_source_is_rejected_before_import(self) -> None:
        with (
            patch.object(maintenance, "local_revision", return_value="d" * 40),
            self.assertRaisesRegex(maintenance.ObservationError, "standards_revision_changed"),
        ):
            maintenance.load_standards(Path(), STANDARDS)
        with (
            patch.object(maintenance, "local_revision", return_value=STANDARDS),
            patch.object(
                maintenance, "run_bounded", return_value=b" M scripts/pr_integration_plan.py"
            ),
            self.assertRaisesRegex(maintenance.ObservationError, "standards_checkout_changed"),
        ):
            maintenance.load_standards(Path(), STANDARDS)

    def test_wrong_import_origin_is_rejected_and_import_path_restored(self) -> None:
        previous = sys.path.copy()
        with (
            patch.object(maintenance, "local_revision", return_value=STANDARDS),
            patch.object(maintenance, "run_bounded", return_value=b""),
            patch.object(
                maintenance.importlib,
                "import_module",
                return_value=SimpleNamespace(__file__="/untrusted/helper.py"),
            ),
            self.assertRaisesRegex(maintenance.ObservationError, "standards_import_origin"),
        ):
            maintenance.load_standards(Path(), STANDARDS)
        self.assertEqual(sys.path, previous)

    def test_import_failure_is_sanitized_and_trusted_import_returns_actual_modules(self) -> None:
        root = Path.cwd().resolve()
        before = sys.path.copy()
        with (
            patch.object(maintenance, "local_revision", return_value=STANDARDS),
            patch.object(maintenance, "run_bounded", return_value=b""),
            patch.object(
                maintenance.importlib, "import_module", side_effect=ImportError("private text")
            ),
            self.assertRaisesRegex(maintenance.ObservationError, "^standards_import_unavailable$"),
        ):
            maintenance.load_standards(root, STANDARDS)
        self.assertEqual(sys.path, before)
        modules = {}

        def module(name):
            result = SimpleNamespace(__file__=str(root / "scripts" / (name + ".py")))
            modules[name] = result
            return result

        with (
            patch.object(maintenance, "local_revision", return_value=STANDARDS),
            patch.object(maintenance, "run_bounded", return_value=b""),
            patch.object(maintenance.importlib, "import_module", side_effect=module),
        ):
            planner, intake = maintenance.load_standards(root, STANDARDS)
        self.assertIs(planner, modules["pr_integration_plan"])
        self.assertIs(intake, modules["public_ci_failure_intake"])

    def test_local_revision_rejects_non_sha_output_and_unavailable_commands(self) -> None:
        for value in (b"private text\n", b"a" * 39, b"\xff" * 40):
            with (
                patch.object(maintenance, "run_bounded", return_value=value),
                self.assertRaisesRegex(maintenance.ObservationError, "^checkout_revision$"),
            ):
                maintenance.local_revision(Path())
        with patch.object(maintenance, "run_bounded", return_value=SOURCE.encode() + b"\n"):
            self.assertEqual(maintenance.local_revision(Path()), SOURCE)
        with self.assertRaisesRegex(maintenance.ObservationError, "^command_unavailable$"):
            maintenance.run_bounded(["/nonexistent-maintenance-test-command"])

    def test_artifacts_replace_previous_state_and_bind_the_exact_receipt(self) -> None:
        receipt = maintenance.base_receipt(config(), SOURCE)
        receipt["holds"] = ["observation_unavailable"]
        queue = maintenance.queue_document(config(), receipt, [])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "agent-work-queue.json").write_text('{"tasks":["stale"]}')
            maintenance.write_artifacts(root, receipt, queue)
            self.assertEqual(json.loads((root / "agent-work-queue.json").read_text())["tasks"], [])
            self.assertEqual(
                queue["receipt_sha256"],
                hashlib.sha256((root / "maintenance-receipt.json").read_bytes()).hexdigest(),
            )
            self.assertEqual(len(list(root.iterdir())), 2)
        with self.assertRaisesRegex(maintenance.ObservationError, "artifact_budget"):
            maintenance.encode({"data": "x" * maintenance.MAX_ARTIFACT_BYTES})


class GenericContextTests(unittest.TestCase):
    def test_serialized_configuration_budget_counts_unicode_bytes(self):
        value, enrolled = raw_config(), enrollment()
        for count, accepted in ((600, True), (990, False)):
            directives = [str(index) + "\u2192" * count for index in range(16)]
            value["preservation_directives"] = directives
            enrolled["preservation_directives"] = directives
            if accepted:
                self.assertLess(len(maintenance.encode(value)), maintenance.MAX_CONFIG_BYTES)
                self.assertEqual(validate(value, enrolled=enrolled).repository, REPOSITORY)
            else:
                self.assertGreater(len(maintenance.encode(value)), maintenance.MAX_CONFIG_BYTES)
                with self.assertRaisesRegex(maintenance.ObservationError, "configuration_size"):
                    validate(value, enrolled=enrolled)

    def alternate(self):
        value = raw_config()
        value.update(repository="edithatogo/observer-example", repository_id=42,
                     default_branch="stable/review")
        value["agent"]["track"] = "maintenance-observation"
        value["required_checks"] = ["native-suite"]
        value["preservation_directives"] = ["Keep the native suite and document contracts."]
        enrolled = {**enrollment(), **{key: value[key] for key in (
            "repository_id", "default_branch", "agent", "required_checks", "preservation_directives")}}
        return validate(value, enrolled=enrolled, repository=value["repository"],
                        repository_id=42, default_branch="stable/review")

    def test_alternate_repository_and_default_branch_isolation_with_real_central_modules(self):
        import pr_integration_plan
        import public_ci_failure_intake
        contexts = [config(), self.alternate(), config()]

        def observe(context):
            fixture = CentralFixture(count=2, context=context)
            result = maintenance.collect(context, SOURCE, pr_integration_plan,
                public_ci_failure_intake, fixture.get,
                lambda: json.dumps(fixture.pr_rows()).encode(), fixture.archive)
            return fixture, result

        # Sequential repetition and concurrent collections exercise the same loaded modules.
        sequential = [observe(context) for context in contexts]
        with ThreadPoolExecutor(max_workers=2) as workers:
            concurrent = list(workers.map(observe, contexts))
        for cases in (sequential, concurrent):
            for context, (fixture, (receipt, queue)) in zip(contexts, cases, strict=True):
                with self.subTest(repository=context.repository):
                    self.assertEqual(receipt["repository"], context.repository)
                    self.assertEqual(receipt["repository_id"], context.repository_id)
                    self.assertEqual(queue["track"], context.track)
                    self.assertEqual(queue["preservation_directives"], list(context.preservation_directives))
                    self.assertTrue(receipt["ci_inventory_complete"])
                    self.assertTrue(queue["tasks"])
                    self.assertTrue(all(task["repository"] == context.repository for task in queue["tasks"]))
                    self.assertTrue(all(path.startswith("/repos/" + context.repository + "/")
                                        or path == "/repos/" + context.repository for path, _ in fixture.paths))
                    queries = [query for path, query in fixture.paths if path.endswith("/repository-maintenance.yml/runs")]
                    self.assertEqual(queries[0]["branch"], context.default_branch)
            self.assertEqual(cases[0][1][1]["tasks"], cases[2][1][1]["tasks"])

    def test_foreign_cursor_packet_cannot_cross_consumer_identity(self):
        original = saved_position(7)
        alternate = self.alternate()
        with self.assertRaisesRegex(maintenance.ObservationError, "cursor_packet_identity"):
            maintenance.cursor_packet(original, alternate)
        receipt = maintenance.base_receipt(alternate, SOURCE)
        receipt["pr_position_cursor"].update(last_attempted_pr=4, cycle_ceiling_pr=8)
        packet = archive_packet(receipt, context=alternate)
        self.assertEqual(maintenance.cursor_packet(packet, alternate)["position"], 4)
        with self.assertRaisesRegex(maintenance.ObservationError, "cursor_packet_identity"):
            maintenance.cursor_packet(packet, config())

    def test_validated_context_is_frozen_and_does_not_retain_mutable_inputs(self):
        value, enrolled = raw_config(), enrollment()
        context = validate(value, enrolled=enrolled)
        value["preservation_directives"][0] = "changed"
        enrolled["agent"]["max_prs_per_run"] = 999
        self.assertNotIn("changed", context.preservation_directives)
        self.assertEqual(context.max_prs_per_run, 2)
        with self.assertRaises(FrozenInstanceError):
            context.repository = "edithatogo/another"

    def test_config_cannot_change_native_caller_identity_or_selected_producer(self):
        for field, value in (("repository", "edithatogo/other"), ("repository_id", 2),
                             ("repository_id", True), ("default_branch", "trunk"),
                             ("standards_revision", "d" * 40),
                             ("standards_revision", "0" * 40)):
            with self.subTest(field=field, value=value), self.assertRaises(maintenance.ObservationError):
                validate(raw_config(), **{field: value})

    def test_missing_or_weakened_enrollment_fails_before_observation(self):
        for value in (None, {}, {**enrollment(), "unknown": True}):
            with self.subTest(enrollment=value), self.assertRaises(maintenance.ObservationError):
                maintenance.validate_config(raw_config(), value, repository=REPOSITORY,
                    repository_id=REPOSITORY_ID, default_branch="main", standards_revision=STANDARDS)
        for patcher in (
            lambda row: row["agent"].update(mode="execute"),
            lambda row: row["agent"].update(max_prs_per_run=100),
            lambda row: row["agent"].update(max_repair_iterations=True),
            lambda row: row.update(required_checks=[]),
            lambda row: row.update(preservation_directives=[]),
            lambda row: row.update(dependency_updates={"owner": "other"}),
            lambda row: row["dependency_updates"].update(native_required_checks=False),
            lambda row: row["dependency_updates"].update(preset="bad\nconfiguration"),
            lambda row: row.update(preservation_directives=["same", "same"]),
            lambda row: row.update(required_checks=["invalid\ncheck"]),
        ):
            value, enrolled = raw_config(), enrollment()
            patcher(value)
            patcher(enrolled)
            with self.assertRaises(maintenance.ObservationError):
                validate(value, enrolled=enrolled)

    def test_bound_read_commands_use_only_the_selected_repository(self):
        context = self.alternate()
        with patch.object(maintenance, "run_bounded", return_value=b"[]") as command:
            maintenance.read_inventory(context)
            self.assertEqual(command.call_args.args[0][4], context.repository)
            maintenance.read_cursor_archive(context, 1234)
            self.assertEqual(command.call_args.args[0], ["gh", "api", "--method", "GET",
                "/repos/" + context.repository + "/actions/artifacts/1234/zip"])
        for identity in (True, 0, -1, "1234"):
            with self.assertRaises(maintenance.ObservationError):
                maintenance.read_cursor_archive(context, identity)

    def test_consumer_configuration_rejects_symlinks_oversize_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".github").mkdir()
            target = root / "actual.json"
            target.write_text(json.dumps(raw_config()))
            path = root / ".github/repository-maintenance.json"
            path.symlink_to(target)
            with self.assertRaisesRegex(maintenance.ObservationError, "configuration_path"):
                maintenance.read_regular_json(root, ".github/repository-maintenance.json")
            path.unlink()
            for raw, reason in ((b"x" * 65537, "input_size"),
                                (b'{"schema_version":1,"schema_version":2}', "duplicate_json_key")):
                path.write_bytes(raw)
                with self.assertRaisesRegex(maintenance.ObservationError, reason):
                    maintenance.read_regular_json(root, ".github/repository-maintenance.json")
            path.unlink()
            (root / ".github").rmdir()
            (root / ".github").symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(maintenance.ObservationError, "configuration_path"):
                maintenance.read_regular_json(root, ".github/actual.json")


class CommandLineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "consumer"
        self.root.mkdir()
        self.standards = Path(self.directory.name) / "standards"
        (self.standards / "profiles").mkdir(parents=True)
        (self.standards / "profiles/maintenance-observers.json").write_text(
            json.dumps({"schema_version": 1, "consumers": {REPOSITORY: enrollment()}}))
        (self.root / ".github").mkdir()
        (self.root / ".github/repository-maintenance.json").write_text(json.dumps(raw_config()))
        self.output = Path(self.directory.name) / "artifacts"
        self.argv = ["--consumer-root", str(self.root),
                     "--standards-root", str(self.standards),
                     "--standards-revision", STANDARDS,
                     "--repository", REPOSITORY, "--repository-id", str(REPOSITORY_ID),
                     "--default-branch", "main", "--output-dir", str(self.output)]
        self.patches = [
            patch.object(maintenance, "__file__", str(self.standards / "scripts/repository_maintenance.py")),
            patch.object(maintenance, "local_revision", return_value=SOURCE),
            patch.object(maintenance, "run_bounded", return_value=b""),
            patch.object(maintenance, "load_standards",
                         return_value=(SimpleNamespace(), SimpleNamespace(get_public=Mock()))),
        ]
        self.mocks = [item.start() for item in self.patches]
        for item in self.patches:
            self.addCleanup(item.stop)

    def test_configuration_only_performs_no_collection_and_creates_no_observations(self) -> None:
        with (
            patch.object(maintenance, "collect") as collect,
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(maintenance.main([*self.argv, "--validate-only"]), 0)
        collect.assert_not_called()
        self.assertIn("MAINTENANCE_CONFIGURATION_OK", output.getvalue())
        self.assertFalse(self.output.exists())

    def test_full_registry_capacity_does_not_use_the_per_consumer_size_limit(self) -> None:
        rows = {REPOSITORY: enrollment()}
        for index in range(maintenance.MAX_ENROLLMENTS - 1):
            row = enrollment()
            row["repository_id"] = index + 1
            rows[f"edithatogo/fixture-{index}"] = row
        path = self.standards / "profiles/maintenance-observers.json"
        path.write_text(json.dumps({"schema_version": 1, "consumers": rows}))
        self.assertGreater(path.stat().st_size, 65536)
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(maintenance.main([*self.argv, "--validate-only"]), 0)
        rows["edithatogo/one-too-many"] = enrollment()
        path.write_text(json.dumps({"schema_version": 1, "consumers": rows}))
        with self.assertRaisesRegex(maintenance.ObservationError, "enrollment_shape"):
            maintenance.load_enrollments(self.standards)
        with patch.object(maintenance, "MAX_ENROLLMENT_BYTES", 8):
            with self.assertRaisesRegex(maintenance.ObservationError, "input_size"):
                maintenance.load_enrollments(self.standards)

    def test_cli_writes_bound_sanitized_receipt_for_success(self) -> None:
        receipt = maintenance.base_receipt(config(), SOURCE)
        receipt["state"] = "observed"
        queue = maintenance.queue_document(config(), receipt, [])
        with (
            patch.object(maintenance, "collect", return_value=(receipt, queue)) as collect,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(maintenance.main(self.argv), 0)
        collect.assert_called_once()
        self.assertEqual(
            json.loads((self.output / "maintenance-receipt.json").read_text()), receipt
        )
        self.assertEqual(json.loads((self.output / "agent-work-queue.json").read_text()), queue)

    def test_candidate_validation_ignores_consumer_python_and_never_observes(self) -> None:
        marker = self.root / "unexpected-execution"
        (self.root / "scripts").mkdir()
        (self.root / "scripts/pr_integration_plan.py").write_text(
            "from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\n")
        (self.root / "scripts/repository_maintenance.py").write_text("raise RuntimeError('consumer execution')\n")
        with patch.object(maintenance, "collect") as collect, patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(maintenance.main([*self.argv, "--validate-only"]), 0)
        collect.assert_not_called()
        self.assertFalse(marker.exists())

    def test_cli_rejects_unenrolled_consumers_and_a_foreign_executable(self) -> None:
        with patch.object(maintenance, "__file__", str(self.root / "scripts/repository_maintenance.py")), \
                patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(maintenance.main(self.argv), 1)
        receipt = json.loads((self.output / "maintenance-receipt.json").read_text())
        self.assertEqual(receipt["holds"], ["standards_executable_origin"])
        (self.standards / "profiles/maintenance-observers.json").write_text(
            json.dumps({"schema_version": 1, "consumers": {}}))
        with patch.object(maintenance, "collect") as collect, patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(maintenance.main(self.argv), 1)
        collect.assert_not_called()
        self.assertEqual(json.loads((self.output / "agent-work-queue.json").read_text())["tasks"], [])

    def test_invalid_config_replaces_stale_queue_with_unverified_empty_receipt(self) -> None:
        (self.root / ".github/repository-maintenance.json").write_text('{"private":"NOT_FOR_LOGS"}')
        self.output.mkdir()
        (self.output / "agent-work-queue.json").write_text('{"tasks":["stale"]}')
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(maintenance.main(self.argv), 1)
        queue = json.loads((self.output / "agent-work-queue.json").read_text())
        self.assertEqual(queue["tasks"], [])
        self.assertIsNone(queue["standards_revision"])
        self.assertEqual(queue["maximum_tasks"], 0)
        self.assertNotIn("NOT_FOR_LOGS", output.getvalue())

    def test_changed_source_or_provider_failure_retains_only_fixed_error_codes(self) -> None:
        self.mocks[2].return_value = b" M scripts/repository_maintenance.py\n"
        with (
            patch.object(maintenance, "collect") as collect,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(maintenance.main(self.argv), 1)
        collect.assert_not_called()
        self.assertEqual(
            json.loads((self.output / "maintenance-receipt.json").read_text())["holds"],
            ["consumer_source_changed"],
        )
        self.mocks[2].return_value = b""
        with (
            patch.object(maintenance, "collect", side_effect=ValueError("PRIVATE_PROVIDER_PROSE")),
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(maintenance.main(self.argv), 1)
        receipt = json.loads((self.output / "maintenance-receipt.json").read_text())
        self.assertEqual(receipt["holds"], ["observation_unavailable"])
        self.assertNotIn("PRIVATE_PROVIDER_PROSE", output.getvalue())

    def test_actual_client_errors_during_initial_and_final_identity_replace_stale_outputs(self) -> None:
        fixture = AdapterTests()
        fixture.setUp()
        self.output.mkdir()
        for phase in ("initial_metadata", "initial_ref", "final_metadata", "final_ref"):
            for status in (503, None, 404):
                with self.subTest(phase=phase, status=status):
                    counts = {}
                    def get(path, **query):
                        counts[path] = counts.get(path, 0) + 1
                        selected = ("/repos/" + REPOSITORY +
                                    ("/git/ref/heads/main" if phase.endswith("ref") else ""))
                        if path == selected and counts[path] == (1 if phase.startswith("initial") else 2):
                            raise GitHubAPIError("PRIVATE_PROVIDER_PROSE", status=status,
                                                 url="https://api.github.com/PRIVATE_PROVIDER_PROSE",
                                                 errors={"detail": "PRIVATE_PROVIDER_PROSE"})
                        return fixture.get(path, **query)
                    fixture.intake.get_public = get
                    self.mocks[3].return_value = (fixture.planner, fixture.intake)
                    (self.output / "agent-work-queue.json").write_text('{"tasks":["stale"]}')
                    with patch.object(maintenance, "read_inventory", return_value=b'[{"number":7}]'), \
                            patch("sys.stdout", new_callable=io.StringIO) as output:
                        self.assertEqual(maintenance.main(self.argv), 1)
                    raw = (self.output / "maintenance-receipt.json").read_bytes()
                    receipt = json.loads(raw)
                    queue = json.loads((self.output / "agent-work-queue.json").read_text())
                    self.assertEqual(receipt["holds"], ["observation_unavailable"])
                    self.assertEqual(receipt["state"], "held")
                    self.assertEqual(queue["tasks"], [])
                    self.assertEqual(queue["receipt_sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertFalse(queue["write_authorized"] or queue["merge_authorized"])
                    self.assertNotIn("PRIVATE_PROVIDER_PROSE",
                                     output.getvalue() + maintenance.encode([receipt, queue]).decode())


if __name__ == "__main__":
    unittest.main()
