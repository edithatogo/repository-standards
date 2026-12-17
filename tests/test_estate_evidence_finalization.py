"""Collection can age evidence, but cannot repair or renew an invalid claim."""
from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import estate_evidence as e
import test_estate_evidence as cases
import test_estate_evidence_schedule as schedules

START = cases.NOW
DEADLINE = START + timedelta(hours=1)
FINISH = DEADLINE + timedelta(seconds=1)
RECENT_RUN = cases.run(created_at='2026-11-14T05:40:00Z', updated_at='2026-11-14T05:45:00Z')


def scheduled_snapshot(other_state=None):
    row, _ = schedules.collect(schedules.HOURLY, runs=[RECENT_RUN])
    if other_state:
        obs = row['observations']['schedule_history']
        items = obs['details']['observations'] + [
            e.observation(other_state, 'observed', START, 'unavailable_or_failed_workflow')]
        row['observations']['schedule_history'] = e.combine(items, START, obs['reason'], cases.SHA)
    return schedules.snapshot_for(row)


def ci_snapshot(other_state=None):
    row, _ = schedules.collect(schedules.PR_ONLY)
    item = e.run_observation(cases.run(updated_at=(DEADLINE - e.RUN_TTL).isoformat()), START, cases.SHA)
    items = [item]
    if other_state:
        items.append(e.observation(other_state, 'observed', START, 'missing_or_failed_check', cases.SHA))
    row['observations']['current_ci'] = e.combine(items, START, 'observed_checks_only_not_enforcement', cases.SHA)
    return schedules.snapshot_for(row)


def exception_snapshot(invalid=False):
    snapshot = cases.PublicationTests().snapshot()
    row = snapshot['repositories'][0]
    entries = [{'control': 'ci', 'review_after': '2026-11-14'}]
    if invalid:
        entries.append({'control': 'ci', 'review_after': 'invalid'})
    row['observations']['exceptions'] = e.exception_observation(entries, START)
    return e.make_snapshot([row], snapshot['discovery'], snapshot['reconciliation'], START, cases.SHA, 123, [])


class CollectionFinalizationTests(unittest.TestCase):
    def test_schedule_expiry_during_collection_downgrades_only_elapsed_success(self):
        for finish, state in ((DEADLINE - timedelta(microseconds=1), 'pass'),
                              (DEADLINE, 'stale'), (FINISH, 'stale')):
            with self.subTest(finish=finish):
                original = scheduled_snapshot()
                before = copy.deepcopy(original)
                result = e.finalize_snapshot(original, START, finish)
                self.assertEqual(original, before)
                old = before['repositories'][0]['observations']['schedule_history']
                current = result['repositories'][0]['observations']['schedule_history']
                self.assertEqual(current['state'], state)
                self.assertEqual(current['observed_at'], old['observed_at'])
                leaf = current['details']['observations'][0]
                old_leaf = old['details']['observations'][0]
                for key in ('observed_at', 'evidence_at', 'source_sha', 'run_id', 'details'):
                    self.assertEqual(leaf[key], old_leaf[key])
                self.assertEqual(leaf['state'], state)
                self.assertEqual(result['generated_at'], before['generated_at'])
                expected_expiry = DEADLINE if state == 'pass' else START + e.EVIDENCE_TTL
                self.assertEqual(e.stamp(result['expires_at']), expected_expiry)
                e.validate_snapshot(result, finish)

    def test_elapsed_positive_children_do_not_promote_fail_or_unknown_composites(self):
        for state in ('fail', 'unknown'):
            with self.subTest(state=state):
                original = scheduled_snapshot(state)
                result = e.finalize_snapshot(original, START, FINISH)
                obs = result['repositories'][0]['observations']['schedule_history']
                self.assertEqual(obs['state'], state)
                self.assertEqual(obs['details']['observations'][0]['state'], 'stale')
                self.assertEqual(obs['details']['observations'][1],
                                 original['repositories'][0]['observations']['schedule_history']['details']['observations'][1])
                self.assertEqual(e.stamp(result['expires_at']), START + e.EVIDENCE_TTL)

    def test_invalid_schedule_claim_cannot_be_laundered_by_later_expiry(self):
        mutations = [
            ('fresh_until', (START + timedelta(minutes=30)).isoformat()),
            ('fresh_until', 'not-a-time'),
            ('next_schedule_at', (START + timedelta(minutes=1)).isoformat()),
            ('schedule_grace_seconds', 1),
            ('configuration_sha', cases.OTHER),
            ('run_workflow_blob_sha', 'f' * 40),
            ('schedule_crons', ['invalid']),
            ('run_created_at', '2099-01-01T00:00:00+00:00'),
            ('run_created_at', '9999-12-31T00:00:00+00:00'),
        ]
        for composite in (None, 'unknown', 'fail'):
            for key, value in mutations:
                with self.subTest(composite=composite, field=key):
                    snapshot = scheduled_snapshot(composite)
                    leaf = snapshot['repositories'][0]['observations']['schedule_history']['details']['observations'][0]
                    leaf['details'][key] = value
                    before = copy.deepcopy(snapshot)
                    with self.assertRaises(e.EvidenceError):
                        e.finalize_snapshot(snapshot, START, FINISH)
                    self.assertEqual(snapshot, before)

    def test_aging_cannot_replace_a_malformed_original_reason_with_a_valid_one(self):
        for reason in (None, 42, 'x' * 101):
            scheduled = scheduled_snapshot('unknown')
            scheduled['repositories'][0]['observations']['schedule_history']['details']['observations'][0]['reason'] = reason
            exception = exception_snapshot()
            exception['repositories'][0]['observations']['exceptions']['reason'] = reason
            for snapshot in (scheduled, exception):
                with self.subTest(reason=reason), self.assertRaises(e.EvidenceError):
                    e.finalize_snapshot(snapshot, START, datetime(2026, 11, 15, tzinfo=UTC))

    def test_missing_original_schedule_deadline_proof_cannot_be_aged_away(self):
        for field in ('fresh_until', 'next_schedule_at', 'run_created_at', 'schedule_crons'):
            snapshot = scheduled_snapshot('unknown')
            del snapshot['repositories'][0]['observations']['schedule_history']['details']['observations'][0]['details'][field]
            with self.subTest(field=field), self.assertRaises(e.EvidenceError):
                e.finalize_snapshot(snapshot, START, FINISH)

    def test_future_or_invalid_execution_under_negative_composite_is_rejected_at_start(self):
        for factory, control in ((scheduled_snapshot, 'schedule_history'), (ci_snapshot, 'current_ci')):
            for field, value in (('evidence_at', (START + timedelta(minutes=10)).isoformat()),
                                 ('observed_at', (START + timedelta(minutes=10)).isoformat()),
                                 ('run_id', 0), ('evidence_at', 'invalid')):
                with self.subTest(control=control, field=field):
                    snapshot = factory('unknown')
                    leaf = snapshot['repositories'][0]['observations'][control]['details']['observations'][0]
                    leaf[field] = value
                    with self.assertRaises(e.EvidenceError):
                        e.finalize_snapshot(snapshot, START, FINISH)

    def test_current_ci_pass_keeps_original_eight_day_inclusive_boundary(self):
        for finish, state in ((DEADLINE, 'pass'), (FINISH, 'stale')):
            with self.subTest(finish=finish):
                original = ci_snapshot()
                result = e.finalize_snapshot(original, START, finish)
                obs = result['repositories'][0]['observations']['current_ci']
                self.assertEqual(obs['state'], state)
                leaf = obs['details']['observations'][0]
                self.assertEqual(leaf['state'], state)
                self.assertEqual(leaf['evidence_at'],
                                 original['repositories'][0]['observations']['current_ci']['details']['observations'][0]['evidence_at'])
                self.assertEqual(e.stamp(result['expires_at']), DEADLINE if state == 'pass' else START + e.EVIDENCE_TTL)
                e.validate_snapshot(result, finish)

    def test_current_ci_evidence_caps_the_original_envelope(self):
        for composite in (None, 'unknown', 'fail'):
            with self.subTest(composite=composite):
                self.assertEqual(e.stamp(ci_snapshot(composite)['expires_at']), DEADLINE)

    def test_wrong_commit_current_ci_child_does_not_become_accepted_stale(self):
        snapshot = ci_snapshot('fail')
        leaf = snapshot['repositories'][0]['observations']['current_ci']['details']['observations'][0]
        leaf['source_sha'] = cases.OTHER
        with self.assertRaises(e.EvidenceError):
            e.finalize_snapshot(snapshot, START, FINISH)

    def test_already_expired_positive_child_is_rejected_at_collection_start(self):
        scheduled = scheduled_snapshot('unknown')
        leaf = scheduled['repositories'][0]['observations']['schedule_history']['details']['observations'][0]
        leaf['evidence_at'] = '2026-11-14T04:45:00+00:00'
        leaf['details'].update(run_created_at='2026-11-14T04:40:00+00:00',
                               next_schedule_at='2026-11-14T05:00:00+00:00',
                               fresh_until=START.isoformat())
        current = ci_snapshot('fail')
        current['repositories'][0]['observations']['current_ci']['details']['observations'][0]['evidence_at'] = (
            START - e.RUN_TTL - timedelta(seconds=1)).isoformat()
        for snapshot in (scheduled, current):
            with self.subTest(control=snapshot['repositories'][0]['observations']), self.assertRaises(e.EvidenceError):
                e.finalize_snapshot(snapshot, START, FINISH)

    def test_exact_eight_day_initial_run_does_not_gain_an_artificial_lifetime(self):
        row, _ = schedules.collect(schedules.PR_ONLY)
        leaf = e.run_observation(cases.run(updated_at=(START - e.RUN_TTL).isoformat()), START, cases.SHA)
        self.assertEqual(leaf['state'], 'pass')
        row['observations']['current_ci'] = e.combine([leaf], START, 'observed_checks_only_not_enforcement', cases.SHA)
        snapshot = schedules.snapshot_for(row)
        self.assertEqual(e.stamp(snapshot['expires_at']), START)
        with self.assertRaises(e.EvidenceError):
            e.finalize_snapshot(snapshot, START, START + timedelta(microseconds=1))

    def test_midnight_exception_expiry_retains_original_counts_and_deadline(self):
        midnight = datetime(2026, 11, 15, tzinfo=UTC)
        for invalid, state in ((False, 'stale'), (True, 'fail')):
            with self.subTest(invalid=invalid):
                original = exception_snapshot(invalid)
                result = e.finalize_snapshot(original, START, midnight)
                obs = result['repositories'][0]['observations']['exceptions']
                old = original['repositories'][0]['observations']['exceptions']
                self.assertEqual(obs['state'], state)
                self.assertEqual(obs['details'], old['details'])
                self.assertEqual(obs['observed_at'], old['observed_at'])
                self.assertEqual(obs['details']['active'], 1)
                self.assertEqual(obs['details']['expired'], 0)
                self.assertEqual(e.stamp(result['expires_at']), START + e.EVIDENCE_TTL)
                e.validate_snapshot(result, midnight)

    def test_expired_exception_pass_is_rejected_even_without_finalization(self):
        with self.assertRaises(e.EvidenceError):
            e.validate_snapshot(exception_snapshot(), datetime(2026, 11, 15, tzinfo=UTC))

    def test_unexpired_exception_still_bounds_a_negative_observation(self):
        original = exception_snapshot(invalid=True)
        result = e.finalize_snapshot(original, START, FINISH)
        self.assertEqual(result, original)

    def test_residual_envelope_keeps_the_next_surviving_original_deadline(self):
        snapshot = scheduled_snapshot()
        row = copy.deepcopy(snapshot['repositories'][0])
        row['repository']['id'] = 2
        row['repository']['full_name'] = 'owner/second'
        row['observations']['schedule_history']['details']['observations'][0] = e.latest_schedule(
            [cases.run(created_at='2026-11-14T06:00:00Z', updated_at='2026-11-14T06:00:00Z')],
            START, 20, 'main', ['0 * * * *'])
        leaf = row['observations']['schedule_history']['details']['observations'][0]
        original_proof = snapshot['repositories'][0]['observations']['schedule_history']['details']['observations'][0]['details']
        leaf['details'].update({k: v for k, v in original_proof.items()
                                if k not in {'run_created_at', 'next_schedule_at', 'fresh_until', 'status', 'conclusion'}})
        snapshot['repositories'].append(row)
        snapshot['reconciliation']['counts']['unregistered'] = 2
        result = e.finalize_snapshot(snapshot, START, FINISH)
        self.assertEqual(e.stamp(result['expires_at']), START + timedelta(hours=2))
        self.assertEqual([r['observations']['schedule_history']['state'] for r in result['repositories']], ['stale', 'pass'])

    def test_already_unknown_or_stale_observations_are_not_upgraded(self):
        row, _ = schedules.collect(schedules.HOURLY)
        snapshot = schedules.snapshot_for(row)
        self.assertEqual(e.finalize_snapshot(snapshot, START, FINISH), snapshot)

    def test_generation_and_clock_limits_cannot_be_renewed(self):
        original = scheduled_snapshot()
        for started, finished in ((START, START - timedelta(seconds=1)),
                                  (START + timedelta(seconds=1), FINISH),
                                  (START, START + e.EVIDENCE_TTL + timedelta(seconds=1)),
                                  (START.replace(tzinfo=None), FINISH)):
            with self.subTest(started=started, finished=finished), self.assertRaises(e.EvidenceError):
                e.finalize_snapshot(original, started, finished)

    def test_original_expired_or_zero_lifetime_envelope_cannot_be_repaired(self):
        for expiry in (START - timedelta(seconds=1), START):
            original = scheduled_snapshot()
            original['expires_at'] = expiry.isoformat()
            before = copy.deepcopy(original)
            with self.subTest(expiry=expiry), self.assertRaises(e.EvidenceError):
                e.finalize_snapshot(original, START, FINISH)
            self.assertEqual(original, before)

    def test_repeated_finalization_cannot_renew_the_original_clock(self):
        result = e.finalize_snapshot(scheduled_snapshot(), START, FINISH)
        for finish in (FINISH, FINISH + timedelta(hours=1)):
            with self.subTest(finish=finish):
                self.assertEqual(e.finalize_snapshot(result, START, finish), result)
        original = exception_snapshot()
        midnight = datetime(2026, 11, 15, tzinfo=UTC)
        result = e.finalize_snapshot(original, START, midnight)
        before = copy.deepcopy(result)
        # A finalized artifact cannot masquerade as the original collection:
        # its original future exception bound must still validate at START.
        with self.assertRaises(e.EvidenceError):
            e.finalize_snapshot(result, START, midnight + timedelta(minutes=1))
        self.assertEqual(result, before)

    def test_output_validation_still_refuses_expiry_after_finalization(self):
        result = e.finalize_snapshot(scheduled_snapshot(), START, DEADLINE - timedelta(seconds=1))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(e.EvidenceError):
                e.write_outputs(result, root / 'private.json', root / 'public', FINISH)
            self.assertFalse((root / 'private.json').exists())
            self.assertFalse((root / 'public').exists())

    def test_main_finalizes_collection_without_network_or_new_observation_time(self):
        replies = cases.CollectorTests().replies()
        replies[9] = schedules.source_reply(schedules.HOURLY)
        replies[8].value['tree'][0]['sha'] = replies[9].value['sha']
        replies[10] = e.Reply(200, {'total_count': 1, 'workflow_runs': [RECENT_RUN]})
        inventory = {'repositories': [cases.repository()], 'source': 'authenticated_owned',
                     'complete': True, 'problems': [], 'unobservable_owned_total': None}

        class CollectionClock(datetime):
            calls = 0

            @classmethod
            def now(cls, tz=None):
                cls.calls += 1
                return START if cls.calls == 1 else FINISH

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            registry = root / 'registry.json'
            registry.write_text(json.dumps({'repositories': [
                {'repository': 'owner/example', 'repository_id': 1, 'exceptions': []}]}))
            with (patch.object(e, 'API', return_value=cases.FakeAPI(replies)),
                  patch.object(e, 'discover', return_value=inventory),
                  patch.object(e, 'baselines', return_value=[]),
                  patch.object(e, 'datetime', CollectionClock),
                  patch.dict(e.os.environ, {'ESTATE_AUDIT_TOKEN': 'synthetic-fixture', 'GH_TOKEN': '', 'GITHUB_TOKEN': ''}),
                  patch('sys.stdout', new_callable=io.StringIO)):
                code = e.main(['--owner', 'owner', '--registry', str(registry), '--private-output', str(root / 'private.json'),
                               '--public-dir', str(root / 'public'), '--source-sha', cases.SHA, '--run-id', '123'])
            self.assertEqual(code, 0)
            report = json.loads((root / 'public/estate-evidence.json').read_text())
            self.assertEqual(report['controls']['schedule_history']['stale'], 1)
            self.assertEqual(e.stamp(report['generated_at']), START)
            self.assertEqual(e.stamp(report['expires_at']), START + e.EVIDENCE_TTL)
            self.assertNotIn('owner/example', json.dumps(report))


if __name__ == '__main__':
    unittest.main()
