import copy
import hashlib
import io
import json
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from model_catalogue_watch import QUERIES, ORDERS, catalogue
from model_catalogue_evidence import (EvidenceError, WORKFLOW, WORKFLOW_ID, PRODUCER_PINS,
                                      verify_catalogue, select_monthly_run, select_push_run)

ROOT = Path(__file__).resolve().parents[1]
REPO = 'edithatogo/repository-standards'
REPO_ID = 1318044577
NOW = datetime(2026, 11, 29, 10, tzinfo=timezone.utc)
SHA = 'a' * 40


def fixture():
    report = catalogue(lambda *_: b'[]', fetch_exact=lambda model: json.dumps({
        'id': model, 'sha': 'b' * 40, 'private': False, 'gated': False,
        'disabled': False, 'tags': ['license:apache-2.0', 'onnx'],
        'createdAt': '2026-01-01T00:00:00Z', 'lastModified': '2026-01-02T00:00:00Z',
    }).encode())
    report['observed_at'] = '2026-11-29T09:01:00+00:00'
    run = dict(id=123, run_attempt=1, workflow_id=WORKFLOW_ID, path=WORKFLOW,
               event='schedule', head_branch='main', head_sha=SHA, status='completed',
               conclusion='success', created_at='2026-11-29T09:00:00Z',
               run_started_at='2026-11-29T09:00:01Z', updated_at='2026-11-29T09:02:00Z',
               repository={'id': REPO_ID, 'full_name': REPO}, head_repository={'id': REPO_ID})
    artifact = dict(id=456, name='model-catalogue-123-1', expired=False,
                    created_at='2026-11-29T09:01:01Z', workflow_run=dict(
                        id=123, repository_id=REPO_ID, head_repository_id=REPO_ID,
                        head_branch='main', head_sha=SHA))
    return report, run, artifact


def archive(report, extra=False, *, member='model-catalogue.json'):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(member, json.dumps(report))
        if extra:
            z.writestr('extra.json', '{}')
    return stream.getvalue()


class CatalogueEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.report, self.run, self.artifact = fixture()
        self.registry = json.loads((ROOT / 'registry/model-roles.json').read_text())
        self.verifications = []
        self.refresh = None
        self.pin_changed = False
        self.extra = False
        self.bad_signature = False
        self.free_report = None
        self.bad_free_signature = False
        self.free_refresh = None

    def verify(self, **expected):
        raw = archive(self.report, self.extra)
        self.artifact.update(size_in_bytes=len(raw), digest='sha256:' + hashlib.sha256(raw).hexdigest())
        free_raw = None
        free_artifact = None
        if self.free_report is not None:
            free_raw = archive(self.free_report, member='free-router-catalogue.json')
            free_artifact = dict(self.artifact, id=789, name='free-router-catalogue-123-1',
                                 size_in_bytes=len(free_raw), digest='sha256:' + hashlib.sha256(free_raw).hexdigest())
        def get(path, query):
            if path.endswith('/runs/123'):
                return copy.deepcopy(self.run)
            if path.endswith('/runs/123/artifacts'):
                artifacts = [copy.deepcopy(self.artifact)]
                if free_artifact is not None:
                    artifacts.append(copy.deepcopy(free_artifact))
                return {'total_count': len(artifacts), 'artifacts': artifacts}
            if path.endswith('/artifacts/456'):
                result = copy.deepcopy(self.artifact)
                if self.refresh:
                    result.update(self.refresh)
                return result
            if path.endswith('/artifacts/789') and free_artifact is not None:
                result = copy.deepcopy(free_artifact)
                if self.free_refresh:
                    result.update(self.free_refresh)
                return result
            for name, sha in PRODUCER_PINS.items():
                if path == f'repos/{REPO}/contents/{name}' and query == {'ref': SHA}:
                    return {'type': 'file', 'path': name, 'sha': 'f' * 40 if self.pin_changed else sha}
            raise AssertionError(path)
        def authenticate(data, **kwargs):
            self.verifications.append(kwargs)
            return {'producer_attestation_verified': not (self.bad_free_signature if data == free_raw else self.bad_signature),
                    'producer_run_verified': True, 'artifact_sha256': hashlib.sha256(data).hexdigest()}
        return verify_catalogue(get, lambda path, _: free_raw if path.endswith('/artifacts/789/zip') else raw,
                                authenticate, registry=self.registry,
                                repository=REPO, repository_id=REPO_ID, run_id=123, now=NOW, **expected)

    def test_reviewed_producer_pins_match_actual_files(self):
        for name, expected in PRODUCER_PINS.items():
            with self.subTest(name=name):
                raw = (ROOT / name).read_bytes()
                actual = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
                self.assertEqual(actual, expected)

    def test_valid_signed_report_is_discovery_not_admission(self):
        result = self.verify()
        self.assertTrue(result['producer_attestation_verified'])
        self.assertEqual(set(result['roles']), set(QUERIES))
        self.assertEqual(result['roles']['nli']['status'], 'hold_missing_admission')
        self.assertEqual(result['roles']['world']['status'], 'hold_no_candidates')
        self.assertEqual(result['experimental_pin_state'], 'revision_changed')
        self.assertFalse(result['evaluation_authorized'])
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(self.verifications[0]['expected_run_attempt'], 1)
        self.assertEqual(self.verifications[0]['producer_revision'], SHA)

    def test_signed_free_archive_and_role_review_queues(self):
        model = 'nvidia/nemotron-3.5-lightning:free'
        self.free_report = {'schema_version': 1, 'observed_at': '2026-11-29T09:01:00+00:00',
                            'all_catalogues_eligible': True, 'inference_authorized': False,
                            'providers': {p: {'status': 'observed', 'model_count': 2,
                                              'virtual_router_price_zero': True, 'free_candidates': [model]}
                                          for p in ('openrouter', 'kilo')}}
        result = self.verify()
        self.assertTrue(result['free_router']['producer_attestation_verified'])
        self.assertEqual(result['free_router']['role_comparators']['coding'][0]['id'], model)
        self.assertEqual(len(self.verifications), 2)
        self.assertEqual(self.verifications[1]['expected_run_id'], 123)
        self.assertEqual(self.verifications[1]['expected_run_attempt'], 1)
        self.assertFalse(result['free_router']['inference_authorized'])
        self.assertEqual(result['roles']['nli']['review_queue']['comparators'][0]['status'],
                         'hold_revision_changed')
        self.assertFalse(result['roles']['nli']['review_queue']['evaluation_authorized'])

    def test_missing_invalid_or_untrusted_free_archive_never_replaces_hub(self):
        self.assertEqual(self.verify()['free_router']['status'], 'held_unverified_free_catalogue')
        self.free_report = {'schema_version': 1, 'inference_authorized': True}
        self.assertEqual(self.verify()['free_router']['status'], 'held_unverified_free_catalogue')
        self.free_report = {'schema_version': 1, 'observed_at': '2026-11-29T09:01:00Z',
                            'all_catalogues_eligible': False, 'inference_authorized': False,
                            'providers': {p: {'status': 'unavailable'} for p in ('openrouter', 'kilo')}}
        self.bad_free_signature = True
        result = self.verify()
        self.assertTrue(result['producer_attestation_verified'])
        self.assertFalse(result['free_router']['producer_attestation_verified'])
        self.bad_free_signature = False
        self.free_refresh = {'expired': True}
        self.assertEqual(self.verify()['free_router']['status'], 'held_unverified_free_catalogue')

    def test_failed_run_refused_even_with_artifact(self):
        self.run['conclusion'] = 'failure'
        with self.assertRaises(EvidenceError):
            self.verify()
        self.assertFalse(self.verifications)

    def test_wrong_workflow_refused(self):
        self.run['workflow_id'] += 1
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_forged_authority_or_coverage_refused(self):
        for key, value in [('promotion_authorized', True), ('all_sources_observed', False)]:
            with self.subTest(key=key):
                prior = self.report[key]
                self.report[key] = value
                with self.assertRaises(EvidenceError):
                    self.verify()
                self.report[key] = prior

    def test_missing_role_or_query_refused(self):
        del self.report['roles']['world']['queries'][ORDERS[0]]
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_conflicting_candidate_revision_refused(self):
        self.report['roles']['nli']['candidates'][0]['revision'] = 'f' * 40
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_seed_status_cannot_claim_wrong_revision(self):
        self.report['seed_observations']['nli_experimental']['status'] = 'same_revision'
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_incomplete_exact_source_refused(self):
        self.report['roles']['nli']['seed_sources'].pop('nli_experimental')
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_invalid_archive_and_unreviewed_source_refused(self):
        self.extra = True
        with self.assertRaises(EvidenceError):
            self.verify()
        self.extra = False
        self.pin_changed = True
        with self.assertRaises(EvidenceError):
            self.verify()
        self.assertFalse(self.verifications)

    def test_failed_attestation_and_changed_metadata_refused(self):
        self.bad_signature = True
        with self.assertRaises(EvidenceError):
            self.verify()
        self.bad_signature = False
        self.refresh = {'expired': True}
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_stale_and_outside_run_observations_refused(self):
        self.report['observed_at'] = '2026-11-29T08:59:00Z'
        with self.assertRaises(EvidenceError):
            self.verify()
        self.report['observed_at'] = '2026-11-29T09:01:00Z'
        self.run['created_at'] = '2026-11-19T00:00:00Z'
        with self.assertRaises(EvidenceError):
            self.verify()

    def test_monthly_selection_does_not_skip_latest_failure(self):
        older = dict(self.run, id=122, created_at='2026-11-28T09:00:00Z')
        failed = dict(self.run, conclusion='failure')
        def get(path, query):
            return {'total_count': 2, 'workflow_runs': [older, failed]}
        self.assertEqual(select_monthly_run(get, repository=REPO, repository_id=REPO_ID, now=NOW), (123, 1, SHA))

    def test_same_head_push_waits_for_completed_run(self):
        pending = dict(self.run, event='push', status='in_progress', conclusion=None)
        complete = dict(self.run, event='push')
        replies = iter([{'total_count': 0, 'workflow_runs': []},
                        {'total_count': 1, 'workflow_runs': [pending]},
                        {'total_count': 1, 'workflow_runs': [complete]}])
        sleeps = []
        self.assertEqual(select_push_run(lambda *_: next(replies), revision=SHA,
                         repository=REPO, repository_id=REPO_ID, sleep=sleeps.append), (123, 1, SHA))
        self.assertEqual(len(sleeps), 2)

    def test_same_head_push_refuses_failure_substitution_and_missing(self):
        for row in (dict(self.run, event='push', conclusion='failure'),
                    dict(self.run, event='push', head_sha='f' * 40), None):
            listing = {'total_count': int(row is not None), 'workflow_runs': [row] if row else []}
            with self.subTest(row=row), self.assertRaises(EvidenceError):
                select_push_run(lambda *_: listing, revision=SHA, repository=REPO,
                                repository_id=REPO_ID, sleep=lambda _: None)

    def test_selected_attempt_and_revision_are_not_silently_replaced(self):
        for selected in ({'expected_attempt': 2}, {'expected_revision': 'f' * 40}):
            with self.subTest(selected=selected), self.assertRaises(EvidenceError):
                self.verify(**selected)
        self.assertEqual(self.verify(expected_attempt=1, expected_revision=SHA)['producer_run_attempt'], 1)

    def test_monthly_missing_schedule_and_incomplete_listing_hold(self):
        for listing in ({'total_count': 1, 'workflow_runs': [dict(self.run, event='push')]},
                        {'total_count': 2, 'workflow_runs': [self.run]},
                        {'total_count': 0, 'workflow_runs': []}):
            with self.subTest(listing=listing), self.assertRaises(EvidenceError):
                select_monthly_run(lambda *_: listing, repository=REPO, repository_id=REPO_ID, now=NOW)

    def test_inverted_chronology_quarantined_and_validated(self):
        inv = {
            'id': 'org/inverted',
            'revision': 'c' * 40,
            'created_at': None,
            'reported_created_at': '2026-12-23T07:37:55+00:00',
            'creation_date_status': 'inverted_chronology',
            'last_modified': '2026-12-23T07:36:56+00:00',
            'declared_licenses': ['apache-2.0'],
            'status': 'unqualified',
            'format_hints': ['safetensors'],
            'parameter_count_hint': 100_000_000,
            'pipeline_tag': 'text-ranking',
            'screening_holds': ['chronology_review'],
        }
        self.report['roles']['reranking']['candidates'].append(inv)
        result = self.verify()
        self.assertTrue(result['producer_attestation_verified'])
        rerank = result['roles']['reranking']
        self.assertEqual(rerank['screening_clear_count'], 0)
        self.assertIsNone(rerank['review_queue']['discovery_lead'])

        # Missing chronology_review hold -> contradictory_screening
        bad_holds = copy.deepcopy(inv)
        bad_holds['screening_holds'] = []
        self.report['roles']['reranking']['candidates'][-1] = bad_holds
        with self.assertRaisesRegex(EvidenceError, 'contradictory_screening'):
            self.verify()

        # Inverted claiming provider_reported or non-None created_at -> invalid_creation_date
        for field, value in (('creation_date_status', 'provider_reported'),
                             ('created_at', '2026-12-23T07:37:55+00:00')):
            with self.subTest(field=field):
                bad_date = copy.deepcopy(inv)
                bad_date[field] = value
                self.report['roles']['reranking']['candidates'][-1] = bad_date
                with self.assertRaisesRegex(EvidenceError, 'invalid_creation_date'):
                    self.verify()

        # Non-inverted claiming inverted_chronology -> invalid_creation_date
        normal_bad_status = copy.deepcopy(inv)
        normal_bad_status['reported_created_at'] = '2026-12-23T07:35:00+00:00'
        self.report['roles']['reranking']['candidates'][-1] = normal_bad_status
        with self.assertRaisesRegex(EvidenceError, 'invalid_creation_date'):
            self.verify()

        # Non-inverted with chronology_review hold -> contradictory_screening
        normal_bad_hold = copy.deepcopy(inv)
        normal_bad_hold['reported_created_at'] = '2026-12-23T07:35:00+00:00'
        normal_bad_hold['created_at'] = '2026-12-23T07:35:00+00:00'
        normal_bad_hold['creation_date_status'] = 'provider_reported'
        self.report['roles']['reranking']['candidates'][-1] = normal_bad_hold
        with self.assertRaisesRegex(EvidenceError, 'contradictory_screening'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
