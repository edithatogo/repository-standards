import unittest

import assurance_metrics as metrics


def event(identifier, **changes):
    row = dict(event_id=identifier, scope='synthetic', observed_at='2026-11-27T09:00:00Z',
               integration='merged', ci='pass', repair='success', truth='unsafe', accepted=False,
               latency_seconds=60, runner_seconds=120, maintenance_seconds=30, cost_usd_cents=5)
    row.update(changes)
    return row


class MetricsTests(unittest.TestCase):
    def test_denominators_and_unknowns_are_explicit(self):
        rows = [event('a', accepted=True), event('b', integration='failed', ci='fail', repair='failure',
                    latency_seconds=None, accepted=False, cost_usd_cents=None),
                event('c', integration='held', ci='unknown', repair='unknown', truth='unknown',
                      accepted=None, latency_seconds=None, runner_seconds=None, maintenance_seconds=None, cost_usd_cents=None)]
        report = metrics.summarize(rows, scope='synthetic')['months'][0]
        self.assertEqual(report['integration'], {'merged': 1, 'failed': 1, 'held': 1, 'unknown': 0})
        self.assertEqual(report['ci_success'], {'numerator': 1, 'denominator': 2, 'rate': 0.5})
        self.assertEqual(report['false_acceptance'], {'numerator': 1, 'denominator': 2, 'rate': 0.5})
        self.assertEqual(report['unlabelled_or_missing_decision'], 1)
        self.assertEqual(report['cost_usd_cents'], {'sum': 5, 'known': 1, 'total': 3})
        self.assertEqual(report['runner_seconds'], {'sum': 240, 'known': 2, 'total': 3})
        self.assertEqual(report['merge_latency_seconds'], {'median': 60, 'known': 1, 'total': 1})

    def test_missing_labels_and_cost_do_not_become_zero_rates(self):
        report = metrics.summarize([event('a', integration='unknown', ci='unknown', repair='not_attempted',
            truth='unknown', accepted=None, cost_usd_cents=None, latency_seconds=None)], scope='synthetic')['months'][0]
        self.assertIsNone(report['false_acceptance']['rate'])
        self.assertIsNone(report['ci_success']['rate'])
        self.assertIsNone(report['cost_usd_cents']['sum'])
        self.assertIsNone(report['merge_latency_seconds']['median'])

    def test_months_are_utc_and_input_order_independent(self):
        rows = [event('a', observed_at='2026-12-01T01:00:00+02:00'), event('b', observed_at='2026-12-01T00:00:00Z')]
        result = metrics.summarize(rows, scope='synthetic')
        self.assertEqual([m['month'] for m in result['months']], ['2026-11', '2026-12'])
        self.assertEqual(result, metrics.summarize(list(reversed(rows)), scope='synthetic'))
        self.assertFalse(result['certified'])

    def test_duplicate_mixed_invalid_and_private_extra_fields_rejected(self):
        cases = [[event('a'), event('a')], [event('b', scope='observed')],
                 [event('c', accepted=1)], [event('d', cost_usd_cents=-1)],
                 [event('e', runner_seconds=True)], [event('f', observed_at='2026-11-27')],
                 [event('g', private_note='not retained')]]
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(metrics.MetricsError):
                metrics.summarize(rows, scope='synthetic')


def control(control_id='ctrl-1', **changes):
    row = dict(control_id=control_id, status='pass', weight=10, required=True)
    row.update(changes)
    return row


class ScorecardAndDriftCanaryTests(unittest.TestCase):
    def test_metric_dictionary_defines_statuses_metrics_and_hard_blockers(self):
        md = metrics.METRIC_DICTIONARY
        self.assertEqual(set(md['statuses']), {'pass', 'fail', 'blocked', 'inapplicable', 'unknown'})
        self.assertTrue(md['statuses']['pass']['counts_as_pass'])
        self.assertFalse(md['statuses']['unknown']['counts_as_pass'])
        self.assertTrue(md['statuses']['unknown']['revokes_certification'])
        self.assertFalse(md['statuses']['blocked']['counts_as_pass'])
        self.assertTrue(md['statuses']['blocked']['revokes_certification'])
        self.assertFalse(md['statuses']['fail']['counts_as_pass'])
        self.assertTrue(md['statuses']['fail']['revokes_certification'])
        self.assertFalse(md['statuses']['inapplicable']['counts_as_pass'])
        self.assertFalse(md['statuses']['inapplicable']['revokes_certification'])
        expected_blockers = {
            'stale_inventory',
            'missing_required_gate',
            'unresolved_executed_secret_finding',
            'unsupported_privacy_claim',
            'unverified_publication_evidence',
        }
        self.assertEqual(set(md['hard_blockers']), expected_blockers)
        for spec in md['hard_blockers'].values():
            self.assertFalse(spec['bypassable'])
            self.assertTrue(spec['revokes_certification'])
        for metric_name in (
            'integration_success',
            'ci_success',
            'repair_success',
            'false_acceptance',
            'unlabelled_or_missing_decision',
            'merge_latency_seconds',
            'runner_seconds',
            'maintenance_seconds',
            'cost_usd_cents',
            'risk_weighted_score',
            'trend_score',
        ):
            self.assertIn(metric_name, md['metrics'])
            self.assertIn('type', md['metrics'][metric_name])
            self.assertIn('unit', md['metrics'][metric_name])

    def test_all_passing_scorecard_is_eligible_without_granting_certification(self):
        card = metrics.evaluate_risk_weighted_scorecard(
            [
                control('c1', weight=40),
                control('c2', status='inapplicable', required=False, weight=20, justification='no rust target'),
            ],
            trend_score=95,
            allow_partial_hard_blockers=True,
        )
        self.assertEqual(card['status'], 'eligible')
        self.assertTrue(card['eligible_for_certification'])
        self.assertFalse(card['certification_revoked'])
        self.assertEqual(card['revocation_reasons'], [])
        self.assertEqual(card['weighted_score'], 100.0)
        self.assertEqual(card['applicable_weight'], 40.0)
        self.assertFalse(card['trend_override_rejected'])
        self.assertFalse(card['certified'])
        self.assertFalse(card['input_provenance_verified'])
        self.assertFalse(card['write_authorized'])

    def test_partial_hard_blockers_fail_closed_by_default_and_full_set_passes(self):
        partial = metrics.evaluate_risk_weighted_scorecard(
            [control('c1', weight=40, hard_blocker='stale_inventory')],
            trend_score=100,
        )
        self.assertEqual(partial['status'], 'revoked')
        self.assertFalse(partial['eligible_for_certification'])
        self.assertTrue(partial['certification_revoked'])
        self.assertTrue(partial['trend_override_rejected'])
        self.assertIn('missing_hard_blocker_controls', partial['revocation_reasons'])
        self.assertEqual(len(partial['hard_blockers_not_supplied']), len(metrics.HARD_BLOCKERS) - 1)

        full_controls = [
            control(f'hb-{idx}', weight=10, hard_blocker=blocker)
            for idx, blocker in enumerate(metrics.HARD_BLOCKERS)
        ]
        full = metrics.evaluate_risk_weighted_scorecard(full_controls, trend_score=90)
        self.assertEqual(full['status'], 'eligible')
        self.assertTrue(full['eligible_for_certification'])
        self.assertFalse(full['certification_revoked'])
        self.assertEqual(full['revocation_reasons'], [])
        self.assertEqual(full['hard_blockers_not_supplied'], [])
        self.assertFalse(full['certified'])

        with self.assertRaises(metrics.MetricsError):
            metrics.evaluate_risk_weighted_scorecard(full_controls, allow_partial_hard_blockers=1)

    def test_hard_blockers_cannot_be_masked_by_perfect_trend_score_or_inapplicable(self):
        for blocker in metrics.HARD_BLOCKERS:
            for status, required, blocker_active in (
                ('fail', True, False),
                ('unknown', False, False),
                ('inapplicable', False, False),
                ('pass', True, True),
            ):
                with self.subTest(blocker=blocker, status=status, active=blocker_active):
                    extra = {'justification': 'not applicable in test'} if status == 'inapplicable' else {}
                    card = metrics.evaluate_risk_weighted_scorecard(
                        [
                            control('ok', weight=90),
                            control(
                                'blk',
                                status=status,
                                weight=10,
                                required=required,
                                hard_blocker=blocker,
                                blocker_active=blocker_active,
                                **extra,
                            ),
                        ],
                        trend_score=100,
                    )
                    self.assertTrue(card['certification_revoked'])
                    self.assertFalse(card['eligible_for_certification'])
                    self.assertTrue(card['trend_override_rejected'])
                    self.assertEqual(card['active_hard_blockers'], [blocker])
                    self.assertEqual(card['status'], 'revoked')

    def test_required_nonpass_states_revoke_and_unknown_never_collapses_to_pass(self):
        for state in ('fail', 'blocked', 'unknown'):
            with self.subTest(state=state):
                card = metrics.evaluate_risk_weighted_scorecard(
                    [control('ok', weight=75), control('req', status=state, weight=25, required=True)],
                    trend_score=100,
                )
                self.assertEqual(card['weighted_score'], 75.0)
                self.assertTrue(card['certification_revoked'])
                self.assertFalse(card['eligible_for_certification'])
                self.assertTrue(card['trend_override_rejected'])
                self.assertEqual(card['revoking_controls'], ['req'])

        req_inapp = metrics.evaluate_risk_weighted_scorecard(
            [
                control('ok', weight=75),
                control('req-na', status='inapplicable', weight=25, required=True, justification='attempted waiver'),
            ],
            trend_score=100,
            allow_partial_hard_blockers=True,
        )
        self.assertTrue(req_inapp['certification_revoked'])
        self.assertFalse(req_inapp['eligible_for_certification'])
        self.assertIn('req-na', req_inapp['revoking_controls'])
        self.assertTrue(req_inapp['trend_override_rejected'])

        all_inapp = metrics.evaluate_risk_weighted_scorecard(
            [control('na', status='inapplicable', weight=10, required=False, justification='no applicable target')],
            trend_score=100,
        )
        self.assertIsNone(all_inapp['weighted_score'])
        self.assertTrue(all_inapp['certification_revoked'])
        self.assertFalse(all_inapp['eligible_for_certification'])

    def test_scorecard_rejects_invalid_bool_nonfinite_huge_int_subclass_and_duplicate_inputs(self):
        class SubStr(str):
            pass

        bad_cases = [
            ([], None),
            ([control('a'), control('a')], None),
            ([control('a', weight=True)], None),
            ([control('a', weight=0)], None),
            ([control('a', weight=-5)], None),
            ([control('a', weight=float('nan'))], None),
            ([control('a', weight=float('inf'))], None),
            ([control('a', weight=10**5000)], None),
            ([control('a', weight=1e308), control('b', weight=1e308)], None),
            ([control('a', required=1)], None),
            ([control('a', status='green')], None),
            ([control('a', status=SubStr('pass'))], None),
            ([control('a', status='inapplicable', required=False)], None),
            ([control('a', status='inapplicable', required=False, justification=None)], None),
            ([control('a', status='inapplicable', required=False, justification='   ')], None),
            ([control('a', status='inapplicable', required=True)], None),
            ([control('a', hard_blocker='not_real')], None),
            ([control('a', blocker_active=True)], None),
            ([control('a', blocker_active=1, hard_blocker='stale_inventory')], None),
            ([control('a', extra='nope')], None),
            ([control('a', justification='   ')], None),
            ([control('a')], True),
            ([control('a')], -1),
            ([control('a')], 101),
            ([control('a')], float('nan')),
            ([control('a')], float('inf')),
            ([control('a')], 10**5000),
        ]
        for controls, trend in bad_cases:
            with self.subTest(controls=controls, trend=trend), self.assertRaises(metrics.MetricsError):
                metrics.evaluate_risk_weighted_scorecard(controls, trend_score=trend)

    def test_adversarial_drift_canaries_all_trigger_revocation(self):
        now = '2026-12-26T10:00:00Z'
        canaries = [
            {
                'canary_id': 'c-exc',
                'kind': 'invalid_exception',
                'evaluated_at': now,
                'trend_score': 100,
                'payload': {
                    'exception_owner': '',
                    'exception_scope': 'repo-a',
                    'exception_reason': 'temporary',
                    'exception_expires_at': '2026-12-01T00:00:00Z',
                    'targets_hard_blocker': True,
                },
            },
            {
                'canary_id': 'c-pin',
                'kind': 'expired_pin',
                'evaluated_at': now,
                'trend_score': 100,
                'payload': {
                    'pin_sha': 'a' * 40,
                    'pin_expires_at': '2026-12-25T23:59:59Z',
                },
            },
            {
                'canary_id': 'c-sched',
                'kind': 'failed_scheduled_check',
                'evaluated_at': now,
                'trend_score': 100,
                'payload': {'check_status': 'fail'},
            },
            {
                'canary_id': 'c-fg',
                'kind': 'false_green_snapshot',
                'evaluated_at': now,
                'trend_score': 100,
                'payload': {
                    'reported_status': 'PASS',
                    'observed_control_status': 'unknown',
                    'active_hard_blocker': None,
                },
            },
        ]
        report = metrics.evaluate_adversarial_drift_canaries(canaries)
        self.assertEqual(report['canary_count'], 4)
        self.assertTrue(report['all_drift_kinds_covered'])
        self.assertEqual(report['missing_drift_kinds'], [])
        self.assertEqual(report['rejected_count'], 4)
        self.assertEqual(report['escaped_count'], 0)
        self.assertTrue(report['all_rejected'])
        self.assertTrue(report['certification_revoked'])
        self.assertFalse(report['certified'])
        for item in report['results']:
            self.assertTrue(item['rejected'])
            self.assertTrue(item['certification_revoked'])
            self.assertFalse(item['eligible_for_certification'])
            self.assertTrue(item['trend_override_rejected'])

    def test_drift_canary_variants_clean_controls_and_validation_errors(self):
        class SubStr(str):
            pass

        now = '2026-12-26T10:00:00Z'
        clean = [
            {
                'canary_id': 'ok-exc',
                'kind': 'invalid_exception',
                'evaluated_at': now,
                'payload': {
                    'exception_owner': 'owner',
                    'exception_scope': 'docs',
                    'exception_reason': 'approved maintenance',
                    'exception_expires_at': '2027-01-26T10:00:00Z',
                    'targets_hard_blocker': False,
                },
            },
            {
                'canary_id': 'ok-pin',
                'kind': 'expired_pin',
                'evaluated_at': now,
                'payload': {'pin_sha': 'b' * 40, 'pin_expires_at': '2027-01-26T10:00:00Z'},
            },
            {
                'canary_id': 'ok-sched',
                'kind': 'failed_scheduled_check',
                'evaluated_at': now,
                'payload': {'check_status': 'pass'},
            },
            {
                'canary_id': 'ok-fg',
                'kind': 'false_green_snapshot',
                'evaluated_at': now,
                'payload': {
                    'reported_status': 'pass',
                    'observed_control_status': 'pass',
                    'active_hard_blocker': None,
                },
            },
        ]
        clean_report = metrics.evaluate_adversarial_drift_canaries(clean)
        self.assertEqual(clean_report['rejected_count'], 0)
        self.assertFalse(clean_report['certification_revoked'])

        extra_drift = [
            {'canary_id': 'pin-bad-sha', 'kind': 'expired_pin', 'evaluated_at': now, 'payload': {'pin_sha': '0' * 40, 'pin_expires_at': '2027-01-01T00:00:00Z'}},
            {'canary_id': 'sched-bool', 'kind': 'failed_scheduled_check', 'evaluated_at': now, 'payload': {'check_status': True}},
            {'canary_id': 'sched-substr', 'kind': 'failed_scheduled_check', 'evaluated_at': now, 'payload': {'check_status': SubStr('pass')}},
            {'canary_id': 'sched-timeout', 'kind': 'failed_scheduled_check', 'evaluated_at': now, 'payload': {'check_status': 'timeout'}},
            {'canary_id': 'fg-blocker', 'kind': 'false_green_snapshot', 'evaluated_at': now, 'payload': {'reported_status': 'green', 'observed_control_status': 'pass', 'active_hard_blocker': 'stale_inventory'}},
        ]
        extra_report = metrics.evaluate_adversarial_drift_canaries(extra_drift)
        self.assertTrue(extra_report['all_rejected'])
        self.assertTrue(extra_report['certification_revoked'])
        self.assertIn('scheduled_check_unknown', extra_report['results'][2]['reasons'])

        for bad in (
            [],
            [{'canary_id': 'x', 'kind': 'unknown_kind', 'evaluated_at': now, 'payload': {}}],
            [{'canary_id': 'x', 'kind': 'expired_pin', 'evaluated_at': '2026-12-26', 'payload': {}}],
            [{'canary_id': 'x', 'kind': 'expired_pin', 'evaluated_at': now, 'payload': 'not-dict'}],
            [{'canary_id': 'x', 'kind': 'expired_pin', 'evaluated_at': now, 'payload': {}, 'extra': 1}],
            [{'canary_id': 'exc-missing-flag', 'kind': 'invalid_exception', 'evaluated_at': now, 'payload': {'exception_owner': 'a', 'exception_scope': 'b', 'exception_reason': 'c', 'exception_expires_at': '2027-01-01T00:00:00Z'}}],
            [{'canary_id': 'exc-int-flag', 'kind': 'invalid_exception', 'evaluated_at': now, 'payload': {'exception_owner': 'a', 'exception_scope': 'b', 'exception_reason': 'c', 'exception_expires_at': '2027-01-01T00:00:00Z', 'targets_hard_blocker': 0}}],
            [{'canary_id': 'fg-missing-blocker', 'kind': 'false_green_snapshot', 'evaluated_at': now, 'payload': {'reported_status': 'pass', 'observed_control_status': 'pass'}}],
            [clean[0], clean[0]],
        ):
            with self.subTest(bad=bad), self.assertRaises(metrics.MetricsError):
                metrics.evaluate_adversarial_drift_canaries(bad)

    def test_metric_dictionary_clarifies_conditional_revocation(self):
        statuses = metrics.METRIC_DICTIONARY['statuses']
        for name in ('fail', 'blocked', 'inapplicable', 'unknown'):
            desc = statuses[name]['description']
            self.assertIn('required=True', desc)
            self.assertIn('hard blocker', desc)
        self.assertIn('non-empty justification', statuses['inapplicable']['description'])
        self.assertIn('active hard blocker', statuses['pass']['description'])
