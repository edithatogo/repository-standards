"""Synthetic independent-watchdog state transitions, without live provider I/O."""

import copy
import unittest

from merge_conflict_watchdog import assess_health

NOW = '2026-12-06T02:10:00Z'
IDENTITY = dict(repository_id=12, workflow_id=34, revision='a' * 40,
                workflow_sha256='b' * 64, policy_sha256='c' * 64,
                ref='refs/heads/main',
                event='schedule')


def observation(at='2026-12-06T02:08:00Z', **changes):
    row = dict(identity=dict(IDENTITY), observed_at=at, provider='available',
               administrative_state='enabled', trust='valid', permission='allowed',
               watchdog='healthy', run=dict(id=56, attempt=1, status='completed',
                                            conclusion='startup_failure',
                                            updated_at='2026-12-06T02:06:00Z',
                                            jobs=0),
               heartbeat=None)
    row.update(changes)
    return row


class WatchdogTests(unittest.TestCase):
    def assess(self, rows, **changes):
        args = dict(expected=IDENTITY, observations=rows, now=NOW, scope='synthetic')
        args.update(changes)
        report = assess_health(**args)
        for field in ('evidence_authenticated', 'runtime_qualified', 'execute_authorized',
                      'inference_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(report[field], False)
        if report['health'] is not None:
            self.assertEqual(set(report['health']), {'revision', 'status', 'observed_at'})
        return report

    def failure_pair(self):
        return [observation(), observation('2026-12-06T02:09:30Z')]

    def test_confirmed_startup_failure_projects_exact_health(self):
        report = self.assess(self.failure_pair())
        self.assertEqual(report['state'], 'failed')
        self.assertEqual(report['health'], dict(revision=IDENTITY['revision'],
                                               status='failed',
                                               observed_at='2026-12-06T02:09:30Z'))
        self.assertTrue(report['fixture_fallback_candidate'])

    def test_single_or_duplicate_observation_not_confirmed(self):
        for rows in ([observation()], [observation(), observation()],
                     [observation(), observation('2026-12-06T02:08:30Z')]):
            with self.subTest(rows=rows):
                report = self.assess(rows)
                self.assertIsNone(report['health'])
                self.assertFalse(report['fixture_fallback_candidate'])

    def test_exact_run_and_attempt_not_interchangeable(self):
        rows = self.failure_pair()
        for field, value in (('id', 57), ('attempt', 2), ('updated_at', '2026-12-06T02:07:00Z')):
            with self.subTest(field=field):
                changed = copy.deepcopy(rows)
                changed[1]['run'][field] = value
                self.assertIsNone(self.assess(changed)['health'])

    def test_newer_pending_run_or_generic_failure_holds(self):
        for status, conclusion, jobs in (('queued', None, 0), ('in_progress', None, 1),
                                         ('completed', 'failure', 1),
                                         ('completed', 'cancelled', 0),
                                         ('completed', 'startup_failure', 1)):
            with self.subTest(status=status, conclusion=conclusion, jobs=jobs):
                rows = self.failure_pair()
                for row in rows:
                    row['run'].update(status=status, conclusion=conclusion, jobs=jobs)
                self.assertIsNone(self.assess(rows)['health'])

    def test_disabled_revoked_provider_and_watchdog_hold(self):
        for field, value in (('administrative_state', 'disabled'),
                             ('trust', 'revoked'), ('trust', 'unknown'),
                             ('permission', 'denied'), ('provider', 'unavailable'),
                             ('watchdog', 'failed'), ('watchdog', 'unknown')):
            with self.subTest(field=field, value=value):
                rows = self.failure_pair()
                rows[1][field] = value
                self.assertIsNone(self.assess(rows)['health'])

    def test_identity_drift_and_event_substitution_hold(self):
        for field, value in (('revision', 'd' * 40), ('workflow_sha256', 'd' * 64),
                             ('policy_sha256', 'd' * 64), ('event', 'push'),
                             ('repository_id', 99), ('workflow_id', 99), ('ref', 'refs/heads/other')):
            with self.subTest(field=field):
                rows = self.failure_pair()
                rows[1]['identity'][field] = value
                self.assertIsNone(self.assess(rows)['health'])

    def test_stale_future_out_of_order_or_malformed_observations_hold(self):
        for rows in ([observation('2026-12-06T01:59:00Z'), observation()],
                     [observation(), observation('2026-12-06T02:10:01Z')],
                     list(reversed(self.failure_pair())),
                     [observation(), observation('2026-12-06T02:09:30Z', run=None)]):
            with self.subTest(rows=rows):
                self.assertIsNone(self.assess(rows)['health'])
        self.assertIsNone(self.assess(self.failure_pair(), scope='live')['health'])

    def test_healthy_requires_exact_success_and_fresh_heartbeat(self):
        row = observation()
        row['run'].update(conclusion='success', jobs=1)
        row['heartbeat'] = dict(identity=dict(IDENTITY), run_id=56, attempt=1,
                                verified_at='2026-12-06T02:07:00Z', result='passed')
        report = self.assess([row])
        self.assertEqual(report['state'], 'healthy')
        self.assertEqual(report['health']['status'], 'healthy')
        self.assertFalse(report['fixture_fallback_candidate'])
        for change in ({'run_id': 57}, {'attempt': 2}, {'result': 'unknown'},
                       {'verified_at': '2026-12-06T01:59:00Z'},
                       {'verified_at': '2026-12-06T02:09:00Z'}):
            with self.subTest(change=change):
                changed = copy.deepcopy(row)
                changed['heartbeat'].update(change)
                self.assertIsNone(self.assess([changed])['health'])
        row['heartbeat'] = None
        self.assertIsNone(self.assess([row])['health'])

    def test_fresh_contradictory_success_heartbeat_does_not_confirm_failure(self):
        rows = self.failure_pair()
        rows[1]['heartbeat'] = dict(identity=dict(IDENTITY), run_id=56, attempt=1,
                                   verified_at='2026-12-06T02:07:00Z', result='passed')
        self.assertIsNone(self.assess(rows)['health'])

    def test_observation_budget_and_unknown_fields_refused(self):
        self.assertIsNone(self.assess([observation()] * 3)['health'])
        row = observation()
        row['override'] = True
        self.assertIsNone(self.assess([row])['health'])

    def test_overdue_pending_and_old_run_are_stale_not_failover(self):
        row = observation()
        row['run'].update(updated_at='2026-12-06T01:59:00Z', status='queued',
                          conclusion=None)
        report = self.assess([row])
        self.assertEqual(report['state'], 'stale')
        self.assertIsNone(report['health'])

    def test_observed_states_remain_distinct(self):
        for row, expected in ((observation(administrative_state='disabled'), 'disabled'),
                              (observation(trust='revoked'), 'revoked'),
                              (observation(provider='unavailable'), 'indeterminate')):
            with self.subTest(expected=expected):
                self.assertEqual(self.assess([row])['state'], expected)
        row = observation()
        row['run'].update(status='queued', conclusion=None)
        self.assertEqual(self.assess([row])['state'], 'pending')

    def test_watchdog_projection_reuses_existing_package_verifier(self):
        # Exercise only the existing synthetic verifier, not a dispatcher.
        from test_merge_conflict_recovery import RecoveryPackageTests
        fixture = RecoveryPackageTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.health['observed_at'] = NOW
        expected = dict(IDENTITY, revision=fixture.catalogue['current']['revision'])
        rows = self.failure_pair()
        for row in rows:
            row['identity'] = dict(expected)
        health = self.assess(rows, expected=expected)['health']
        result = fixture.verify(health=health, now=NOW)
        self.assertEqual(result['disposition'], 'verified_fixture_fallback', result)
        self.assertIs(result['execute_authorized'], False)
        self.assertIs(result['write_authorized'], False)
        rows[-1]['administrative_state'] = 'disabled'
        self.assertIsNone(self.assess(rows, expected=expected)['health'])
