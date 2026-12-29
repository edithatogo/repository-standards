import hashlib
import json
import unittest

from conflict_service_metrics import summarize


def row(run_id=1, time='2026-12-26T00:00:00Z', **changes):
    summary = {'schema_version': 1, 'scope': 'public_owner', 'coverage_complete': True,
               'enumeration_complete': True, 'private_estate_coverage': False,
               'model_execution': False, 'write_authorized': False, 'merge_authorized': False,
               'repositories_observed': 3, 'archived_repositories_observed': 1,
               'open_prs_observed': 1, 'repair_snapshots_observed': 1,
               'unavailable_target_count': 0, 'preparations': 1, 'api_requests': 5,
               'detection_complete': True, 'detection_counts': {'clear': 0, 'conflict': 1,
                   'unknown': 0, 'current_base_check_required': 0},
               'results': [{'status': 'candidate_ready', 'key': 'a' * 64, 'deduplicated': False,
                            'reason': 'consumer_verification_required'}],
               'queue_status': 'persisted'}
    summary.update(changes)
    raw = json.dumps(summary)
    return {'run_id': run_id, 'attempt': 1, 'event': 'schedule', 'created_at': time,
            'workflow_conclusion': 'success', 'observer_conclusion': 'success',
            'summary_json': raw, 'summary_sha256': hashlib.sha256(raw.encode()).hexdigest()}


class ConflictServiceMetricsTests(unittest.TestCase):
    def test_repeated_candidate_is_observed_wait_not_publication(self):
        a = row()
        b = row(2, '2026-12-26T09:00:00Z', preparations=0,
                results=[{'status': 'candidate_ready', 'key': 'a' * 64,
                          'deduplicated': True, 'reason': 'consumer_verification_required'}])
        b['workflow_conclusion'] = 'failure'
        result = summarize([a, b])
        self.assertEqual(result['observer_successes'], 2)
        self.assertEqual(result['workflow_successes'], 1)
        self.assertEqual(result['max_scheduled_gap_seconds'], 32400)
        self.assertEqual(result['pr_observations'], 2)
        self.assertEqual(result['result_counts']['candidate_ready'], 2)
        self.assertEqual(result['unique_operation_keys'], 1)
        self.assertEqual(result['reported_deduplications'], 1)
        self.assertEqual(result['max_observed_pending_span_seconds'], 32400)
        self.assertEqual(result['repeated_pending_operations'], 1)
        self.assertIsNone(result['publication_count'])
        self.assertFalse(result['estate_service_qualified'])
        self.assertFalse(result['private_estate_coverage'])

    def test_legacy_report_does_not_create_detection_measurements(self):
        a = row()
        report = json.loads(a['summary_json'])
        del report['detection_complete'], report['detection_counts']
        raw = json.dumps(report)
        a.update(summary_json=raw, summary_sha256=hashlib.sha256(raw.encode()).hexdigest())
        result = summarize([a])
        self.assertEqual(result['complete_public_observations'], 1)
        self.assertEqual(result['detection_measured_runs'], 0)
        self.assertIsNone(result['detection_counts'])

    def test_failed_or_missing_observer_stays_in_run_denominator(self):
        a = row()
        b = row(2, '2026-12-26T06:00:00Z')
        b.update(observer_conclusion='failure', workflow_conclusion='failure',
                 summary_json=None, summary_sha256=None)
        result = summarize([a, b])
        self.assertEqual(result['scheduled_runs'], 2)
        self.assertEqual(result['observer_successes'], 1)
        self.assertEqual(result['missing_reports'], 1)
        self.assertEqual(result['complete_public_observations'], 1)
        self.assertEqual(result['pr_observations'], 1)

    def test_partial_coverage_does_not_count_as_complete(self):
        a = row(coverage_complete=False, detection_complete=False,
                unavailable_target_count=1, open_prs_observed=2)
        result = summarize([a])
        self.assertEqual(result['complete_public_observations'], 0)
        self.assertEqual(result['partial_reports'], 1)
        self.assertEqual(result['detection_measured_runs'], 0)

    def test_invalid_hash_and_duplicate_run_are_rejected(self):
        for entries in ([dict(row(), summary_sha256='f' * 64)], [row(), row()]):
            with self.subTest(entries=len(entries)), self.assertRaises(ValueError):
                summarize(entries)

    def test_private_or_authorizing_reports_are_refused(self):
        for changes in ({'scope': 'repository'}, {'private_estate_coverage': True},
                        {'write_authorized': True}, {'model_execution': True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                summarize([row(**changes)])

    def test_inconsistent_denominators_are_refused(self):
        for changes in ({'open_prs_observed': 3}, {'repair_snapshots_observed': 2},
                        {'detection_counts': {'clear': 0, 'conflict': 0, 'unknown': 0,
                         'current_base_check_required': 0}}, {'preparations': True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                summarize([row(**changes)])

    def test_different_exact_keys_are_not_same_pending_operation(self):
        a = row()
        b = row(2, '2026-12-26T06:00:00Z', results=[{'status': 'candidate_ready',
                'key': 'b' * 64, 'deduplicated': False, 'reason': 'consumer_verification_required'}])
        result = summarize([a, b])
        self.assertEqual(result['unique_operation_keys'], 2)
        self.assertIsNone(result['max_observed_pending_span_seconds'])
        self.assertEqual(result['repeated_pending_operations'], 0)

    def test_result_without_key_is_unknown_not_distinct_identity(self):
        a = row(results=[{'status': 'deferred', 'reason': 'sweep_refresh_budget'}])
        result = summarize([a])
        self.assertEqual(result['unbound_results'], 1)
        self.assertEqual(result['unique_operation_keys'], 0)
        self.assertIsNone(result['max_observed_pending_span_seconds'])

    def test_invalid_boolean_and_non_schedule_do_not_enter_denominator(self):
        for changes in ({'run_id': True}, {'event': 'workflow_dispatch'}, {'attempt': 2}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                summarize([{**row(), **changes}])

    def test_duplicate_json_keys_are_refused_even_with_matching_hash(self):
        r = row()
        raw = r['summary_json'][:-1] + ', "scope": "public_owner"}'
        r.update(summary_json=raw, summary_sha256=hashlib.sha256(raw.encode()).hexdigest())
        with self.assertRaises(ValueError):
            summarize([r])


if __name__ == '__main__':
    unittest.main()
