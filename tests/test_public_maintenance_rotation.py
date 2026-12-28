"""Read-only schedule selection and bounded GitHub readback with offline fixtures."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import maintenance_inventory as inventory
from test_maintenance_inventory import registry_entry, row


def entry(repository):
    return dict(registry_entry(), repository=repository["full_name"], repository_id=repository["id"])


class PublicRotationTests(unittest.TestCase):
    def run_inventory(self, public, registry, *, second=None, override=None, expected=0):
        """Exercise the scheduled entry point. Requests must be GETs to these fixture routes."""
        self.requests = []
        owner = "/users/edithatogo"
        pages = iter([public, public if second is None else second])
        routes = {"/repos/" + repo["full_name"]: repo for repo in public}

        def request(method, path, *, max_retries):
            self.assertEqual((method, max_retries), ("GET", 0))
            self.requests.append(path)
            if override:
                value = override(path, self.requests.count(path))
                if value is not None:
                    return value
            if path == owner:
                return {"id": inventory.OWNER_ID, "login": inventory.OWNER, "public_repos": len(public)}
            if path.startswith(owner + "/repos?"):
                return next(pages)
            if path in routes:
                return routes[path]
            if path.endswith("/branches/main"):
                return {"name": "main", "commit": {"sha": "a" * 40}}
            if path.endswith("/contents/.github/workflows?ref=" + "a" * 40):
                return [{"name": "ci.yml", "type": "file", "sha": "b" * 40, "path": ".github/workflows/ci.yml"}]
            self.fail("unexpected repository request")

        output = io.StringIO()
        with (patch.dict(inventory.os.environ, GH_TOKEN="fixture", GITHUB_SHA="f" * 40),
              patch("maintenance_capabilities.load", return_value={"repositories": registry}),
              patch.object(inventory, "_build_client") as client, redirect_stdout(output)):
            client.return_value.request_json.side_effect = request
            status = inventory.main()
        self.assertEqual(status, expected)
        report = json.loads(output.getvalue())
        self.assertFalse(report["write_authorized"])
        return report

    def assert_no_repository_read(self):
        self.assertFalse([path for path in self.requests if path.startswith("/repos/")])

    def test_public_discovery_precedes_fixed_and_rotating_targets(self):
        missing = next(iter(inventory.SOURCES))
        stale = dict(registry_entry(), repository=missing, repository_id=999)
        public = [row(), row("edithatogo/new", 12), row("edithatogo/docs", 13)]
        public[-1]["has_pull_requests"] = False
        report = self.run_inventory(public, [stale, entry(public[0]), entry(public[-1])])
        self.assertEqual([x["repository"] for x in report["observations"]], ["edithatogo/paper"])
        self.assertEqual(report["registry_proposals"], ["edithatogo/new"])
        self.assertTrue(report["observation_complete"])
        self.assertEqual(sum(p.startswith("/users/edithatogo/repos?") for p in self.requests[:3]), 2)
        self.assertFalse(any(p.startswith("/repos/") and not p.startswith("/repos/edithatogo/paper")
                             for p in self.requests))
        self.assertNotIn(missing, json.dumps(report))

    def test_incomplete_or_changing_inventory_stops_before_named_reads(self):
        for second in ([], [dict(row(), has_pull_requests=False)], [dict(row(), default_branch="dev")],
                       [dict(row(), id=99)], [dict(row(), private=True)]):
            with self.subTest(second=second):
                report = self.run_inventory([row()], [registry_entry()], second=second, expected=1)
                self.assert_no_repository_read()
                self.assertFalse(report["observation_complete"])
                self.assertFalse(report["public_scope"]["discovery_complete"])

    def test_owner_failure_cannot_fall_back_to_registry(self):
        def deny(path, call):
            if path.startswith("/users/"):
                raise inventory.GitHubAPIError("response text", status=403)
        report = self.run_inventory([row()], [registry_entry()], override=deny, expected=1)
        self.assert_no_repository_read()
        self.assertFalse(report["public_scope"]["discovery_complete"])
        self.assertEqual(report["discovery_error"], {"stage": "discovery", "http_status": 403})
        self.assertNotIn("response text", json.dumps(report))

    def test_discovery_does_not_coerce_booleans_and_numeric_lookalikes(self):
        for wrong in (True, 1.0):
            with self.subTest(public_repos=wrong):
                def malformed(path, call):
                    if path == "/users/edithatogo":
                        return {"id": inventory.OWNER_ID, "login": inventory.OWNER, "public_repos": wrong}
                result = self.run_inventory([row()], [registry_entry()], override=malformed, expected=1)
                self.assertFalse(result["public_scope"]["discovery_complete"])
                self.assert_no_repository_read()
        for first, last in ((1, True), (True, 1), (1.0, True)):
            with self.subTest(first=first, last=last):
                result = self.run_inventory([dict(row(), has_pull_requests=first)], [registry_entry()],
                                            second=[dict(row(), has_pull_requests=last)], expected=1)
                self.assertFalse(result["public_scope"]["discovery_complete"])
                self.assert_no_repository_read()

    def test_untrusted_status_does_not_enter_diagnostics(self):
        def broken(path, call):
            raise inventory.GitHubAPIError("response text", status="unverified")
        result = self.run_inventory([row()], [registry_entry()], override=broken, expected=1)
        self.assert_no_repository_read()
        self.assertEqual(result["discovery_error"], {"stage": "discovery"})
        self.assertNotIn("unverified", json.dumps(result))

    def test_unavailable_or_reused_name_is_never_probed(self):
        for record in (dict(registry_entry(), repository_id=99), dict(registry_entry(), default_branch="old"),
                       dict(registry_entry(), repository_id=None), dict(registry_entry(), visibility="private")):
            with self.subTest(record=record):
                self.run_inventory([row()], [record], expected=1)
                self.assert_no_repository_read()

    def test_ineligible_public_entries_are_not_rotation_slots(self):
        for flags in ({"archived": True}, {"fork": True}, {"disabled": True}, {"has_pull_requests": False},
                      {"has_pull_requests": None}):
            with self.subTest(flags=flags):
                self.run_inventory([dict(row(), **flags)], [registry_entry()], expected=1)
                self.assert_no_repository_read()

    def test_governance_review_allows_observation_only(self):
        report = self.run_inventory([row()], [dict(registry_entry(), maintenance_tier="review_required")])
        self.assertEqual(report["classification"], {"governance_review": 1})
        self.assertTrue(report["observation_complete"])
        self.assertEqual(report["observations"][0]["state"], "observed")

    def test_live_identity_drift_does_not_return_workflow_names(self):
        for at in (1, 2):
            for fields in ({"id": 12}, {"owner": {"id": 123, "login": inventory.OWNER}},
                           {"default_branch": "other"}, {"has_pull_requests": False},
                           {"visibility": "private", "private": True}):
                with self.subTest(at=at, flags=fields):
                    def change(path, call):
                        if path == "/repos/edithatogo/paper" and call == at:
                            return dict(row(), **fields)
                    result = self.run_inventory([row()], [registry_entry()], override=change, expected=1)
                    self.assertFalse(result["observation_complete"])
                    self.assertNotIn("workflow_blobs", json.dumps(result))
                    self.assertNotIn("edithatogo/paper", json.dumps(result))
                    if at == 1:
                        self.assertFalse(any("/branches/" in p for p in self.requests))

    def test_missing_or_wrong_branch_on_either_read_is_incomplete(self):
        for at, stage in ((1, "branch"), (2, "branch_recheck")):
            for data in ({}, {"name": "other"}):
                with self.subTest(at=at, data=data):
                    def change(path, call):
                        if path.endswith("/branches/main") and call == at:
                            return dict(data, commit={"sha": "a" * 40})
                    result = self.run_inventory([row()], [registry_entry()], override=change, expected=1)
                    self.assertFalse(result["observation_complete"])
                    bad, = result["observations"]
                    self.assertEqual((bad["state"], bad["stage"]), ("unknown", stage))
                    self.assertNotIn("repository", bad)
                    self.assertNotIn("workflow_blobs", bad)
                    self.assertEqual(sum("/contents/" in p for p in self.requests), at - 1)

    def test_changed_head_is_incomplete_for_the_whole_sample(self):
        public = [row(), row("edithatogo/other", 12)]

        def change(path, call):
            if path.endswith("paper/branches/main") and call == 2:
                return {"name": "main", "commit": {"sha": "d" * 40}}
        result = self.run_inventory(public, list(map(entry, public)), override=change, expected=1)
        self.assertTrue(result["public_scope"]["discovery_complete"])
        self.assertFalse(result["observation_complete"])
        self.assertEqual(result["unknown"], 1)
        self.assertEqual([r["state"] for r in result["observations"]], ["observed", "unknown"])
        self.assertNotIn("edithatogo/paper", json.dumps(result))

    def test_workflow_failure_reports_only_the_stage_and_status(self):
        def deny(path, call):
            if "/contents/" in path:
                raise inventory.GitHubAPIError("provider response", status=404)
        result = self.run_inventory([row()], [registry_entry()], override=deny, expected=1)
        bad, = result["observations"]
        self.assertEqual(set(bad), {"target_sha256", "state", "stage", "http_status"})
        self.assertEqual((bad["stage"], bad["http_status"], bad["state"]), ("workflows", 404, "unknown"))
        self.assertNotIn("provider response", json.dumps(result))

    def test_observations_stay_bounded_and_fixed_references_are_review_leads(self):
        fixed = next(iter(inventory.SOURCES))
        public = [row(f"edithatogo/s{i:02}", 100 + i) for i in range(40)] + [row(fixed, 200)]
        old = [dict(registry_entry(), repository=f"edithatogo/stale{i:02}", repository_id=300+i)
               for i in range(40)]
        result = self.run_inventory(public, old + list(map(entry, public)))
        observations = result["observations"]
        self.assertEqual(len(observations), inventory.BATCH + 1)
        self.assertEqual(observations[0]["repository"], fixed)
        self.assertEqual(result["review_changes"], len(inventory.SOURCES[fixed]))
        self.assertEqual(observations[0]["baseline_changes"], sorted(inventory.SOURCES[fixed]))
        self.assertTrue(result["observation_complete"])
        self.assertLessEqual(len(self.requests), 3 + 5 * len(observations))
