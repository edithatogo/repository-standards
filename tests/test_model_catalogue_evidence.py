import copy
import hashlib
import io
import json
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from model_catalogue_watch import QUERIES, SEEDS, ORDERS, catalogue
from model_catalogue_evidence import (EvidenceError, WORKFLOW, WORKFLOW_ID, PRODUCER_PINS,
                                      verify_catalogue, select_monthly_run)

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


def archive(report, extra=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('model-catalogue.json', json.dumps(report))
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

    def verify(self):
        raw = archive(self.report, self.extra)
        self.artifact.update(size_in_bytes=len(raw), digest='sha256:' + hashlib.sha256(raw).hexdigest())
        def get(path, query):
            if path.endswith('/runs/123'):
                return copy.deepcopy(self.run)
            if path.endswith('/runs/123/artifacts'):
                return {'total_count': 1, 'artifacts': [copy.deepcopy(self.artifact)]}
            if path.endswith('/artifacts/456'):
                result = copy.deepcopy(self.artifact)
                if self.refresh:
                    result.update(self.refresh)
                return result
            for name, sha in PRODUCER_PINS.items():
                if path == f'repos/{REPO}/contents/{name}' and query == {'ref': SHA}:
                    return {'type': 'file', 'path': name, 'sha': 'f' * 40 if self.pin_changed else sha}
            raise AssertionError(path)
        def authenticate(data, **kwargs):
            self.verifications.append(kwargs)
            return {'producer_attestation_verified': not self.bad_signature,
                    'producer_run_verified': True, 'artifact_sha256': hashlib.sha256(data).hexdigest()}
        return verify_catalogue(get, lambda *_: raw, authenticate, registry=self.registry,
                                repository=REPO, repository_id=REPO_ID, run_id=123, now=NOW)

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
        self.assertEqual(select_monthly_run(get, repository=REPO, repository_id=REPO_ID, now=NOW), 123)

    def test_monthly_missing_schedule_and_incomplete_listing_hold(self):
        for listing in ({'total_count': 1, 'workflow_runs': [dict(self.run, event='push')]},
                        {'total_count': 2, 'workflow_runs': [self.run]},
                        {'total_count': 0, 'workflow_runs': []}):
            with self.subTest(listing=listing), self.assertRaises(EvidenceError):
                select_monthly_run(lambda *_: listing, repository=REPO, repository_id=REPO_ID, now=NOW)


if __name__ == '__main__':
    unittest.main()
