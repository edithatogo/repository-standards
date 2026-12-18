"""Schedule classification and cadence must not turn missing evidence green."""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import unittest
from datetime import timedelta
from unittest.mock import patch

import estate_evidence as e
import test_estate_evidence as cases

PATH = '.github/workflows/maintenance.yml'
DAILY = "on:\n  schedule:\n    - cron: '0 0 * * *'\njobs: {}\n"
HOURLY = "on:\n  schedule:\n    - cron: '0 * * * *'\njobs: {}\n"
PR_ONLY = 'on: [push, pull_request]\njobs: {}\n'


def source_reply(text=DAILY, **changes):
    raw = text.encode('utf-8')
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()
    value = {'type': 'file', 'path': PATH, 'encoding': 'base64', 'size': len(raw),
             'sha': blob, 'content': base64.b64encode(raw).decode('ascii')}
    value.update(changes)
    return e.Reply(200, value)


def collect(text=DAILY, workflow_state='active', runs=None, source=None, final_sha=cases.SHA):
    replies = cases.CollectorTests().replies(final_sha)
    replies[5] = e.Reply(200, {'total_count': 1, 'workflows': [
        {'id': 20, 'state': workflow_state, 'path': PATH}]})
    replies[9] = source or source_reply(text)
    if isinstance(replies[9].value, dict):
        replies[8].value['tree'][0]['sha'] = replies[9].value['sha']
    if runs is not None:
        replies[10] = e.Reply(200, {'total_count': len(runs), 'workflow_runs': runs})
    if text == PR_ONLY or workflow_state != 'active' or source is not None:
        del replies[10]
    api = cases.FakeAPI(replies)
    row = e.collect_repo(api, cases.repository(), {'exceptions': []}, cases.NOW)
    return row, api


def snapshot_for(row):
    template = cases.PublicationTests().snapshot()
    return e.make_snapshot([row], template['discovery'], template['reconciliation'],
                           cases.NOW, cases.SHA, 123, [])


class SourceClassificationTests(unittest.TestCase):
    def test_pr_only_workflow_is_not_applicable_without_querying_schedule_runs(self):
        row, api = collect(PR_ONLY)
        obs = row['observations']['schedule_history']
        self.assertEqual(obs['state'], 'not_applicable')
        self.assertEqual(obs['details']['observations'][0]['reason'], 'no_schedule_configured')
        self.assertFalse(any('/runs?' in path for path in api.paths))
        self.assertIn('/contents/' + PATH + '?ref=' + cases.SHA, api.paths[9])

    def test_scheduled_without_any_run_is_unknown(self):
        row, _ = collect(runs=[])
        obs = row['observations']['schedule_history']
        self.assertEqual(obs['state'], 'unknown')
        self.assertEqual(obs['details']['observations'][0]['reason'], 'no_schedule_execution_evidence')

    def test_disabled_configured_schedule_is_a_failure_even_with_old_success(self):
        for state in ('disabled_manually', 'disabled_inactivity', 'disabled_fork'):
            with self.subTest(state=state):
                row, api = collect(workflow_state=state)
                obs = row['observations']['schedule_history']
                self.assertEqual(obs['state'], 'fail')
                self.assertEqual(obs['details']['observations'][0]['reason'], 'configured_schedule_disabled')
                self.assertFalse(any('/runs?' in path for path in api.paths))

    def test_missing_unreadable_or_unverified_source_is_unknown(self):
        for reply in (e.Reply(404, None), e.Reply(403, None), source_reply(sha='0' * 40),
                      source_reply(path='.github/workflows/other.yml'), source_reply(type='symlink'),
                      source_reply(content='not base64'), source_reply(size=1)):
            with self.subTest(reply=reply):
                row, _ = collect(source=reply)
                self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_invalid_ambiguous_or_executable_yaml_never_establishes_absence(self):
        invalid = ('', 'on: [', 'on: push\non: pull_request', 'on: [schedule]',
                   'on:\n  schedule: []', 'on:\n  schedule:\n    - cron: nonsense',
                   'on: &trigger push\ncopy: *trigger', 'on: !!python/object/apply:os.system [echo nope]',
                   'on: push\njobs:\n  x: {}\n  x: {}', 'on: push\n---\non: pull_request')
        for text in invalid:
            with self.subTest(text=text):
                row, _ = collect(source=source_reply(text))
                self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_parser_unavailable_does_not_make_all_workflows_nonscheduled(self):
        with patch.dict('sys.modules', {'yaml': None}):
            row, _ = collect(source=source_reply(PR_ONLY))
        self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_source_size_structure_and_event_budgets_remain_unknown(self):
        oversized = 'on: push\n#' + 'x' * e.MAX_WORKFLOW_BYTES
        deep = 'on: push\nx: ' + '[' * 41 + 'x' + ']' * 41
        many = 'on: push\nx:\n' + '  - x\n' * 20_001
        for text in (oversized, deep, many):
            with self.subTest(size=len(text)):
                row, _ = collect(source=source_reply(text))
                self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_partial_workflow_list_cannot_pass_from_one_healthy_schedule(self):
        replies = cases.CollectorTests().replies()
        replies[5].more = True
        replies[5].value['total_count'] = 2
        replies.insert(6, e.Reply(403, None))
        row = e.collect_repo(cases.FakeAPI(replies), cases.repository(), {'exceptions': []}, cases.NOW)
        self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_forged_not_applicable_cannot_replace_missing_source(self):
        row, _ = collect(source=e.Reply(403, None))
        obs = row['observations']['schedule_history']
        obs['state'] = 'not_applicable'
        obs['details']['observations'][0]['state'] = 'not_applicable'
        with self.assertRaises(e.EvidenceError):
            e.validate_snapshot(snapshot_for(row), cases.NOW)

    def test_non_scheduled_workflows_do_not_mask_a_healthy_scheduled_workflow(self):
        scheduled, _ = collect()
        nonscheduled, _ = collect(PR_ONLY)
        items = (scheduled['observations']['schedule_history']['details']['observations'] +
                 nonscheduled['observations']['schedule_history']['details']['observations'])
        obs = e.combine(items, cases.NOW, 'schedule_configuration_and_history', cases.SHA)
        self.assertEqual(obs['state'], 'pass')
        row = scheduled
        row['observations']['schedule_history'] = obs
        e.validate_snapshot(snapshot_for(row), cases.NOW)

    def test_head_change_revokes_schedule_configuration_claim(self):
        row, _ = collect(final_sha=cases.OTHER)
        self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')


class TreeWitnessTests(unittest.TestCase):
    def test_symlink_target_content_cannot_impersonate_a_regular_workflow(self):
        source = source_reply()
        replies = cases.workflow_tree_replies(source.value['sha'])
        replies[2].value['tree'][0]['mode'] = '120000'
        api = cases.FakeAPI(replies + [source])
        with self.assertRaisesRegex(e.EvidenceError, 'workflow_tree_entry_unverified'):
            e.workflow_source(api, '/repos/owner/example', PATH, cases.SHA, {})
        self.assertFalse(any('/contents/' in path for path in api.paths))

    def test_unavailable_truncated_missing_ambiguous_or_mismatched_tree_is_unknown(self):
        source = source_reply()
        base = cases.workflow_tree_replies(source.value['sha'])
        cases_by_reply = [e.Reply(403, None), e.Reply(200, dict(base[0].value, truncated=True)),
                         e.Reply(200, dict(base[0].value, tree=[])),
                         e.Reply(200, dict(base[0].value, tree=base[0].value['tree'] * 2))]
        for first in cases_by_reply:
            with self.subTest(reply=first), self.assertRaises(e.EvidenceError):
                e.workflow_source(cases.FakeAPI([first]), '/repos/owner/example', PATH, cases.SHA, {})
        base[1].value['sha'] = 'f' * 40
        with self.assertRaises(e.EvidenceError):
            e.workflow_source(cases.FakeAPI(base), '/repos/owner/example', PATH, cases.SHA, {})

    def test_content_blob_must_equal_the_exact_tree_entry(self):
        source = source_reply()
        api = cases.FakeAPI(cases.workflow_tree_replies('f' * 40) + [source])
        with self.assertRaisesRegex(e.EvidenceError, 'unverified_workflow_source'):
            e.workflow_source(api, '/repos/owner/example', PATH, cases.SHA, {})

    def test_verified_directory_and_failed_witness_are_cached_per_commit(self):
        source = source_reply()
        other = source_reply(path='.github/workflows/other.yml')
        replies = cases.workflow_tree_replies(source.value['sha'])
        replies[2].value['tree'].append(dict(replies[2].value['tree'][0], path='other.yml'))
        api = cases.FakeAPI(replies + [source, other])
        cache = {}
        e.workflow_source(api, '/repos/owner/example', PATH, cases.SHA, cache)
        e.workflow_source(api, '/repos/owner/example', other.value['path'], cases.SHA, cache)
        self.assertEqual(sum('/git/trees/' in path for path in api.paths), 3)
        denied = cases.FakeAPI([e.Reply(403, None)])
        cache = {}
        for _ in range(2):
            with self.assertRaises(e.EvidenceError):
                e.workflow_source(denied, '/repos/owner/example', PATH, cases.SHA, cache)
        self.assertEqual(len(denied.paths), 1)

    def test_directory_entry_and_commit_budgets_fail_closed(self):
        source = source_reply()
        replies = cases.workflow_tree_replies(source.value['sha'])
        replies[0].value['tree'] *= 10_001
        with self.assertRaises(e.EvidenceError):
            e.workflow_source(cases.FakeAPI(replies), '/repos/owner/example', PATH, cases.SHA, {})
        with self.assertRaisesRegex(e.EvidenceError, 'workflow_source_commit_budget'):
            e.workflow_source(cases.FakeAPI([]), '/repos/owner/example', PATH, cases.SHA,
                              {str(index): {} for index in range(128)})

    def test_file_mode_remains_required_in_semantic_snapshot_validation(self):
        row, _ = collect()
        detail = row['observations']['schedule_history']['details']['observations'][0]['details']
        self.assertEqual(detail['workflow_file_mode'], '100644')
        detail['workflow_file_mode'] = '120000'
        with self.assertRaises(e.EvidenceError):
            e.validate_snapshot(snapshot_for(row), cases.NOW)


class CadenceTests(unittest.TestCase):
    def test_hourly_success_from_six_hours_ago_is_stale_not_eight_day_green(self):
        row, _ = collect(HOURLY)
        obs = row['observations']['schedule_history']
        self.assertEqual(obs['state'], 'stale')
        detail = obs['details']['observations'][0]
        self.assertEqual(detail['reason'], 'schedule_evidence_expired')
        self.assertEqual(detail['details']['fresh_until'], '2026-11-14T02:00:00+00:00')

    def test_delayed_current_run_within_the_documented_allowance_is_fresh(self):
        item = cases.run(created_at='2026-11-14T05:40:00Z', updated_at='2026-11-14T05:45:00Z')
        row, _ = collect(HOURLY, runs=[item])
        detail = row['observations']['schedule_history']['details']['observations'][0]
        self.assertEqual(detail['state'], 'pass')
        self.assertEqual(detail['details']['next_schedule_at'], '2026-11-14T06:00:00+00:00')
        self.assertEqual(detail['details']['fresh_until'], '2026-11-14T07:00:00+00:00')

    def test_rerunning_an_old_scheduled_run_does_not_refresh_cadence(self):
        row, _ = collect(HOURLY, runs=[cases.run(updated_at='2026-11-14T05:59:00Z')])
        self.assertEqual(row['observations']['schedule_history']['state'], 'stale')

    def test_recent_failure_and_queued_run_do_not_pass(self):
        for change, state in (({'conclusion': 'failure'}, 'fail'),
                              ({'status': 'queued', 'conclusion': None}, 'unknown')):
            with self.subTest(change=change):
                row, _ = collect(runs=[cases.run(**change)])
                self.assertEqual(row['observations']['schedule_history']['state'], state)

    def test_clock_and_schedule_limits_fail_closed(self):
        for cron in ('@hourly', '61 * * * *', '0 25 * * *', '0 0 1 * MON', '0 0 30 FEB *'):
            with self.subTest(cron=cron):
                text = "on:\n  schedule:\n    - cron: '" + cron + "'\n"
                row, _ = collect(source=source_reply(text))
                self.assertEqual(row['observations']['schedule_history']['state'], 'unknown')

    def test_named_weekday_ranges_and_steps_have_bounded_actual_deadlines(self):
        next_run = e.next_schedule_at(['17 2 * * MON-FRI'], cases.NOW)
        self.assertEqual(next_run.isoformat(), '2026-11-16T02:17:00+00:00')
        next_run = e.next_schedule_at(['7,37 */2 * * *'], cases.NOW)
        self.assertEqual(next_run.isoformat(), '2026-11-14T06:07:00+00:00')
        next_run = e.next_schedule_at(['0 0 1 DEC *'], cases.NOW)
        self.assertEqual(next_run.isoformat(), '2026-12-01T00:00:00+00:00')

    def test_deadline_is_not_extended_by_fresh_snapshot_or_forged_details(self):
        item = cases.run(created_at='2026-11-14T05:40:00Z', updated_at='2026-11-14T05:45:00Z')
        row, _ = collect(HOURLY, runs=[item])
        snapshot = snapshot_for(row)
        self.assertEqual(snapshot['expires_at'], '2026-11-14T07:00:00+00:00')
        e.validate_snapshot(snapshot, cases.NOW)
        for field in ('expires_at', 'fresh_until'):
            forged = copy.deepcopy(snapshot)
            if field == 'expires_at':
                forged[field] = (cases.NOW + timedelta(hours=12)).isoformat()
            else:
                detail = forged['repositories'][0]['observations']['schedule_history']['details']['observations'][0]
                detail['details'][field] = (cases.NOW + timedelta(hours=12)).isoformat()
            with self.subTest(field=field), self.assertRaises(e.EvidenceError):
                e.validate_snapshot(forged, cases.NOW)
        with self.assertRaises(e.EvidenceError):
            e.validate_snapshot(snapshot, cases.NOW + timedelta(hours=1))

    def test_old_commit_can_prove_schedule_only_with_matching_definition_bytes(self):
        for previous_source, state in ((source_reply(), 'pass'), (source_reply(HOURLY), 'unknown'),
                                       (e.Reply(403, None), 'unknown')):
            with self.subTest(state=state, source=previous_source.status):
                replies = cases.CollectorTests().replies()
                replies[10] = e.Reply(200, {'total_count': 1,
                                         'workflow_runs': [cases.run(head_sha=cases.OTHER)]})
                old_blob = previous_source.value.get('sha', '0' * 40) if isinstance(previous_source.value, dict) else '0' * 40
                replies[11:11] = cases.workflow_tree_replies(old_blob) + [previous_source]
                api = cases.FakeAPI(replies)
                row = e.collect_repo(api, cases.repository(), {'exceptions': []}, cases.NOW)
                self.assertEqual(row['observations']['schedule_history']['state'], state)
                self.assertIn('/contents/' + PATH + '?ref=' + cases.OTHER, api.paths[14])

    def test_weekly_run_keeps_its_cadence_and_monthly_evidence_keeps_hard_age_cap(self):
        weekly = "on:\n  schedule:\n    - cron: '0 0 * * SAT'\n"
        row, _ = collect(weekly)
        details = row['observations']['schedule_history']['details']['observations'][0]['details']
        self.assertEqual(details['fresh_until'], '2026-11-21T01:00:00+00:00')
        monthly = "on:\n  schedule:\n    - cron: '0 0 14 * *'\n"
        row, _ = collect(monthly)
        details = row['observations']['schedule_history']['details']['observations'][0]['details']
        self.assertEqual(details['next_schedule_at'], '2026-12-14T00:00:00+00:00')
        self.assertEqual(details['fresh_until'], '2026-11-22T00:00:00+00:00')

    def test_latest_queued_run_does_not_reuse_an_earlier_success(self):
        result = e.latest_schedule([cases.run(id=9), cases.run(id=10, status='queued', conclusion=None,
                                    created_at='2026-11-14T05:00:00Z')], cases.NOW, 20, 'main', ['0 * * * *'])
        self.assertEqual(result['state'], 'unknown')
        self.assertEqual(result['run_id'], 10)

    def test_exact_expiry_boundary_is_stale_and_cannot_emit_a_zero_lifetime_pass(self):
        result = e.latest_schedule([cases.run()], cases.NOW.replace(hour=2), 20, 'main', ['0 * * * *'])
        self.assertEqual(result['state'], 'stale')

    def test_private_schedule_fields_never_reach_public_projection(self):
        row, _ = collect(HOURLY)
        snapshot = cases.PublicationTests().snapshot()
        snapshot['repositories'] = [row]
        report = json.dumps(e.public_report(snapshot))
        for private in (PATH, 'workflow_blob_sha', 'schedule_crons', 'run_created_at', 'fresh_until'):
            self.assertNotIn(private, report)


if __name__ == '__main__':
    unittest.main()
