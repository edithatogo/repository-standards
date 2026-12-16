"""Native security observations never turn partial reads or source deletion into closure."""

import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

import security_alerts as alerts
from issue_lifecycle import digest
from merge_conflict_github import API, TransportError


REPO = "owner/repository"
ROOT = "/repos/" + REPO
BASE, HEAD = "a" * 40, "b" * 40
NOW = "2026-12-16T06:00:00Z"
LATER = "2026-12-16T07:00:00Z"
PRIVATE = "private-fixture-value-must-never-leave-the-reader"


def native(kind, number=1, *, state="open", classification="general"):
    value = dict(number=number, created_at=NOW, updated_at=NOW, state=state,
                 url="https://api.github.com" + ROOT + f"/{kind}/alerts/{number}",
                 secret=PRIVATE, body=PRIVATE, dismissed_comment=PRIVATE,
                 location={"path": PRIVATE}, first_location_detected={"path": PRIVATE})
    if kind == "dependabot":
        value.update(security_advisory={"ghsa_id": "GHSA-abcd-1234-efgh", "severity": "high",
                                        "classification": classification, "summary": PRIVATE},
                     fixed_at=LATER if state == "fixed" else None,
                     dismissed_at=LATER if state == "dismissed" else None,
                     dismissed_reason="inaccurate" if state == "dismissed" else None)
    elif kind == "code-scanning":
        value.update(rule={"id": "fixture/rule", "severity": "error", "description": PRIVATE},
                     tool={"name": "CodeQL", "guid": None, "version": "fixture"},
                     most_recent_instance={"ref": "refs/heads/main", "commit_sha": HEAD,
                         "state": state, "category": "analysis/python", "environment": "{}",
                         "analysis_key": "workflow:job",
                         "location": {"path": PRIVATE}, "message": {"text": PRIVATE}},
                     fixed_at=LATER if state == "fixed" else None,
                     dismissed_at=None, dismissed_reason=None)
    else:
        value.update(secret_type="fixture_token", validity="unknown",
                     resolution="revoked" if state == "resolved" else None,
                     resolved_at=LATER if state == "resolved" else None,
                     resolution_comment=PRIVATE, locations_url=PRIVATE)
    return value


class Provider:
    def __init__(self):
        self.head = BASE
        self.rows = {kind: [] for kind in alerts.KINDS}
        self.calls = []
        self.page_hook = self.get_hook = None
        self.advisory_type = "reviewed"
        self.analysis = dict(id=31, ref="refs/heads/main", commit_sha=HEAD,
            tool={"name": "CodeQL", "guid": None}, category="analysis/python",
            analysis_key="workflow:job",
            environment="{}", error="", warning="", rules_count=10, results_count=0)

    def get(self, path):
        self.calls.append(path)
        if self.get_hook:
            result = self.get_hook(path)
            if result is not None:
                return result
        if path == ROOT:
            return dict(id=17, full_name=REPO, default_branch="main", archived=False, disabled=False)
        if path == ROOT + "/git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.head}}
        if path.startswith(ROOT + "/compare/"):
            return dict(status="ahead", base_commit={"sha": BASE}, merge_base_commit={"sha": BASE})
        if path == "/advisories/GHSA-abcd-1234-efgh":
            return {"ghsa_id": "GHSA-abcd-1234-efgh", "type": self.advisory_type}
        if path == ROOT + "/code-scanning/analyses/31":
            return copy.deepcopy(self.analysis)
        for kind in alerts.KINDS:
            prefix = ROOT + f"/{kind}/alerts/"
            if path.startswith(prefix):
                number = int(path[len(prefix):].split("?")[0])
                if kind == "secret-scanning":
                    assert parse_qs(urlsplit(path).query) == {"hide_secret": ["true"]}
                return copy.deepcopy(next(row for row in self.rows[kind] if row["number"] == number))
        raise AssertionError("unexpected request")

    def page(self, path):
        self.calls.append(path)
        if self.page_hook:
            result = self.page_hook(path)
            if result is not None:
                return result
        parsed, query = urlsplit(path), parse_qs(urlsplit(path).query)
        kind = parsed.path.split("/")[-2]
        if kind == "secret-scanning":
            assert query["hide_secret"] == ["true"]
        start = int(query.get("after", ["0"])[0])
        rows = copy.deepcopy(self.rows[kind][start:start + 100])
        link = ""
        if start + 100 < len(self.rows[kind]):
            base = parsed.path + "?" + urlencode({key: value[0] for key, value in query.items() if key != "after"})
            link = f'<https://api.github.com{base}&after={start + 100}>; rel="next"'
        return rows, link

    def evidence(self, binding, stage):
        return dict(binding, stage=stage, verified=True, receipt_sha256="c" * 64)


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.provider = Provider()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "AGENTS.md").write_text("# Owned fixture\n")
        self.manifest = {"schema_version": 1, "repository": REPO, "packages": [{
            "id": "WP-01", "objective": "Repair a selected security finding", "status": "active",
            "milestones": ["F03.1"], "integrator": "root", "branch": "work/security",
            "pull_request": 12, "acceptance": ["Existing receiving checks and native closure"],
            "context": ["AGENTS.md"], "writers": [{"owner": "worker", "paths": ["src/"]}],
            "evidence": [], "exclusions": ["No operational authority"]}]}
        self.dag = {"milestones": [{"id": "F03.1", "status": "in_progress", "requires": []}]}

    def observe(self, **kwargs):
        return alerts.observe_alerts(self.provider.get, self.provider.page, REPO, **kwargs)

    def handoff(self, kind="dependabot", classification="general"):
        self.provider.head = BASE
        self.provider.rows[kind] = [native(kind, classification=classification)]
        return alerts.prepare_handoff(self.provider.get, REPO, kind, 1, source_sha=BASE,
            root=self.root, manifest=self.manifest, dag=self.dag, package_id="WP-01")

    def verify(self, handoff, **kwargs):
        return alerts.verify_completion(self.provider.get, REPO, handoff, source_sha=HEAD,
            expected_handoff_sha256=handoff["handoff_sha256"], **kwargs)

    def test_all_pages_and_all_categories_are_projected_without_private_values(self):
        for kind in alerts.KINDS:
            self.provider.rows[kind] = [native(kind, n) for n in range(1, 206)]
        report = self.observe()
        self.assertTrue(report["complete"])
        for result in report["categories"].values():
            self.assertEqual(result["observed_count"], 205)
            self.assertEqual(result["open_count"], 205)
            self.assertTrue(result["complete"])
        encoded = json.dumps(report)
        self.assertNotIn(PRIVATE, encoded)
        self.assertNotIn("location", encoded)
        self.assertNotIn("summary", encoded)
        self.assertNotIn("secret_type", encoded)
        self.assertNotIn(REPO, encoded)
        self.assertTrue(any("after=200" in path for path in self.provider.calls))
        self.assertTrue(all("page=" not in path.replace("per_page=", "")
                            for path in self.provider.calls if "/dependabot/alerts?" in path))

    def test_raw_secrets_are_not_hashed_into_record_fingerprints(self):
        self.provider.rows["secret-scanning"] = [native("secret-scanning")]
        first = self.observe(kinds=("secret-scanning",))
        self.provider.rows["secret-scanning"][0]["secret"] = "different-private-fixture"
        second = self.observe(kinds=("secret-scanning",))
        self.assertEqual(first["categories"], second["categories"])

    def test_missing_pages_duplicate_ids_and_limits_never_become_complete(self):
        self.provider.rows["dependabot"] = [native("dependabot", n) for n in range(1, 102)]
        for mode in ("unavailable", "duplicate", "limit", "malformed"):
            with self.subTest(mode=mode):
                def hook(path):
                    if "after=" in path:
                        if mode == "unavailable":
                            raise RuntimeError(PRIVATE)
                        if mode == "duplicate":
                            return [native("dependabot", 1)], ""
                        if mode == "malformed":
                            return {"body": PRIVATE}, ""
                    return None
                self.provider.page_hook = hook
                result = self.observe(kinds=("dependabot",), limit=100 if mode == "limit" else 1000)
                self.assertFalse(result["complete"])
                self.assertIsNone(result["categories"]["dependabot"]["open_count"])
                self.assertNotIn(PRIVATE, json.dumps(result))

    def test_pagination_cannot_change_origin_path_filters_or_repeat_a_cursor(self):
        base = ROOT + "/secret-scanning/alerts?per_page=100&sort=created&direction=asc&hide_secret=true"
        candidates = [
            "https://example.invalid" + base + "&after=100",
            "https://api.github.com" + base.replace("/alerts?", "/alerts/1/locations?") + "&after=100",
            "https://api.github.com" + base.replace("hide_secret=true", "hide_secret=false") + "&after=100",
            "https://api.github.com" + base + "&state=resolved&after=100",
            "https://api.github.com" + base + "&after=100&after=200",
            "https://api.github.com" + base + "&after=100",
        ]
        for link in candidates:
            with self.subTest(link=link):
                self.provider.page_hook = lambda path: ([native("secret-scanning")],
                                                       f'<{link}>; rel="next"')
                result = self.observe(kinds=("secret-scanning",))
                self.assertFalse(result["complete"])
                self.assertLessEqual(len([p for p in self.provider.calls if "after=" in p]), 2)
                self.provider.calls.clear()

    def test_mutating_inventory_and_default_branch_remain_unverified(self):
        count = 0
        def changing(path):
            nonlocal count
            count += 1
            return [native("dependabot", count)], ""
        self.provider.page_hook = changing
        self.assertFalse(self.observe(kinds=("dependabot",))["complete"])
        self.provider.page_hook = lambda path: (setattr(self.provider, "head", HEAD) or [], "")
        self.assertFalse(self.observe(kinds=("dependabot",))["complete"])

    def test_aggregate_has_counts_and_no_records_or_names(self):
        self.provider.rows["dependabot"] = [native("dependabot")]
        summary = alerts.aggregate(self.observe())
        self.assertEqual(summary["categories"]["dependabot"]["open_count"], 1)
        self.assertNotIn("records", json.dumps(summary))
        self.assertNotIn(REPO, json.dumps(summary))
        self.assertFalse(summary["write_authorized"])

    def test_cli_defaults_to_safe_aggregate_and_never_requests_a_mutation(self):
        self.provider.rows["secret-scanning"] = [native("secret-scanning")]
        provider = self.provider
        class Adapter:
            def request(self, method, path, **kwargs):
                if method != "GET":
                    raise AssertionError("write attempted")
                return provider.page(path) if kwargs.get("include_link") else provider.get(path)
        with patch.object(alerts, "API", return_value=Adapter()), redirect_stdout(io.StringIO()) as output:
            code = alerts.main(["observe", "--repository", REPO])
        self.assertEqual(code, 0)
        self.assertNotIn(PRIVATE, output.getvalue())
        self.assertNotIn("records", output.getvalue())
        self.assertNotIn(REPO, output.getvalue())
        summary = json.loads(output.getvalue())
        self.assertEqual(summary["categories"]["secret-scanning"]["open_count"], 1)

    def test_unknown_classification_is_not_zero_malware_or_a_summary_inference(self):
        row = native("dependabot", classification="unknown")
        row["security_advisory"]["summary"] = "A malware report"
        self.provider.rows["dependabot"] = [row]
        counts = self.observe()["categories"]["dependabot"]["classification_counts"]
        self.assertEqual(counts, {"general": 0, "malware": 0, "unknown": 1})

    def test_handoff_binds_existing_scope_and_keeps_security_hold(self):
        handoff = self.handoff()
        self.assertEqual(handoff["source_sha"], BASE)
        self.assertEqual(handoff["package_id"], "WP-01")
        self.assertIn("security", handoff["retained_holds"])
        for flag in ("execution_authorized", "write_authorized", "close_authorized"):
            self.assertFalse(handoff[flag])
        self.assertNotIn(PRIVATE, json.dumps(handoff))
        self.manifest["packages"][0]["writers"][0]["paths"] = ["other/"]
        second = self.handoff()
        self.assertNotEqual(handoff["scope_sha256"], second["scope_sha256"])
        self.provider.head = HEAD
        with self.assertRaises(alerts.AlertError):
            alerts.prepare_handoff(self.provider.get, REPO, "dependabot", 1, source_sha=BASE,
                root=self.root, manifest=self.manifest, dag=self.dag, package_id="WP-01")

    def test_unknown_dependency_classification_uses_only_native_advisory_type(self):
        handoff = self.handoff(classification="unknown")
        self.assertEqual(handoff["classification"], "general")
        self.provider.advisory_type = "malware"
        handoff = self.handoff(classification="unknown")
        self.assertEqual(handoff["classification"], "malware")
        self.provider.advisory_type = "not-a-supported-classification"
        handoff = self.handoff(classification="unknown")
        self.assertEqual(handoff["classification"], "unknown")

    def test_dependency_fixed_requires_native_state_receiving_and_stable_source(self):
        handoff = self.handoff()
        self.provider.head = HEAD
        self.provider.rows["dependabot"] = [native("dependabot", state="fixed")]
        self.assertTrue(self.verify(handoff)["native_closure_observed"])
        self.assertFalse(self.verify(handoff)["completion_verified"])
        self.assertTrue(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])
        self.provider.rows["dependabot"][0]["state"] = "dismissed"
        self.assertFalse(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])
        self.provider.head = BASE
        self.assertFalse(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])

    def test_code_closure_requires_same_source_same_tool_complete_analysis(self):
        handoff = self.handoff("code-scanning")
        self.provider.head = HEAD
        self.provider.rows["code-scanning"] = [native("code-scanning", state="fixed")]
        good = copy.deepcopy(self.provider.analysis)
        for field, bad in (("commit_sha", BASE), ("error", PRIVATE), ("warning", PRIVATE),
                           ("rules_count", 0), ("tool", {"name": "Different", "guid": None}),
                           ("category", "other"), ("ref", "refs/heads/other"),
                           ("analysis_key", "other:job")):
            with self.subTest(field=field):
                self.provider.analysis = dict(good, **{field: bad})
                result = self.verify(handoff, analysis_id=31, verify_evidence=self.provider.evidence)
                self.assertFalse(result["completion_verified"])
                self.assertNotIn(PRIVATE, json.dumps(result))
        self.provider.analysis = good
        self.assertFalse(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])
        self.assertTrue(self.verify(handoff, analysis_id=31,
                                    verify_evidence=self.provider.evidence)["completion_verified"])

    def test_secret_resolution_needs_independent_revocation_evidence(self):
        handoff = self.handoff("secret-scanning")
        self.provider.head = HEAD
        self.provider.rows["secret-scanning"] = [native("secret-scanning", state="resolved")]
        stages = []
        def verifier(binding, stage):
            stages.append(stage)
            return self.provider.evidence(binding, stage) if stage == "receiving" else None
        result = self.verify(handoff, verify_evidence=verifier)
        self.assertFalse(result["completion_verified"])
        self.assertIn("credential_revocation_or_rotation", stages)
        self.assertTrue(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])
        self.provider.rows["secret-scanning"][0]["resolution"] = "pattern_deleted"
        self.assertFalse(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])
        self.provider.rows["secret-scanning"][0].update(resolution="revoked", validity="active")
        self.assertFalse(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])

    def test_malware_fix_still_needs_exposure_assessment(self):
        handoff = self.handoff(classification="malware")
        self.provider.head = HEAD
        self.provider.rows["dependabot"] = [native("dependabot", state="fixed", classification="malware")]
        def verifier(binding, stage):
            return self.provider.evidence(binding, stage) if stage == "receiving" else None
        self.assertFalse(self.verify(handoff, verify_evidence=verifier)["completion_verified"])
        self.assertTrue(self.verify(handoff, verify_evidence=self.provider.evidence)["completion_verified"])

    def test_supplied_boolean_wrong_binding_and_changed_state_do_not_verify(self):
        handoff = self.handoff()
        self.provider.head = HEAD
        self.provider.rows["dependabot"] = [native("dependabot", state="fixed")]
        for callback in (lambda binding, stage: True,
                         lambda binding, stage: {"verified": True},
                         lambda binding, stage: dict(self.provider.evidence(binding, stage), source_sha=BASE)):
            self.assertFalse(self.verify(handoff, verify_evidence=callback)["completion_verified"])
        def race(binding, stage):
            self.provider.rows["dependabot"][0]["state"] = "open"
            return self.provider.evidence(binding, stage)
        self.assertFalse(self.verify(handoff, verify_evidence=race)["completion_verified"])
        broken = copy.deepcopy(handoff)
        broken["number"] = 2
        self.assertFalse(self.verify(broken)["completion_verified"])


class TransportTests(unittest.TestCase):
    def test_provider_status_is_reported_without_diagnostic_text(self):
        for status in (401, 403, 404, 422, 429, 502, 503, 504):
            with self.subTest(status=status):
                result = alerts.reason(TransportError(PRIVATE, status))
                self.assertEqual(result, f"provider_http_{status}")
                self.assertNotIn(PRIVATE, result)
        for error in (RuntimeError(PRIVATE), TransportError(PRIVATE),
                      TransportError(PRIVATE, True), TransportError(PRIVATE, "403")):
            self.assertEqual(alerts.reason(error), "provider_unavailable")

    def test_link_capture_is_additive_and_get_only(self):
        class Response:
            headers = {"Link": '<https://api.github.com/repos/owner/repository/dependabot/alerts?after=100>; rel="next"'}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                return b'[{"number": 1}]'
        class Opener:
            def open(self, *args, **kwargs):
                return Response()
        api = API("fixture-token", opener=Opener())
        self.assertEqual(api.request("GET", ROOT), [{"number": 1}])
        self.assertEqual(api.request("GET", ROOT, include_link=True),
                         ([{"number": 1}], Response.headers["Link"]))
        with self.assertRaises(TransportError):
            api.request("PATCH", ROOT, {}, include_link=True)


if __name__ == "__main__":
    unittest.main()
