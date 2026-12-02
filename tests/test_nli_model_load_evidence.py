"""Load receipts cannot grant authority or borrow another canary's signature."""

import copy
import hashlib
import unittest
from unittest.mock import patch

import nli_asset_evidence as shared
import nli_model_load_canary as canary
import nli_model_load_evidence as evidence
from test_nli_asset_evidence import archive, metadata_receipt, snapshot_receipt, REVISION, RUN_ID, ATTEMPT, ARTIFACT_ID


class ModelLoadEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.sources = canary.source_hashes()
        self.tree = {'files': 1, 'bytes': 1, 'sha256': 'b' * 64}
        self.receipt = canary._receipt(REVISION)
        self.receipt.update(source_files_sha256=self.sources,
                            disposition='loaded_and_released', load_only_qualified=True,
                            asset_snapshot=snapshot_receipt(metadata_receipt()),
                            load={'report': {'synthetic': 'probe contract tested separately'},
                                  'installed_tree': self.tree,
                                  'container': {'id': 'd' * 64, 'configuration_verified': True,
                                                'exit_code': 0, 'oom_killed': False, 'removed': True}})
        self.workflow = {'id': 789, 'path': evidence.WORKFLOW, 'state': 'active'}
        self.run = {'id': RUN_ID, 'run_attempt': ATTEMPT, 'workflow_id': 789, 'path': evidence.WORKFLOW,
                    'head_sha': REVISION, 'head_branch': 'main', 'event': 'push',
                    'status': 'in_progress', 'conclusion': None,
                    'repository': {'id': shared.REPOSITORY_ID, 'full_name': shared.REPOSITORY},
                    'head_repository': {'id': shared.REPOSITORY_ID, 'full_name': shared.REPOSITORY}}
        self.jobs = [{'id': 1000 + index, 'run_id': RUN_ID, 'run_attempt': ATTEMPT,
                      'head_sha': REVISION, 'name': name, 'status': 'completed', 'conclusion': 'success'}
                     for index, name in enumerate(('candidate', 'attest'))]
        self.artifact = {'id': ARTIFACT_ID, 'name': f'nli-model-load-{RUN_ID}-{ATTEMPT}', 'expired': False,
                         'workflow_run': {'id': RUN_ID, 'repository_id': shared.REPOSITORY_ID,
                                          'head_repository_id': shared.REPOSITORY_ID,
                                          'head_sha': REVISION, 'head_branch': 'main'}}
        self.authenticated = []
        self.gets = []
        self.changed_run = None
        verifier = patch('nli_model_load_probe.verify_report', return_value=True)
        self.probe_verify = verifier.start()
        self.addCleanup(verifier.stop)

    def verify(self, *, raw=None, authenticate_ok=True, members=None):
        payload = archive(members if members is not None else [('nli-model-load.json', self.receipt)]) if raw is None else raw
        digest = hashlib.sha256(payload).hexdigest()
        self.artifact.update(size_in_bytes=len(payload), digest='sha256:' + digest)

        def get(path, query):
            self.gets.append(path)
            if '/workflows/' in path:
                self.assertTrue(path.endswith('/nli-wheel-lock-canary.yml'))
                return copy.deepcopy(self.workflow)
            if path.endswith(f'/runs/{RUN_ID}'):
                if self.changed_run is not None and self.gets.count(path) > 1:
                    return self.changed_run
                return copy.deepcopy(self.run)
            if path.endswith(f'/attempts/{ATTEMPT}/jobs'):
                return {'total_count': len(self.jobs), 'jobs': copy.deepcopy(self.jobs)}
            if path.endswith(f'/artifacts/{ARTIFACT_ID}'):
                return copy.deepcopy(self.artifact)
            raise AssertionError(path)

        def download(path, limit):
            self.assertTrue(path.endswith(f'/artifacts/{ARTIFACT_ID}/zip'))
            self.assertEqual(limit, shared.MAX_ARCHIVE)
            return payload

        def authenticate(content, **context):
            self.authenticated.append(context)
            self.assertEqual(content, payload)
            self.assertEqual(context['workflow'], 'nli-wheel-lock-canary.yml')
            self.assertEqual(context['expected_run_id'], RUN_ID)
            self.assertEqual(context['expected_run_attempt'], ATTEMPT)
            self.assertEqual(context['producer_revision'], REVISION)
            return {'artifact_sha256': digest, 'producer_attestation_verified': authenticate_ok,
                    'producer_run_verified': authenticate_ok}

        return evidence.verify_load(get, download, authenticate, repository=shared.REPOSITORY,
                                    repository_id=shared.REPOSITORY_ID, revision=REVISION,
                                    run_id=RUN_ID, run_attempt=ATTEMPT, artifact_id=ARTIFACT_ID, sha256=digest)

    def test_exact_native_signature_and_source_receipt_qualify_loading_only(self):
        result = self.verify()
        self.assertTrue(result['load_receipt_verified'])
        self.assertTrue(result['load_only_qualified'])
        self.assertTrue(result['producer_attestation_verified'])
        self.assertTrue(result['source_files_verified'])
        self.assertTrue(all(result[key] is False for key in evidence.HOLDS))
        self.probe_verify.assert_called_once_with(self.receipt['load']['report'], canary.LOCK.read_bytes(),
                                                  canary.MANIFEST.read_bytes(), self.tree)
        self.assertEqual(sum(path.endswith(f'/runs/{RUN_ID}') for path in self.gets), 2)

    def test_a_signature_from_asset_or_another_workflow_cannot_qualify_loading(self):
        self.workflow['path'] = shared.WORKFLOW
        with self.assertRaisesRegex(shared.EvidenceError, '^workflow_identity$'):
            self.verify()
        self.assertEqual(self.authenticated, [])

    def test_wrong_artifact_prefix_or_candidate_job_cannot_borrow_asset_canary(self):
        self.artifact['name'] = f'nli-asset-preflight-{RUN_ID}-{ATTEMPT}'
        with self.assertRaisesRegex(shared.EvidenceError, '^artifact_identity$'):
            self.verify()
        self.artifact['name'] = f'nli-model-load-{RUN_ID}-{ATTEMPT}'
        self.jobs[0]['name'] = 'preflight'
        with self.assertRaisesRegex(shared.EvidenceError, '^producer_job_unsuccessful$'):
            self.verify()
        self.assertEqual(self.authenticated, [])

    def test_authentication_precedes_interpreting_even_the_zip_inventory(self):
        with self.assertRaisesRegex(shared.EvidenceError, '^asset_attestation_unverified$'):
            self.verify(raw=b'not a zip', authenticate_ok=False)
        self.assertEqual(len(self.authenticated), 1)
        self.probe_verify.assert_not_called()
        with self.assertRaisesRegex(shared.EvidenceError, '^invalid_archive$'):
            self.verify(raw=b'not a zip')

    def test_signed_archive_still_requires_one_exact_regular_receipt(self):
        for members in ([('other.json', self.receipt)],
                        [('nli-model-load.json', self.receipt), ('weights.onnx', b'not weights')],
                        [('nli-model-load.json', b'{"x":NaN}')],
                        [('nli-model-load.json', b'{"x":1,"x":2}')]):
            with self.subTest(names=[name for name, _ in members]), self.assertRaises(shared.EvidenceError):
                self.verify(members=members)

    def test_changed_source_and_every_authority_or_retention_claim_is_rejected(self):
        original = copy.deepcopy(self.receipt)
        changes = [(key, True) for key in canary.HOLDS]
        changes += [('load_only_qualified', 1), ('schema_version', True),
                    ('source_revision', 'e' * 40), ('lock_sha256', 'e' * 64),
                    ('source_files_sha256', {}), ('disposition', 'held')]
        for key, value in changes:
            self.receipt = copy.deepcopy(original)
            self.receipt[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(shared.EvidenceError, '^load_receipt_invalid$'):
                self.verify()

    def test_unreleased_assets_failed_container_or_unverified_tree_is_rejected(self):
        original = copy.deepcopy(self.receipt)
        for field, value in (('removed', False), ('configuration_verified', 1),
                             ('exit_code', False), ('oom_killed', True), ('id', 'bad')):
            self.receipt = copy.deepcopy(original)
            self.receipt['load']['container'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(shared.EvidenceError, '^load_receipt_invalid$'):
                self.verify()
        self.receipt = copy.deepcopy(original)
        self.receipt['asset_snapshot']['snapshot_released'] = False
        with self.assertRaisesRegex(shared.EvidenceError, '^load_receipt_invalid$'):
            self.verify()
        self.receipt = original
        self.probe_verify.side_effect = ValueError('invalid native probe')
        with self.assertRaisesRegex(shared.EvidenceError, '^load_receipt_invalid$'):
            self.verify()

    def test_fresh_provider_recheck_refuses_rerun_after_signature_verification(self):
        self.changed_run = dict(self.run, run_attempt=ATTEMPT + 1)
        with self.assertRaisesRegex(shared.EvidenceError, '^run_identity$'):
            self.verify()
        self.assertEqual(len(self.authenticated), 1)

    def test_generic_authenticator_cannot_accept_an_unreviewed_policy(self):
        with self.assertRaisesRegex(shared.EvidenceError, '^unsupported_evidence_policy$'):
            shared.verify_archive(None, None, None, None, repository=shared.REPOSITORY,
                                  repository_id=shared.REPOSITORY_ID, revision=REVISION, run_id=RUN_ID,
                                  run_attempt=ATTEMPT, artifact_id=ARTIFACT_ID, sha256='a' * 64,
                                  workflow='unreviewed.yml')


if __name__ == '__main__':
    unittest.main()
