#!/usr/bin/env python3
from __future__ import annotations

import json
import urllib.error
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

import audit_estate_conformance as audit


class PolicyTests(unittest.TestCase):
    def test_profile_inheritance(self) -> None:
        profiles = {"base": {"a": 1}, "child": {"extends": "base", "b": 2}}
        self.assertEqual(audit.inherited_profile("child", profiles), {"a": 1, "b": 2})

    def test_expired_exception_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x", "review_after": "2000-01-01"}]}
        self.assertFalse(audit.active_exception(entry, "x"))
        self.assertEqual(audit.exception_dates(entry)[0], ["x"])

    def test_upcoming_exception_is_reported(self) -> None:
        review = (date.today() + timedelta(days=7)).isoformat()
        entry = {"exceptions": [{"control": "x", "review_after": review}]}
        self.assertEqual(audit.exception_dates(entry)[1], ["x"])

    def test_missing_or_invalid_review_after_date_is_expired(self) -> None:
        entry_missing = {"exceptions": [{"control": "x"}]}
        entry_invalid = {"exceptions": [{"control": "y", "review_after": "invalid-date"}]}

        self.assertEqual(audit.exception_dates(entry_missing)[0], ["x"])
        self.assertEqual(audit.exception_dates(entry_invalid)[0], ["y"])

    def test_exception_missing_review_after_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x"}]}
        self.assertFalse(audit.active_exception(entry, "x"))

    def test_exception_malformed_review_after_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x", "review_after": "not-a-date"}]}
        self.assertFalse(audit.active_exception(entry, "x"))

    def test_resolvable_pin_is_checked_not_inferred_from_shape(self) -> None:
        client = audit.GitHub("not-used")
        client.get = Mock(return_value=None)
        ref = "actions/example@" + "a" * 40
        self.assertFalse(client.action_ref_resolves(ref))

    def test_summary_has_stable_markers(self) -> None:
        row = {
            "repository": "owner/repo",
            "profile": "python",
            "violations": [],
            "unpinned_actions": [],
            "invalid_action_pins": [],
            "controls": {"workflow_present": True},
        }
        text = audit.summary_markdown([row], "test")
        self.assertTrue(text.startswith(audit.START))
        self.assertTrue(text.endswith(audit.END))

    def test_impact_profile_inheritance_terminates(self) -> None:
        profiles = {"base": {"supply_chain": "baseline"}, "child": {"extends": "base"}}
        profile = dict(profiles["child"])
        while "extends" in profile:
            parent = profile.pop("extends")
            profile = {**profiles[parent], **profile}
        self.assertEqual(profile["supply_chain"], "baseline")

    def test_branch_protection_counts_as_protection_profile(self) -> None:
        protection = {"required_status_checks": {"strict": True}}
        self.assertEqual(audit.protection_state([], protection), "present")
        self.assertEqual(audit.protection_state([], None), "absent")

    def test_protection_permission_denial_does_not_retry_or_sleep(self) -> None:
        error = urllib.error.HTTPError(
            "https://api.github.com/example", 403, "Forbidden", {}, None
        )
        self.addCleanup(error.close)
        client = audit.GitHub("not-used")
        with patch.object(audit, "urlopen", side_effect=error) as urlopen:
            with patch.object(audit.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    client.get("/example", tolerated={404}, fail_fast={403})
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    def test_protection_denied_cannot_be_called_absent(self) -> None:
        self.assertEqual(
            audit.protection_state(
                [], None, branch_protection_accessible=False
            ),
            "unknown",
        )
        self.assertEqual(
            audit.protection_state(
                None, None, rulesets_accessible=False
            ),
            "unknown",
        )

    def test_protection_observed_trumps_other_denied_api(self) -> None:
        self.assertEqual(
            audit.protection_state(
                [{"id": 1}], None, branch_protection_accessible=False
            ),
            "present",
        )

    def test_no_protection_requires_two_conclusive_reads(self) -> None:
        self.assertEqual(
            audit.protection_state([], None),
            "absent",
        )

    def test_scan_failure_is_preserved_without_fabricated_controls(self) -> None:
        client = Mock()
        client.tree.side_effect = PermissionError("throttled")
        row = audit.audit_safely(
            client,
            {"repository": "owner/repo", "profile": "python", "default_branch": "main"},
            {"profiles": {}},
            {"files": []},
        )
        self.assertEqual(row["violations"], ["scan_unavailable"])
        self.assertEqual(row["controls"], {})


    def test_present_exact_match(self) -> None:
        self.assertTrue(audit.present({"makefile"}, ("makefile",)))
        self.assertFalse(audit.present({"makefile"}, ("justfile",)))

    def test_present_prefix_wildcard_match(self) -> None:
        self.assertTrue(audit.present({"docs/license"}, ("docs/*",)))
        self.assertTrue(audit.present({"a/b.txt"}, ("a/*",)))
        self.assertTrue(audit.present({"dir/a/b.txt"}, ("dir/*",)))
        self.assertFalse(audit.present({"dir/a/b.txt"}, ("a/*",)))
        self.assertFalse(audit.present({"directory/file.txt"}, ("dir/*",)))

    def test_present_preserves_case_insensitive_matching(self) -> None:
        for path in ("LICENSE", "LICENCE", "Makefile", "CHANGELOG.md"):
            with self.subTest(path=path):
                self.assertTrue(audit.present({path}, (path.lower(),)))
        self.assertTrue(audit.present({"A/B.TXT"}, ("a/b.txt",)))
        self.assertTrue(audit.present({"docs/guide.md"}, ("DOCS/*",)))
        self.assertTrue(audit.present({"DOCS/GUIDE.MD"}, ("docs/*",)))

    def test_present_preserves_suffix_matching(self) -> None:
        self.assertTrue(audit.present({"a/b.txt"}, ("b.txt",)))
        self.assertTrue(audit.present({"docs/LICENSE"}, ("license",)))

    def test_present_empty_inputs(self) -> None:
        self.assertFalse(audit.present(set(), ("makefile",)))
        self.assertFalse(audit.present({"makefile"}, ()))

    def test_present_no_match_returns_false(self) -> None:
        self.assertFalse(audit.present({"a/b.txt"}, ("missing.txt",)))


class WorkflowConfigurationTests(unittest.TestCase):
    """One configured workflow or job cannot cover a deficient sibling."""

    path = ".github/workflows/ci.yml"
    callee_path = ".github/workflows/reusable.yml"
    revision = "a" * 40
    entry = {"repository": "example/project", "default_branch": "main", "profile": "example"}
    profiles = {"profiles": {"example": {}}, "supply_chain_profiles": {"baseline": []}}

    @staticmethod
    def document():
        return {
            "name": "CI", "on": ["push"],
            "permissions": {"contents": "read"},
            "concurrency": {"group": "ci-${{ github.ref }}", "cancel-in-progress": True},
            "jobs": {"test": {"runs-on": "ubuntu-latest", "timeout-minutes": 15,
                              "steps": [{"run": "true"}]}},
        }

    @staticmethod
    def source(document):
        return yaml.safe_dump(document, sort_keys=False)

    def client(self, sources):
        client = Mock()
        client.tree.return_value = [
            {"type": "blob", "mode": "100644", "path": path, "sha": "b" * 40}
            for path in sorted(sources)
        ]
        client.texts.return_value = [sources[path] for path in sorted(sources)]
        client.get.return_value = []
        client.workflow_source.return_value = {"status": "unknown", "reason": "source_unavailable"}
        client.action_ref_resolves.return_value = True
        return client

    def row(self, sources, *, client=None):
        return audit.audit_one(client or self.client(sources), self.entry, self.profiles, {"files": []})

    def workflow(self, row, path=None):
        return row["workflow_configuration"]["workflows"][path or self.path]

    def test_floating_step_uses_cannot_hide_beside_a_pinned_action(self):
        pinned = "example/action@" + self.revision
        for floating in ("- uses: example/floating@main", "- {uses: example/floating@main}"):
            with self.subTest(floating=floating):
                source = ("on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                          f"      - name: Pinned action\n        uses: {pinned}\n      {floating}\n")
                sources = {self.path: source}
                client = self.client(sources)
                row = self.row(sources, client=client)
                self.assertEqual(row["unpinned_actions"], ["example/floating@main"])
                self.assertFalse(row["controls"]["immutable_action_pins"])
                self.assertFalse(row["controls"]["resolvable_action_pins"])
                client.action_ref_resolves.assert_called_once_with(pinned)

    def test_shared_workflow_steps_and_permissions_are_inspected_for_each_job(self):
        source = ("on: push\npermissions: &permissions {contents: read}\n"
                  "concurrency: {group: ci, cancel-in-progress: false}\njobs:\n"
                  "  test:\n    runs-on: ubuntu-latest\n    timeout-minutes: 10\n"
                  "    permissions: *permissions\n    steps: &steps\n"
                  f"      - uses: example/action@{self.revision}\n"
                  "      - run: 'true'\n  trusted:\n    runs-on: ubuntu-latest\n"
                  "    timeout-minutes: 10\n    permissions: *permissions\n    steps: *steps\n")
        row = self.row({self.path: source})
        for control in (*audit.WORKFLOW_CONTROLS, "immutable_action_pins", "resolvable_action_pins"):
            self.assertTrue(row["controls"][control])
        self.assertEqual(set(self.workflow(row)["jobs"]), {"test", "trusted"})
        self.assertEqual(self.workflow(row)["action_references"]["refs"],
                         ["example/action@" + self.revision] * 2)

    def test_central_rust_workflow_remains_inspectable(self):
        path = ".github/workflows/rust-ci.yml"
        source = (Path(__file__).resolve().parents[1] / path).read_text()
        row = self.row({path: source})
        for control in (*audit.WORKFLOW_CONTROLS, "immutable_action_pins", "resolvable_action_pins"):
            self.assertTrue(row["controls"][control])
        self.assertEqual(self.workflow(row, path)["parse"]["status"], "pass")

    def test_cyclic_workflow_aliases_remain_unvalidated(self):
        source = "on: push\njobs: &jobs {call: [*jobs]}\n"
        row = self.row({self.path: source})
        for control in (*audit.WORKFLOW_CONTROLS, "immutable_action_pins", "resolvable_action_pins"):
            self.assertFalse(row["controls"][control])
        self.assertEqual(self.workflow(row)["parse"]["status"], "unknown")

    def test_inline_job_and_step_refs_keep_resolution_and_order(self):
        good = "example/action@" + self.revision
        bad = "example/shared/.github/workflows/reusable.yml@" + "b" * 40
        source = ("on: push\njobs:\n"
                  f"  test: {{runs-on: ubuntu-latest, steps: [{{uses: {good}}}]}}\n"
                  f"  call: {{uses: {bad}}}\n")
        sources = {self.path: source}
        client = self.client(sources)
        client.action_ref_resolves.side_effect = lambda ref: ref == good
        row = self.row(sources, client=client)
        self.assertEqual(self.workflow(row)["action_references"]["refs"], [good, bad])
        self.assertTrue(row["controls"]["immutable_action_pins"])
        self.assertFalse(row["controls"]["resolvable_action_pins"])
        self.assertEqual(row["invalid_action_pins"], [bad])
        self.assertEqual(client.action_ref_resolves.call_count, 2)

    def test_comments_inputs_and_run_blocks_are_not_action_refs(self):
        pinned = "example/action@" + self.revision
        source = ("on: push\n# uses: example/comment@main\njobs:\n  test:\n"
                  "    runs-on: ubuntu-latest\n    env: {uses: example/env@main}\n    steps:\n"
                  f"      - uses: {pinned}\n        with: {{uses: example/input@main}}\n"
                  "      - run: |\n          cat <<'TEXT'\n          uses: example/shell@main\n"
                  "          TEXT\n      # - uses: example/commented-step@main\n")
        sources = {self.path: source}
        client = self.client(sources)
        row = self.row(sources, client=client)
        self.assertEqual(row["unpinned_actions"], [])
        self.assertEqual(self.workflow(row)["action_references"]["refs"], [pinned])
        self.assertTrue(row["controls"]["immutable_action_pins"])
        self.assertTrue(row["controls"]["resolvable_action_pins"])
        client.action_ref_resolves.assert_called_once_with(pinned)

    def test_pinned_shell_text_cannot_create_a_passing_action_control(self):
        source = ("on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                  "      - run: |\n          cat <<'TEXT'\n"
                  f"          uses: example/shell@{self.revision}\n          TEXT\n")
        sources = {self.path: source}
        client = self.client(sources)
        row = self.row(sources, client=client)
        self.assertEqual(row["unpinned_actions"], [])
        for control in ("immutable_action_pins", "resolvable_action_pins"):
            self.assertFalse(row["controls"][control])
        client.action_ref_resolves.assert_not_called()

    def test_unvalidated_sibling_cannot_borrow_passing_action_pins(self):
        document = self.document()
        document["jobs"]["test"]["steps"] = [{"name": "Pinned", "uses": "example/action@" + self.revision}]
        good = self.source(document)
        for invalid in ("", "jobs: [", "- scalar", "jobs: {}\n", good + "jobs: {}\n",
                        "jobs: {broken: false}\n", "jobs: {test: {runs-on: ubuntu-latest, steps: [false]}}\n"):
            with self.subTest(invalid=invalid):
                sources = {self.path: good, ".github/workflows/invalid.yml": invalid}
                row = self.row(sources)
                for control in ("immutable_action_pins", "resolvable_action_pins"):
                    self.assertFalse(row["controls"][control])
                    self.assertIn(control, row["violations"])
                self.assertNotEqual(self.workflow(row, ".github/workflows/invalid.yml")
                                    ["action_references"]["status"], "pass")

    def test_parser_unavailable_never_establishes_action_pin_coverage(self):
        document = self.document()
        document["jobs"]["test"]["steps"] = [{"name": "Pinned", "uses": "example/action@" + self.revision}]
        sources = {self.path: self.source(document)}
        client = self.client(sources)
        with patch.object(audit._bootstrap, "yaml", None):
            row = self.row(sources, client=client)
        self.assertFalse(row["controls"]["immutable_action_pins"])
        self.assertFalse(row["controls"]["resolvable_action_pins"])
        self.assertEqual(self.workflow(row)["action_references"]["status"], "unknown")
        client.action_ref_resolves.assert_not_called()

    def test_non_regular_workflow_cannot_supply_action_pin_evidence(self):
        document = self.document()
        document["jobs"]["test"]["steps"] = [{"name": "Pinned", "uses": "example/action@" + self.revision}]
        sources = {self.path: self.source(document)}
        client = self.client(sources)
        client.tree.return_value[0]["mode"] = "120000"
        row = self.row(sources, client=client)
        self.assertFalse(row["controls"]["immutable_action_pins"])
        self.assertFalse(row["controls"]["resolvable_action_pins"])
        self.assertEqual(self.workflow(row)["action_references"]["reason"], "non_regular_workflow")
        client.action_ref_resolves.assert_not_called()

    def test_invalid_step_or_reusable_shape_cannot_pass_action_pins(self):
        pinned = "example/action@" + self.revision
        for invalid_step in ({"uses": None}, {"uses": ""}, {"uses": [pinned]},
                             {"uses": pinned + " trailing"}, {"uses": pinned, "run": "true"},
                             {"name": "No action or command"}):
            with self.subTest(step=invalid_step):
                document = self.document()
                document["jobs"]["test"]["steps"] = [{"uses": pinned}, invalid_step]
                row = self.row({self.path: self.source(document)})
                self.assertFalse(row["controls"]["immutable_action_pins"])
                self.assertFalse(row["controls"]["resolvable_action_pins"])
        document = self.document()
        document["jobs"]["test"]["uses"] = "example/shared/.github/workflows/reusable.yml@" + self.revision
        row = self.row({self.path: self.source(document)})
        self.assertFalse(row["controls"]["immutable_action_pins"])

    def test_local_and_container_refs_retain_existing_pin_scope(self):
        pinned = "example/action@" + self.revision
        document = self.document()
        document["jobs"]["test"]["steps"] = [
            {"uses": "./.github/actions/local"}, {"uses": "docker://example/tool:latest"}, {"uses": pinned},
        ]
        sources = {self.path: self.source(document)}
        client = self.client(sources)
        row = self.row(sources, client=client)
        self.assertEqual(self.workflow(row)["action_references"]["refs"], [pinned])
        self.assertTrue(row["controls"]["immutable_action_pins"])
        self.assertTrue(row["controls"]["resolvable_action_pins"])
        client.action_ref_resolves.assert_called_once_with(pinned)
        document["jobs"]["test"]["steps"].pop()
        row = self.row({self.path: self.source(document)})
        self.assertFalse(row["controls"]["immutable_action_pins"])
        self.assertFalse(row["controls"]["resolvable_action_pins"])

    def test_every_workflow_and_runner_job_has_its_own_observation(self):
        document = self.document()
        document["jobs"]["build"] = deepcopy(document["jobs"]["test"])
        sources = {self.path: self.source(document)}
        row = self.row(sources)
        for control in ("explicit_permissions", "concurrency_cancellation", "job_timeouts"):
            self.assertTrue(row["controls"][control])
            self.assertEqual(self.workflow(row)["controls"][control]["status"], "pass")
        self.assertEqual(set(self.workflow(row)["jobs"]), {"test", "build"})
        self.assertEqual(self.workflow(row)["jobs"]["test"]["timeout"]["minutes"], 15)

    def test_compliant_workflow_cannot_hide_a_deficient_sibling(self):
        for control, missing in (("explicit_permissions", "permissions"),
                                 ("concurrency_cancellation", "concurrency"),
                                 ("job_timeouts", "timeout-minutes")):
            with self.subTest(control=control):
                deficient = self.document()
                if missing == "timeout-minutes":
                    del deficient["jobs"]["test"][missing]
                else:
                    del deficient[missing]
                sources = {self.path: self.source(self.document()),
                           ".github/workflows/other.yml": self.source(deficient)}
                row = self.row(sources)
                self.assertFalse(row["controls"][control])
                self.assertIn(control, row["violations"])
                evidence = self.workflow(row, ".github/workflows/other.yml")
                self.assertEqual(evidence["controls"][control]["status"], "fail")

    def test_one_job_timeout_does_not_cover_another_runner(self):
        document = self.document()
        document["jobs"]["unbounded"] = {"runs-on": "ubuntu-latest", "steps": [{"run": "true"}]}
        row = self.row({self.path: self.source(document)})
        self.assertFalse(row["controls"]["job_timeouts"])
        jobs = self.workflow(row)["jobs"]
        self.assertEqual(jobs["test"]["timeout"]["status"], "pass")
        self.assertEqual(jobs["unbounded"]["timeout"]["reason"], "timeout_missing")

    def test_comments_and_step_text_are_not_configuration(self):
        source = """name: CI
on: [push]
# permissions: read-all
# concurrency: {group: ci, cancel-in-progress: true}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          # timeout-minutes: 15
          printf 'permissions: read-all; cancel-in-progress: true'
"""
        row = self.row({self.path: source})
        for control in ("explicit_permissions", "concurrency_cancellation", "job_timeouts"):
            self.assertFalse(row["controls"][control])

    def test_invalid_or_dynamic_timeout_is_not_a_verified_bound(self):
        for value, expected in ((True, "fail"), (0, "fail"), (-1, "fail"),
                                ("15", "fail"), ("${{ inputs.minutes }}", "unknown")):
            with self.subTest(value=value):
                document = self.document()
                document["jobs"]["test"]["timeout-minutes"] = value
                row = self.row({self.path: self.source(document)})
                self.assertFalse(row["controls"]["job_timeouts"])
                self.assertEqual(self.workflow(row)["jobs"]["test"]["timeout"]["status"], expected)

    def test_explicit_no_permissions_and_preserved_work_are_supported(self):
        document = self.document()
        document["permissions"] = {}
        document["concurrency"]["cancel-in-progress"] = False
        row = self.row({self.path: self.source(document)})
        self.assertTrue(row["controls"]["explicit_permissions"])
        self.assertTrue(row["controls"]["concurrency_cancellation"])

    def test_null_permissions_and_undeclared_cancellation_do_not_pass(self):
        document = self.document()
        document["permissions"] = None
        del document["concurrency"]["cancel-in-progress"]
        row = self.row({self.path: self.source(document)})
        self.assertFalse(row["controls"]["explicit_permissions"])
        self.assertFalse(row["controls"]["concurrency_cancellation"])

    def test_duplicate_keys_and_unavailable_parser_remain_unverified(self):
        source = self.source(self.document()) + "permissions: write-all\n"
        row = self.row({self.path: source})
        self.assertFalse(row["controls"]["explicit_permissions"])
        self.assertNotEqual(self.workflow(row)["parse"]["status"], "pass")
        with patch.object(audit._bootstrap, "yaml", None):
            row = self.row({self.path: self.source(self.document())})
        for control in ("explicit_permissions", "concurrency_cancellation", "job_timeouts"):
            self.assertFalse(row["controls"][control])
            self.assertEqual(self.workflow(row)["controls"][control]["status"], "unknown")

    def test_missing_workflow_bytes_cannot_be_covered_by_a_present_file(self):
        sources = {self.path: self.source(self.document()), ".github/workflows/missing.yml": ""}
        row = self.row(sources)
        self.assertFalse(row["controls"]["job_timeouts"])
        self.assertEqual(self.workflow(row, ".github/workflows/missing.yml")["parse"]["status"], "unknown")

    def test_local_reusable_callee_supplies_runner_bounds_without_caller_timeout(self):
        caller, callee = self.document(), self.document()
        caller["jobs"] = {"call": {"uses": "./" + self.callee_path}}
        callee["on"] = {"workflow_call": {}}
        sources = {self.path: self.source(caller), self.callee_path: self.source(callee)}
        client = self.client(sources)
        row = self.row(sources, client=client)
        self.assertTrue(row["controls"]["job_timeouts"])
        self.assertEqual(self.workflow(row)["jobs"]["call"]["kind"], "reusable")
        client.workflow_source.assert_not_called()

    def test_exact_sha_callee_bounds_are_read_and_bound_to_that_revision(self):
        caller, callee = self.document(), self.document()
        ref = f"example/shared/{self.callee_path}@{self.revision}"
        caller["jobs"] = {"call": {"uses": ref}}
        callee["on"] = {"workflow_call": {}}
        sources = {self.path: self.source(caller)}
        client = self.client(sources)
        client.workflow_source.return_value = {"status": "pass", "content": self.source(callee)}
        row = self.row(sources, client=client)
        self.assertTrue(row["controls"]["job_timeouts"])
        client.workflow_source.assert_called_once_with("example/shared", self.callee_path, self.revision)
        evidence = row["workflow_configuration"]["reusable_workflows"][ref]
        self.assertEqual(evidence["ref"], self.revision)
        self.assertEqual(evidence["controls"]["job_timeouts"]["status"], "pass")

    def test_unavailable_or_floating_callee_cannot_borrow_a_runner_bound(self):
        for ref in (f"example/shared/{self.callee_path}@main",
                    f"example/shared/{self.callee_path}@{self.revision}"):
            with self.subTest(ref=ref):
                caller = self.document()
                caller["jobs"]["call"] = {"uses": ref}
                sources = {self.path: self.source(caller)}
                client = self.client(sources)
                row = self.row(sources, client=client)
                self.assertFalse(row["controls"]["job_timeouts"])
                self.assertEqual(self.workflow(row)["jobs"]["call"]["timeout"]["status"], "unknown")
                if ref.endswith("@main"):
                    client.workflow_source.assert_not_called()

    def test_nested_local_call_uses_the_remote_callees_exact_revision(self):
        caller, callee, leaf = self.document(), self.document(), self.document()
        ref = f"example/shared/{self.callee_path}@{self.revision}"
        leaf_path = ".github/workflows/leaf.yml"
        caller["jobs"] = {"call": {"uses": ref}}
        callee["on"] = leaf["on"] = {"workflow_call": {}}
        callee["jobs"] = {"leaf": {"uses": "./" + leaf_path}}
        sources = {self.path: self.source(caller)}
        client = self.client(sources)
        client.workflow_source.side_effect = lambda repo, path, sha: {
            "status": "pass", "content": self.source(callee if path == self.callee_path else leaf),
        }
        row = self.row(sources, client=client)
        self.assertTrue(row["controls"]["job_timeouts"])
        self.assertEqual([call.args for call in client.workflow_source.call_args_list], [
            ("example/shared", self.callee_path, self.revision),
            ("example/shared", leaf_path, self.revision),
        ])

    def test_recursive_local_calls_stop_with_unknown_bounds(self):
        caller, callee = self.document(), self.document()
        caller["on"] = callee["on"] = {"workflow_call": {}}
        caller["jobs"] = {"call": {"uses": "./" + self.callee_path}}
        callee["jobs"] = {"call": {"uses": "./" + self.path}}
        row = self.row({self.path: self.source(caller), self.callee_path: self.source(callee)})
        self.assertFalse(row["controls"]["job_timeouts"])
        self.assertEqual(self.workflow(row)["controls"]["job_timeouts"]["status"], "unknown")

    def test_reusable_read_budget_is_explicit_and_does_not_fetch_extra_sources(self):
        caller, callee = self.document(), self.document()
        callee["on"] = {"workflow_call": {}}
        caller["jobs"] = {str(i): {"uses": f"example/shared/.github/workflows/c{i}.yml@{self.revision}"}
                          for i in range(2)}
        sources = {self.path: self.source(caller)}
        client = self.client(sources)
        client.workflow_source.return_value = {"status": "pass", "content": self.source(callee)}
        with patch.object(audit, "MAX_REUSABLE_WORKFLOWS", 1):
            row = self.row(sources, client=client)
        self.assertFalse(row["controls"]["job_timeouts"])
        self.assertEqual(client.workflow_source.call_count, 1)
        self.assertEqual(self.workflow(row)["jobs"]["1"]["timeout"]["reason"], "reusable_source_budget")

    def test_previously_inspected_callee_cannot_hide_excessive_nesting(self):
        paths = [f".github/workflows/{name}.yml" for name in ("a", "b", "c")]
        sources = {}
        for index, path in enumerate(paths):
            document = self.document()
            document["on"] = {"workflow_call": {}}
            if index:
                document["jobs"] = {"call": {"uses": "./" + paths[index - 1]}}
            sources[path] = self.source(document)
        with patch.object(audit, "MAX_WORKFLOW_NESTING", 2):
            row = self.row(sources)
        self.assertTrue(self.workflow(row, paths[0])["controls"]["job_timeouts"]["status"] == "pass")
        self.assertEqual(self.workflow(row, paths[1])["controls"]["job_timeouts"]["status"], "pass")
        self.assertEqual(self.workflow(row, paths[2])["jobs"]["call"]["timeout"]["reason"],
                         "reusable_nesting_budget")
        self.assertFalse(row["controls"]["job_timeouts"])

    def test_non_regular_workflow_and_malformed_callee_stay_unverified(self):
        document = self.document()
        sources = {self.path: self.source(document)}
        client = self.client(sources)
        client.tree.return_value[0]["mode"] = "120000"
        row = self.row(sources, client=client)
        self.assertFalse(row["controls"]["explicit_permissions"])
        self.assertEqual(self.workflow(row)["parse"]["reason"], "non_regular_workflow")
        document["jobs"] = {"call": {"uses": date(2026, 1, 1)}}
        row = self.row({self.path: self.source(document)})
        self.assertFalse(row["controls"]["job_timeouts"])
        self.assertEqual(self.workflow(row)["jobs"]["call"]["timeout"]["reason"], "immutable_callee_required")
        json.dumps(row)


class ReusableWorkflowSourceTests(unittest.TestCase):
    def test_immutable_reads_use_existing_transport_and_cache_the_exact_source(self):
        client = audit.GitHub("not-used")
        client.texts = Mock(return_value=["on: workflow_call\njobs: {}\n"])
        args = ("example/shared", ".github/workflows/test.yml", "a" * 40)
        first = client.workflow_source(*args)
        second = client.workflow_source(*args)
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "pass")
        client.texts.assert_called_once_with(args[0], [args[1]], args[2])

    def test_floating_and_path_traversal_sources_never_reach_transport(self):
        client = audit.GitHub("not-used")
        client.texts = Mock()
        for args in (("example/shared", ".github/workflows/test.yml", "main"),
                     ("example/shared", "../outside.yml", "a" * 40),
                     ("../shared", ".github/workflows/test.yml", "a" * 40)):
            with self.subTest(args=args):
                self.assertEqual(client.workflow_source(*args)["status"], "unknown")
        client.texts.assert_not_called()

    def test_denied_missing_and_truncated_source_is_unknown_without_raw_diagnostics(self):
        for value in ([], [""], ["a" * 262_145], RuntimeError("private transport detail")):
            with self.subTest(value=type(value).__name__):
                client = audit.GitHub("not-used")
                client.texts = Mock(side_effect=value) if isinstance(value, Exception) else Mock(return_value=value)
                result = client.workflow_source("example/shared", ".github/workflows/test.yml", "a" * 40)
                self.assertEqual(result["status"], "unknown")
                self.assertNotIn("private transport detail", str(result))
                self.assertNotIn("content", result)


if __name__ == "__main__":
    unittest.main()
