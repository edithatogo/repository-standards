"""Native-evidence and single-write contracts for whole-issue closure."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from issue_lifecycle import LifecycleError, assess, claim, digest, issue_digest, transition
from issue_lifecycle_github import (
    bind_candidate, close_issue, conflicting_candidates, observe_issue,
    reconcile_closure, verify_closure,
)
from remediation_ledger import get_issue
from test_issue_lifecycle import NOW, POLICY, proposal
from test_maintenance_completion import Provider, HEAD, MERGE, MAIN, TASK, ROOT

ENABLED = dict(POLICY, closure_enabled=True)


class NativeProvider(Provider):
    def __init__(self):
        super().__init__()
        self.issue.update(title="Receive the fixture fix", labels=[], comments=0,
                          repository_url="https://api.github.com" + ROOT, state_reason=None)
        self.repo = dict(id=POLICY["repository_id"], full_name=POLICY["repository"],
                         private=False, archived=False, disabled=False, default_branch="main")
        self.writes, self.pulls, self.files, self.pull_details = [], [], {}, {}

    def candidate(self, number, files, *, body="Related work"):
        self.files[number] = files
        detail = dict(id=number + 1000, number=number, state="open", body=body,
                      changed_files=len(files), head={"sha": HEAD},
                      base={"sha": MAIN, "ref": "main", "repo": {"id": POLICY["repository_id"]}})
        self.pull_details[number] = detail
        self.pulls.append(detail)
        return detail

    def get(self, path):
        if path == ROOT:
            return copy.deepcopy(self.repo)
        if "/issues/283/comments?" in path:
            return []
        if path == ROOT + "/git/commits/" + HEAD:
            return {"sha": HEAD, "tree": {"sha": "e" * 40}}
        if "/pulls?state=open&" in path:
            start = (int(path.rsplit("page=", 1)[1]) - 1) * 100
            return copy.deepcopy(self.pulls[start:start + 100])
        for number, detail in self.pull_details.items():
            if path == ROOT + f"/pulls/{number}":
                return copy.deepcopy(detail)
        for number, files in self.files.items():
            if path.startswith(ROOT + f"/pulls/{number}/files?per_page=100&page="):
                start = (int(path.rsplit("page=", 1)[1]) - 1) * 100
                return copy.deepcopy(files[start:start + 100])
        return copy.deepcopy(super().get(path))

    def patch(self, path, payload):
        self.writes.append((path, payload))
        self.issue.update(payload, updated_at=NOW)
        return copy.deepcopy(self.issue)

    def declaration(self):
        snapshot = observe_issue(self.get, ENABLED, 283)
        return dict(schema_version=1, repository_id=POLICY["repository_id"],
                    issue_id=snapshot["issue_id"], issue_number=283,
                    issue_digest=issue_digest(snapshot), issue_updated_at=snapshot["updated_at"],
                    coverage="whole_issue", track=proposal()["track"], external_gates=[],
                    criteria=[copy.deepcopy(TASK)])

    def verify(self, declaration, *, closed=False):
        return verify_closure(self.get, ENABLED, MAIN, declaration,
                              ancestor=lambda a, b: self.ancestor,
                              blob=lambda revision, path: self.blobs[revision],
                              closed_readback=closed)


class ClosureTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "ledger.sqlite"
        self.provider = NativeProvider()
        self.declaration = self.provider.declaration()
        p = proposal()
        p.update(owned_paths=["scripts/fixture.py"], acceptance=[
            {"id": TASK["id"], "description": TASK["line"], "kind": "source"}])
        item = assess(observe_issue(self.provider.get, ENABLED, 283), p, ENABLED, HEAD)["work_item"]
        self.record = claim(self.database, item, ENABLED, claimant="integrator", now=NOW)["record"]
        receipt = {"candidate_tree": "e" * 40, "patch_sha256": "f" * 64}
        for state in ("implementing", "reviewing", "awaiting_pr"):
            self.record = transition(self.database, self.record, state, receipt, NOW,
                                     charge=state == "implementing")

    def received(self):
        self.record = transition(self.database, self.record, "awaiting_receiving",
                                 dict(self.record["receipt"], pr=284, head=HEAD), NOW)

    def close(self, *, patch=None, verify_closed=None):
        return close_issue(self.provider.get, patch or self.provider.patch, ENABLED,
                           self.database, self.record,
                           verify=lambda: self.provider.verify(self.declaration),
                           verify_closed=verify_closed or (
                               lambda: self.provider.verify(self.declaration, closed=True)), now=NOW)

    def current(self):
        return get_issue(self.database, repository_id=POLICY["repository_id"], issue_id=123)["record"]

    def test_reviewed_tree_is_bound_to_existing_writer_candidate(self):
        self.provider.pr.update(state="open", merged=False)
        result = bind_candidate(self.provider.get, ENABLED, self.database, self.record, 284, now=NOW)
        self.assertEqual(result["outcome"], "bound")
        self.assertEqual(result["record"]["receipt"]["head"], HEAD)
        self.assertEqual(result["record"]["state"], "awaiting_receiving")
        self.assertFalse(result["write_authorized"])

    def test_wrong_candidate_tree_cannot_bind(self):
        self.provider.pr.update(state="open", merged=False)
        self.record["receipt"]["candidate_tree"] = "d" * 40
        with self.assertRaises(LifecycleError):
            bind_candidate(self.provider.get, ENABLED, self.database, self.record, 284, now=NOW)
        self.assertEqual(self.current()["state"], "awaiting_pr")

    def test_legacy_patch_candidate_cannot_opt_into_received_binding(self):
        with self.assertRaisesRegex(LifecycleError, "invalid_candidate"):
            bind_candidate(self.provider.get, ENABLED, self.database, self.record, 284,
                           now=NOW, allow_merged_native=True)
        self.assertEqual(self.current()["state"], "awaiting_pr")
        self.assertEqual(self.provider.writes, [])

    def test_native_evidence_allows_exact_single_close_and_readback(self):
        self.received()
        result = self.close()
        self.assertEqual(result["outcome"], "closed")
        for field in ("request_attempted", "request_acknowledged", "closure_observed", "completion_verified"):
            self.assertTrue(result[field])
        self.assertFalse(result["atomic_compare_and_swap"])
        self.assertEqual(self.provider.writes, [(ROOT + "/issues/283",
                                              {"state": "closed", "state_reason": "completed"})])
        self.record = self.current()
        self.assertEqual(self.close()["reason"], "readback_reconciliation_required")
        self.assertEqual(len(self.provider.writes), 1)

    def test_closed_verifier_is_required_before_any_write(self):
        self.received()
        with self.assertRaises(TypeError):
            close_issue(self.provider.get, self.provider.patch, ENABLED,
                        self.database, self.record,
                        verify=lambda: self.provider.verify(self.declaration), now=NOW)
        with self.assertRaisesRegex(LifecycleError, "closure_verifier_required"):
            close_issue(self.provider.get, self.provider.patch, ENABLED,
                        self.database, self.record, verify_closed=None,
                        verify=lambda: self.provider.verify(self.declaration), now=NOW)
        self.assertEqual(self.provider.writes, [])
        self.assertEqual(self.current()["state"], "awaiting_receiving")

    def test_receiving_check_failure_during_close_stays_unverified(self):
        self.received()
        def race(path, payload):
            response = self.provider.patch(path, payload)
            self.provider.runs[("push", MERGE)]["workflow_runs"][0]["conclusion"] = "failure"
            return response
        result = self.close(patch=race)
        self.assertTrue(result["request_acknowledged"])
        self.assertTrue(result["closure_observed"])
        self.assertFalse(result["completion_verified"])
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertEqual(self.provider.issue["state"], "closed")
        self.record = self.current()
        self.assertEqual(self.close()["reason"], "readback_reconciliation_required")
        self.assertEqual(len(self.provider.writes), 1)

    def test_new_pending_receiving_attempt_during_close_stays_unverified(self):
        self.received()
        def race(path, payload):
            response = self.provider.patch(path, payload)
            listing = self.provider.runs[("push", MERGE)]
            listing["workflow_runs"].append(dict(listing["workflow_runs"][0], id=44,
                                                run_number=2, status="in_progress", conclusion=None))
            listing["total_count"] = 2
            return response
        result = self.close(patch=race)
        self.assertTrue(result["closure_observed"])
        self.assertFalse(result["completion_verified"])
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertEqual(len(self.provider.writes), 1)

    def test_post_close_report_must_keep_the_original_declaration(self):
        self.received()
        def substituted():
            result = self.provider.verify(self.declaration, closed=True)
            result["declaration_sha256"] = "f" * 64
            return result
        result = self.close(verify_closed=substituted)
        self.assertTrue(result["closure_observed"])
        self.assertFalse(result["completion_verified"])
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertEqual(len(self.provider.writes), 1)

    def test_partial_or_operational_issue_never_closes(self):
        for case in ("extra_checkbox", "external_gate", "missing_criterion", "umbrella"):
            with self.subTest(case=case):
                p = NativeProvider()
                d = p.declaration()
                if case == "extra_checkbox":
                    p.issue["body"] += "- [ ] Qualify unattended runtime.\n"
                    d["issue_digest"] = issue_digest(observe_issue(p.get, ENABLED, 283))
                elif case == "external_gate":
                    d["external_gates"] = ["runtime"]
                elif case == "missing_criterion":
                    d["criteria"] = []
                else:
                    p.issue["labels"] = [{"name": "umbrella"}]
                self.assertEqual(p.verify(d)["outcome"], "held")
                self.assertEqual(p.writes, [])

    def test_failed_skipped_newer_or_wrong_native_checks_hold(self):
        for case in ("failed", "skipped", "newer", "head", "source", "unmerged"):
            with self.subTest(case=case):
                p = NativeProvider()
                d = p.declaration()
                if case == "failed":
                    p.runs[("push", MERGE)]["workflow_runs"][0]["conclusion"] = "failure"
                elif case == "skipped":
                    p.jobs[12]["jobs"][0]["conclusion"] = "skipped"
                elif case == "newer":
                    listing = p.runs[("push", MERGE)]
                    listing["workflow_runs"].append(dict(listing["workflow_runs"][0], id=44,
                                                        run_number=2, conclusion="failure"))
                    listing["total_count"] = 2
                elif case == "head":
                    p.pr["head"]["sha"] = "f" * 40
                elif case == "source":
                    p.blobs[MAIN] = "f" * 40
                else:
                    p.pr["merged"] = False
                self.assertEqual(p.verify(d)["outcome"], "held")

    def test_lost_response_is_persisted_and_never_retried(self):
        self.received()
        def lost(path, payload):
            self.provider.patch(path, payload)
            raise OSError("provider-private-detail")
        result = self.close(patch=lost)
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertNotIn("provider-private-detail", str(result))
        self.record = self.current()
        self.assertEqual(self.close()["reason"], "readback_reconciliation_required")
        self.assertEqual(len(self.provider.writes), 1)
        verified = reconcile_closure(self.provider.get, ENABLED, self.database, self.record,
            verify=lambda: self.provider.verify(self.declaration, closed=True), now=NOW)
        self.assertEqual(verified["outcome"], "closed")
        self.assertTrue(verified["completion_verified"])
        self.assertFalse(verified["request_attempted"])
        self.assertEqual(len(self.provider.writes), 1)

    def test_failed_request_with_open_issue_stays_unknown(self):
        self.received()
        def unavailable(path, payload):
            self.provider.writes.append((path, payload))
            raise OSError("timeout")
        self.close(patch=unavailable)
        self.record = self.current()
        result = reconcile_closure(self.provider.get, ENABLED, self.database, self.record,
            verify=lambda: self.provider.verify(self.declaration, closed=True), now=NOW)
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertEqual(self.provider.issue["state"], "open")
        self.assertEqual(len(self.provider.writes), 1)

    def test_racing_content_edit_is_reported_without_reopen(self):
        self.received()
        def race(path, payload):
            response = self.provider.patch(path, payload)
            self.provider.issue["body"] += "A new unresolved requirement.\n"
            return response
        result = self.close(patch=race)
        self.assertTrue(result["closure_observed"])
        self.assertFalse(result["completion_verified"])
        self.assertEqual(result["outcome"], "closure_unknown")
        self.assertEqual(len(self.provider.writes), 1)
        self.assertEqual(self.provider.issue["state"], "closed")

    def test_wrong_acknowledgement_or_close_reason_is_not_completion(self):
        self.received()
        def wrong(path, payload):
            self.provider.patch(path, payload)
            self.provider.issue["state_reason"] = "not_planned"
            return dict(self.provider.issue, id=999)
        result = self.close(patch=wrong)
        self.assertFalse(result["request_acknowledged"])
        self.assertFalse(result["closure_observed"])
        self.assertFalse(result["completion_verified"])

    def test_changed_issue_or_stale_record_is_refused_before_write(self):
        self.received()
        self.provider.issue["title"] += " changed"
        with self.assertRaises(LifecycleError):
            self.close()
        self.assertEqual(self.provider.writes, [])
        self.record["work_item"]["issue_number"] = 999
        with self.assertRaisesRegex(LifecycleError, "stale_issue_record"):
            self.close()

    def test_existing_or_overlapping_candidate_never_dispatches(self):
        item = self.record["work_item"]
        self.provider.candidate(401, [{"filename": "scripts/fixture.py"}])
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, item), [401])
        self.provider.files[401] = [{"filename": "docs/elsewhere.md"}]
        self.provider.pulls[0]["body"] = "Refs #283"
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, item), [401])
        self.provider.pulls[0]["body"] = "Refs #2830"
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, item), [])

    def test_candidate_file_pagination_finds_overlap_on_later_page(self):
        files = [{"filename": f"docs/other-{index}.md"} for index in range(100)]
        files.append({"filename": "scripts/renamed.py", "previous_filename": "scripts/fixture.py"})
        self.provider.candidate(401, files)
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, self.record["work_item"]), [401])

    def test_candidate_issue_references_are_repository_scoped(self):
        repo = POLICY["repository"]
        cases = (
            ("Refs #283", True),
            (f"Refs {repo}#283", True),
            (f"Refs https://github.com/{repo}/issues/283", True),
            (f"[issue](https://github.com/{repo}/issues/283#issuecomment-42)", True),
            (f"Refs HTTPS://GITHUB.COM/{repo.upper()}/issues/283.", True),
            (f"Refs https://github.com/{repo}/issues/2830", False),
            ("Refs https://github.com/another/repository/issues/283", False),
            ("Refs another/repository#283", False),
            (f"Refs https://example.test/github.com/{repo}/issues/283", False),
        )
        for body, linked in cases:
            with self.subTest(body=body):
                provider = NativeProvider()
                provider.candidate(401, [{"filename": "docs/elsewhere.md"}], body=body)
                conflicts = conflicting_candidates(provider.get, ENABLED, self.record["work_item"])
                self.assertEqual(conflicts, [401] if linked else [])

    def test_candidate_over_api_file_limit_cannot_authorize_dispatch(self):
        files = [{"filename": f"docs/other-{index}.md"} for index in range(3000)]
        files.append({"filename": "scripts/fixture.py"})
        self.provider.candidate(401, files)
        def capped(path):
            if path == ROOT + "/pulls/401/files?per_page=100&page=31":
                return []
            return self.provider.get(path)
        with self.assertRaisesRegex(LifecycleError, "incomplete_candidate_files"):
            conflicting_candidates(capped, ENABLED, self.record["work_item"])

    def test_short_file_inventory_cannot_authorize_dispatch(self):
        files = [{"filename": f"docs/other-{index}.md"} for index in range(100)]
        files.append({"filename": "scripts/fixture.py"})
        self.provider.candidate(401, files)
        def truncated(path):
            if path == ROOT + "/pulls/401/files?per_page=100&page=2":
                return []
            return self.provider.get(path)
        with self.assertRaisesRegex(LifecycleError, "incomplete_candidate_files"):
            conflicting_candidates(truncated, ENABLED, self.record["work_item"])

    def test_candidate_head_base_and_count_must_remain_stable_during_pagination(self):
        files = [{"filename": f"docs/other-{index}.md"} for index in range(101)]
        for changed in ("head", "base", "count", "body"):
            with self.subTest(changed=changed):
                provider = NativeProvider()
                detail = provider.candidate(401, files)
                def moving(path):
                    result = provider.get(path)
                    if path == ROOT + "/pulls/401/files?per_page=100&page=2":
                        if changed in ("head", "base"):
                            detail[changed]["sha"] = "d" * 40
                        elif changed == "count":
                            detail["changed_files"] += 1
                        else:
                            detail["body"] = "Refs #283"
                    return result
                with self.assertRaisesRegex(LifecycleError, "candidate_changed"):
                    conflicting_candidates(moving, ENABLED, self.record["work_item"])


class CycleCandidateBindingTests(unittest.TestCase):
    """Native issue handoffs keep reviewed commit identity through the writer."""

    def setUp(self):
        from issue_lifecycle_cycle import prepare_cycle
        from test_conductor_cycle import CycleTests

        # Prepare a real, committed cycle contract. The receiving provider below
        # independently supplies PR identities; it does not execute a model.
        self.fixture = CycleTests('test_plan_is_read_only_and_selects_first_phase')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.git('remote', 'set-url', 'origin',
                         'https://github.com/' + POLICY['repository'] + '.git')
        self.fixture.config['repository'] = POLICY['repository']
        self.fixture.manifest['repository'] = POLICY['repository']
        (self.fixture.root / 'conductor/work-packages.json').write_text(
            json.dumps(self.fixture.manifest))
        self.fixture.save_config()
        self.fixture.checkpoint()
        self.provider = NativeProvider()
        p = proposal()
        p.update(track='demo', package_id='WP-1', owned_paths=['value.txt'])
        item = assess(observe_issue(self.provider.get, ENABLED, 283), p, ENABLED,
                      self.fixture.git('rev-parse', 'HEAD'))['work_item']
        self.item = prepare_cycle(self.fixture.root, item, ENABLED, self.fixture.config_path)
        self.database = self.fixture.directory / 'issue.sqlite'
        self.provider.pr.update(state='open', merged=False)

    def ready(self, **overrides):
        record = claim(self.database, self.item, ENABLED, claimant='integrator', now=NOW)['record']
        receipt = {'executor': 'conductor_cycle', 'work_item_sha256': digest(self.item),
                   'cycle_binding_sha256': 'f' * 64, 'candidate_head': HEAD,
                   'candidate_tree': 'e' * 40, **overrides}
        for state in ('implementing', 'reviewing', 'awaiting_pr'):
            record = transition(self.database, record, state, receipt, NOW,
                                charge=state == 'implementing')
        return record

    def test_exact_native_commit_and_tree_bind_without_losing_provenance(self):
        record = self.ready()
        result = bind_candidate(self.provider.get, ENABLED, self.database, record, 284, now=NOW)
        self.assertEqual(result['outcome'], 'bound')
        self.assertEqual(result['record']['receipt']['candidate_head'], HEAD)
        self.assertEqual(result['record']['receipt']['cycle_binding_sha256'], 'f' * 64)
        self.assertEqual(result['record']['receipt']['head'], HEAD)

    def test_equal_tree_on_different_commit_cannot_replace_reviewed_head(self):
        record = self.ready(candidate_head='d' * 40)
        with self.assertRaisesRegex(LifecycleError, 'candidate_head_mismatch'):
            bind_candidate(self.provider.get, ENABLED, self.database, record, 284, now=NOW)
        current = get_issue(self.database, repository_id=POLICY['repository_id'], issue_id=123)
        self.assertEqual(current['record']['state'], 'awaiting_pr')

    def test_received_native_candidate_requires_opt_in_and_preserves_provenance(self):
        record = self.ready()
        self.provider.pr.update(state='closed', merged=True, merge_commit_sha=MERGE)
        with self.assertRaisesRegex(LifecycleError, 'invalid_candidate'):
            bind_candidate(self.provider.get, ENABLED, self.database, record, 284, now=NOW)
        result = bind_candidate(self.provider.get, ENABLED, self.database, record, 284,
                                now=NOW, allow_merged_native=True)
        self.assertEqual(result['record']['state'], 'awaiting_receiving')
        self.assertEqual(result['record']['attempts'], 1)
        receipt = result['record']['receipt']
        for key in ('executor', 'work_item_sha256', 'cycle_binding_sha256',
                    'candidate_head', 'candidate_tree'):
            self.assertEqual(receipt[key], record['receipt'][key])
        self.assertEqual(receipt['event'], 'received_candidate_bound')
        self.assertEqual(receipt['observed_merge_sha'], MERGE)
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['close_authorized'])
        self.assertEqual(self.provider.writes, [])

    def test_received_binding_rejects_incomplete_merge_or_foreign_identity(self):
        record = self.ready()
        original = copy.deepcopy(self.provider.pr)
        for case in ('unmerged', 'missing_merge', 'malformed_merge', 'wrong_head_repo',
                     'wrong_base_repo', 'wrong_base'):
            with self.subTest(case=case):
                self.provider.pr = copy.deepcopy(original)
                self.provider.pr.update(state='closed', merged=True, merge_commit_sha=MERGE)
                if case == 'unmerged':
                    self.provider.pr['merged'] = False
                elif case == 'missing_merge':
                    self.provider.pr['merge_commit_sha'] = None
                elif case == 'malformed_merge':
                    self.provider.pr['merge_commit_sha'] = 'not-a-commit'
                elif case == 'wrong_head_repo':
                    self.provider.pr['head']['repo']['id'] += 1
                elif case == 'wrong_base_repo':
                    self.provider.pr['base']['repo']['id'] += 1
                else:
                    self.provider.pr['base']['ref'] = 'another-branch'
                with self.assertRaisesRegex(LifecycleError, 'invalid_candidate'):
                    bind_candidate(self.provider.get, ENABLED, self.database, record, 284,
                                   now=NOW, allow_merged_native=True)
                current = get_issue(self.database, repository_id=POLICY['repository_id'], issue_id=123)
                self.assertEqual(current['record']['state'], 'awaiting_pr')
        self.assertEqual(self.provider.writes, [])

    def test_received_binding_keeps_exact_native_head_and_tree_requirement(self):
        self.provider.pr.update(state='closed', merged=True, merge_commit_sha=MERGE)
        for field, reason in (('candidate_head', 'candidate_head_mismatch'),
                              ('candidate_tree', 'candidate_tree_mismatch')):
            with self.subTest(field=field):
                self.database = self.fixture.directory / (field + '.sqlite')
                record = self.ready(**{field: 'd' * 40})
                with self.assertRaisesRegex(LifecycleError, reason):
                    bind_candidate(self.provider.get, ENABLED, self.database, record, 284,
                                   now=NOW, allow_merged_native=True)
                current = get_issue(self.database, repository_id=POLICY['repository_id'], issue_id=123)
                self.assertEqual(current['record']['state'], 'awaiting_pr')
        self.assertEqual(self.provider.writes, [])

    def test_received_binding_holds_when_candidate_changes_during_readback(self):
        record = self.ready()
        self.provider.pr.update(state='closed', merged=True, merge_commit_sha=MERGE)
        reads = 0

        def changing(path):
            nonlocal reads
            if path == ROOT + '/pulls/284':
                reads += 1
                if reads == 2:
                    self.provider.pr['head']['sha'] = 'd' * 40
            return self.provider.get(path)

        with self.assertRaisesRegex(LifecycleError, 'candidate_changed'):
            bind_candidate(changing, ENABLED, self.database, record, 284,
                           now=NOW, allow_merged_native=True)
        current = get_issue(self.database, repository_id=POLICY['repository_id'], issue_id=123)
        self.assertEqual(current['record']['state'], 'awaiting_pr')
        self.assertEqual(self.provider.writes, [])

    def test_cycle_claim_rejects_patch_or_foreign_work_item_receipt(self):
        for changed in ({'executor': 'patch_worker'}, {'work_item_sha256': 'a' * 64},
                        {'cycle_binding_sha256': None}):
            with self.subTest(changed=changed):
                self.database = self.fixture.directory / ('issue-' + next(iter(changed)) + '.sqlite')
                record = self.ready(**changed)
                with self.assertRaisesRegex(LifecycleError, 'native_cycle_receipt_required'):
                    bind_candidate(self.provider.get, ENABLED, self.database, record, 284, now=NOW)

    def test_plan_only_and_renamed_plan_candidates_conflict(self):
        plan = self.item['execution']['plan_path']
        self.provider.candidate(401, [{'filename': plan}])
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, self.item), [401])
        self.provider.files[401] = [{'filename': 'docs/renamed.md', 'previous_filename': plan}]
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, self.item), [401])
        self.provider.files[401] = [{'filename': 'conductor/tracks/another/plan.md'}]
        self.assertEqual(conflicting_candidates(self.provider.get, ENABLED, self.item), [])


class WorkflowTests(unittest.TestCase):
    def test_observation_reuses_scheduler_and_cannot_execute_or_close(self):
        import yaml
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.load((root / ".github/workflows/estate-merge-conflicts.yml").read_text(),
                             Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"]["schedule"], [{"cron": "41 */6 * * *"}])
        self.assertEqual(workflow["concurrency"]["group"], "${{ inputs.mode == 'ci_diagnosis' && 'ci-diagnosis-preflight' || 'estate-merge-conflict-reconciliation' }}")
        job = workflow["jobs"]["issue-observe"]
        self.assertEqual(job["permissions"], {"contents": "read", "issues": "read"})
        self.assertIn("inputs.mode == 'issue_observe'", job["if"])
        self.assertIn("github.ref == 'refs/heads/main'", job["if"])
        command = job["steps"][2]["run"]
        self.assertIn("issue_lifecycle.py observe", command)
        self.assertNotIn("--include-context", command)
        self.assertNotIn("--database", command)
        self.assertNotIn("secrets.", str(job))
        for name in ("public-estate", "completion", "completion-publish"):
            self.assertIn("inputs.mode != 'issue_observe'", workflow["jobs"][name]["if"])


if __name__ == "__main__":
    unittest.main()
