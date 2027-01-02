"""The daily public rotation is an observation, never a work claim."""
from http.client import IncompleteRead
import io
import json
import unittest
from unittest.mock import Mock, patch

import maintenance_intake as intake
from test_maintenance_inventory import registry_entry, row

SHA = "a" * 40
REPO = "edithatogo/paper"
ENTRY = registry_entry()
META = dict(row(), has_issues=True, open_issues_count=1)
ISSUE = dict(id=12, number=3, repository_url="https://api.github.com/repos/" + REPO,
             title="Untrusted title", body="Private marker", labels=[], user={"id": 15080672},
             sub_issues_summary={"total": 0}, issue_dependencies_summary={"blocked_by": 0},
             state="open", updated_at="2026-12-30T00:00:00Z", locked=False)
OBS = dict(state="observed", repository=REPO, revision=SHA)
REPORT = dict(producer=SHA, public_scope={"discovery_complete": True}, observations=[OBS],
              observation_complete=True, write_authorized=False)


class IntakeTests(unittest.TestCase):
    def collect(self, rows, final=META, head=SHA, meta=META, report=REPORT):
        get = Mock(side_effect=[meta, rows, {"name": "main", "commit": {"sha": head}}, final])
        result = intake.collect(get, [ENTRY], report, SHA)
        self.assertFalse(result["write_authorized"] or result["model_authorized"])
        self.assertNotIn("marker", json.dumps(result))
        return result

    def test_routes_existing_checks_and_preserves_unresolved_criteria(self):
        issue = dict(ISSUE, title="[Quality frontier] Close warranted testing and CI/CD gaps",
                     body="- [ ] Confirm applicability and document exclusions.\n- [x] Done\n"
                          "- [ ] #21\n- [ ] Private marker")
        result = self.collect([issue])
        target, = result["targets"]
        self.assertEqual(target["revision"], SHA)
        self.assertEqual(target["repository_id"], 11)
        lead, = target["leads"]
        self.assertEqual(lead["recipes"], ["execution_applicability"])
        self.assertEqual(lead["related"], [21])
        self.assertEqual(lead["unmapped"], 1)
        self.assertEqual(lead["route"], "quality")
        self.assertEqual(result["routes"], {"quality": 1})
        self.assertEqual(len(intake.RECIPES), 13)
        self.assertEqual(intake.route(REPO, dict(issue, body="- [ ] #3\n+ [ ] other"))["route"], "checklist_review")
        self.assertNotEqual(intake.route(REPO, dict(issue, user={"id": 2}))["route"], "quality")

    def test_crlf_references_and_missing_authors(self):
        issue = dict(ISSUE, title="[Quality frontier] Testing",
                     body="- [ ] Confirm applicability and document exclusions.\r\n"
                          "- [ ] edithatogo/paper#21\r\n- [ ] edithatogo/other#22\r\n")
        plan = intake.route(REPO, issue)
        self.assertEqual(plan["recipes"], ["execution_applicability"])
        self.assertEqual(plan["related"], [21])
        self.assertEqual(plan["unmapped"], 1)
        other = dict(ISSUE, id=55, number=9, user=None)
        meta = dict(META, open_issues_count=2)
        result = self.collect([issue, other], meta=meta, final=meta)
        self.assertEqual(result["routes"], {"quality": 1, "author_review": 1})

    def test_invalid_input_emits_an_inert_json_receipt(self):
        with patch.object(intake.inventory, "_build_client"), patch.dict("os.environ", GH_TOKEN="unused",
                GITHUB_SHA=SHA), patch("sys.stdin", io.StringIO("marker")), patch(
                "sys.stdout", new_callable=io.StringIO) as out, patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(intake.main(), 2)
        result = json.loads(out.getvalue())
        self.assertFalse(result["model_authorized"] or result["write_authorized"])
        self.assertEqual(result["error"], "intake_unavailable")

    def test_same_repo_ci_only_and_holds_first(self):
        link = "https://github.com/" + REPO + "/actions/runs/18"
        issue = dict(ISSUE, user={"id": 41898282}, labels=[{"name": "ci-failure"}], body=link)
        self.assertEqual(intake.route(REPO, issue)["run_id"], 18)
        for overrides in ({"body": link.replace("paper", "other")}, {"body": link + " " + link + "2"},
                          {"user": {"id": 1}}, {"body": link + "bad"}):
            self.assertEqual(intake.route(REPO, {**issue, **overrides})["route"], "ci_review")
        for label in ("SECURITY", "agent:hold", "external-hold", "umbrella", "status:blocked", "blocked-external"):
            issue["labels"] = [{"name": "ci-failure"}, {"name": label}]
            self.assertEqual(intake.route(REPO, issue)["route"], "held")

    def test_a_failed_read_does_not_hide_other_repositories(self):
        other = dict(ENTRY, repository="edithatogo/other", repository_id=42)
        report = dict(REPORT, observations=[dict(OBS, repository=other["repository"]), OBS])
        get = Mock(side_effect=[IncompleteRead(b"Private marker"), META, [ISSUE],
                                {"name": "main", "commit": {"sha": SHA}}, META])
        result = intake.collect(get, [ENTRY, other], report, SHA)
        self.assertEqual(result["failures"], [{"repository_id": 42, "reason": "read_failed"}])
        self.assertNotIn("marker", json.dumps(result))
        self.assertEqual(result["routes"], {"residual": 1})
        self.assertEqual(self.collect([], meta=dict(META, has_issues=False))["unknown"], 0)

    def test_native_relationships_before_residual_and_dependency_before_recipe(self):
        parent = ISSUE["repository_url"] + "/issues/18"
        child = dict(ISSUE, parent_issue_url=parent)
        children = dict(ISSUE, sub_issues_summary={"total": 2, "completed": 2})
        self.assertEqual(intake.route(REPO, child), {"route": "linked_work", "parent": 18})
        self.assertEqual(intake.route(REPO, children), {"route": "linked_work", "children": 2})
        self.assertEqual(intake.route(REPO, dict(child, parent_issue_url=parent.replace("paper", "other"))),
                         {"route": "linked_work"})
        self.assertEqual(intake.route(REPO, dict(child, locked=True)), {"route": "held"})
        lead = dict(ISSUE, title="Testing: adopt bounded test-acceleration profiles")
        blocked = dict(lead, issue_dependencies_summary={"blocked_by": 1, "total_blocked_by": 2})
        self.assertEqual(intake.route(REPO, blocked), {"route": "held"})
        self.assertEqual(intake.route(REPO, dict(lead, issue_dependencies_summary={"blocked_by": 0,
                         "total_blocked_by": 2})), {"route": "test_acceleration"})
        for key in ("sub_issues_summary", "issue_dependencies_summary"):
            self.assertEqual(self.collect([{k: v for k, v in ISSUE.items() if k != key}])["unknown"], 1)
        for field, value in [("sub_issues_summary", {"total": -1}),
                             ("issue_dependencies_summary", {"blocked_by": False})]:
            self.assertEqual(self.collect([{**ISSUE, field: value}])["unknown"], 1)
        def version(issue):
            return self.collect([issue])["targets"][0]["leads"][0]["version"]
        for variant in (child, children, dict(ISSUE, issue_dependencies_summary={"blocked_by": 1})):
            self.assertNotEqual(version(ISSUE), version(variant))

    def test_owner_track_lead_is_never_a_path_or_a_command(self):
        track = dict(ISSUE, body="See `conductor/tracks/private_marker_20261231/plan.md`")
        self.assertEqual(intake.route(REPO, track), {"route": "conductor"})
        self.assertEqual(intake.route(REPO, dict(track, body="[index](./conductor/tracks/x/index.md)")),
                         {"route": "conductor"})
        for changes in (dict(user={"id": 2}), dict(body="https://example.org/conductor/tracks/x/"),
                        dict(body="https://example.org/?p=conductor/tracks/x/plan.md"),
                        dict(body="[doc](https://example.org/(conductor/tracks/x/plan.md))"),
                        dict(body="x/(conductor/tracks/x)/../../other"),
                        dict(body="conductor/tracks/x/../../other"),
                        dict(body="conductor/tracks/../bad"), dict(body="conductor/tracks/")):
            self.assertEqual(intake.route(REPO, {**track, **changes}), {"route": "residual"})
        self.assertEqual(intake.route(REPO, dict(track, locked=True)), {"route": "held"})

    def test_fallbacks_and_pr_filter(self):
        for overrides, expected in [
            ({"title": "Dependency Dashboard"}, "dependency_dashboard"),
            ({"title": "[Scorecard] Report"}, "taxonomy"),
            ({"labels": [{"name": "Conductor"}]}, "conductor"),
            ({"labels": [{"name": "type:track"}]}, "conductor"),
            ({"labels": [{"name": "type:validation"}]}, "package_review"),
            ({"title": "Testing: adopt bounded test-acceleration profiles"}, "test_acceleration"),
            ({"locked": True}, "held"), ({}, "residual")]:
            self.assertEqual(intake.route(REPO, {**ISSUE, **overrides})["route"], expected)
        self.assertEqual(self.collect([dict(ISSUE, pull_request={})])["routes"], {})

    def test_incomplete_inventory_retains_numeric_counts_and_stays_unknown(self):
        meta = dict(META, open_issues_count=2)
        for rows, counts in (
            ([ISSUE], {"expected": 2, "observed": 1, "unique_ids": 1, "unique_numbers": 1}),
            ([ISSUE, dict(ISSUE, number=4)],
             {"expected": 2, "observed": 2, "unique_ids": 1, "unique_numbers": 2}),
            ([ISSUE, dict(ISSUE, id=13)],
             {"expected": 2, "observed": 2, "unique_ids": 2, "unique_numbers": 1}),
        ):
            with self.subTest(counts=counts):
                result = self.collect(rows, meta=meta, final=meta)
                self.assertEqual(result["failures"], [{"repository_id": 11,
                                 "reason": "incomplete", "counts": counts}])
                self.assertEqual(result["unknown"], 1)
                self.assertEqual(result["targets"], [])
        pull = dict(ISSUE, id=13, number=4, pull_request={})
        result = self.collect([ISSUE, pull], meta=meta, final=meta)
        self.assertEqual(result["unknown"], 0)
        self.assertEqual(result["routes"], {"residual": 1})
        client = Mock()
        client.request_json.side_effect = [meta, [ISSUE]]
        with patch.object(intake.inventory, "_build_client", return_value=client), patch.object(
                intake, "load", return_value={"repositories": [ENTRY]}), patch.dict(
                "os.environ", GH_TOKEN="unused", GITHUB_SHA=SHA), patch(
                "sys.stdin", io.StringIO(json.dumps(REPORT))), patch(
                "sys.stdout", new_callable=io.StringIO) as out, patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(intake.main(), 1)
        report = json.loads(out.getvalue())
        self.assertEqual(report["unknown"], 1)
        self.assertFalse(report["write_authorized"] or report["model_authorized"])
        self.assertEqual(report["failures"][0]["counts"]["observed"], 1)

    def test_fail_closed_on_changed_source_incomplete_pages_or_bad_scope(self):
        for rows, args in [([ISSUE], {"head": "b"*40}), ([ISSUE], {"final": dict(META, private=True)}),
                           ([ISSUE], {"meta": dict(META, id=99)}), ([], {}), ([ISSUE, ISSUE], {}),
                           ([dict(ISSUE, repository_url="other")], {}), ([dict(ISSUE, number=True)], {}),
                           ([dict(ISSUE, state="closed")], {}), ([dict(ISSUE, labels="marker")], {})]:
            result = self.collect(rows, **args)
            self.assertEqual(result["unknown"], 1)
            self.assertFalse(result["routes"])
        get = Mock()
        for changes in ({"producer": "a"}, {"public_scope": {"discovery_complete": False}},
                        {"observations": [OBS, OBS]}, {"write_authorized": True}):
            with self.assertRaises(ValueError):
                intake.collect(get, [ENTRY], {**REPORT, **changes}, SHA)
        get.assert_not_called()
