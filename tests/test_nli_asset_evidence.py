"""Signed snapshot reception refuses substituted context, bytes and authority."""

import copy
import hashlib
import io
import json
import stat
import unittest
import warnings
import zipfile
from contextlib import redirect_stdout
from unittest.mock import patch

import nli_asset_evidence as evidence
import nli_asset_snapshot as snapshot
from attested_evidence import AttestationError
from nli_asset_preflight import CANDIDATES, MODEL


REVISION = 'a' * 40
RUN_ID = 123
ATTEMPT = 2
ARTIFACT_ID = 456
WORKFLOW_ID = 789


def metadata_receipt():
    rows = {}
    for label, candidate in CANDIDATES.items():
        rows[label] = {
            'id': candidate['id'], 'revision': candidate['revision'],
            'metadata_verified': True,
            'small_file_sha256': {'README.md': 'b' * 64, 'config.json': 'c' * 64},
            'model_file_bytes': candidate['files'][MODEL][0],
            'tokenizer_file_bytes': candidate['files']['tokenizer.json'][0],
            'declared_licence': 'apache-2.0', 'configuration_label_mapping_verified': True,
            'separate_licence_file_observed': False, 'weights_downloaded': False,
            'tokenizer_downloaded': False, 'model_executed': False, 'licence_approved': False,
            'admission_authorized': False, 'promotion_authorized': False,
        }
    rows['minilm']['small_file_sha256']['config.json'] = snapshot.expected_files()[0]['sha256']
    return {'schema_version': 1, 'metadata_verified': True, 'candidates': rows,
            'model_executed': False, 'admission_authorized': False,
            'promotion_authorized': False, 'write_authorized': False}


def snapshot_receipt(metadata):
    return {
        'schema_version': 1, 'mode': 'nli_asset_snapshot',
        'disposition': 'verified_and_released', 'reason': None,
        'source_revision': REVISION, 'model_id': snapshot.MODEL_ID,
        'model_revision': snapshot.MODEL_REVISION,
        'asset_manifest_sha256': snapshot.source_hashes()['tooling/integration-model.sha256'],
        'source_files_sha256': snapshot.source_hashes(),
        'metadata_receipt_sha256': hashlib.sha256(
            snapshot.canonical_json(metadata['candidates']['minilm'])).hexdigest(),
        'files': snapshot.expected_files(), 'total_asset_bytes': snapshot.TOTAL_ASSET_BYTES,
        'metadata_verified': True, 'assets_downloaded': True, 'assets_verified': True,
        'snapshot_released': True, 'model_retained': False, 'model_executed': False,
        'runtime_qualified': False, 'licence_approved': False,
        'provenance_authenticated': False, 'authority': dict(snapshot.AUTHORITY),
    }


def archive(members):
    stream = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as zipped:
            for name, content in members:
                zipped.writestr(name, content if isinstance(content, bytes) else json.dumps(content))
    return stream.getvalue()


class NliAssetEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.metadata = metadata_receipt()
        self.snapshot = snapshot_receipt(self.metadata)
        self.members = None
        self.raw = None
        self.signature = None
        self.reads = []
        self.downloads = []
        self.authentications = []
        self.run_reads = 0
        self.artifact_reads = 0
        self.changed_run = None
        self.changed_artifact = None
        self.workflow = {'id': WORKFLOW_ID, 'path': evidence.WORKFLOW, 'state': 'active'}
        self.run = {
            'id': RUN_ID, 'run_attempt': ATTEMPT, 'workflow_id': WORKFLOW_ID,
            'path': evidence.WORKFLOW, 'event': 'push', 'head_branch': 'main',
            'head_sha': REVISION, 'status': 'in_progress', 'conclusion': None,
            'repository': {'id': evidence.REPOSITORY_ID, 'full_name': evidence.REPOSITORY},
            'head_repository': {'id': evidence.REPOSITORY_ID, 'full_name': evidence.REPOSITORY},
        }
        self.jobs = [
            {'id': 1001 + index, 'run_id': RUN_ID, 'run_attempt': ATTEMPT,
             'head_sha': REVISION, 'name': name,
             'status': 'in_progress' if name == 'verify' else 'completed',
             'conclusion': None if name == 'verify' else 'success'}
            for index, name in enumerate(('preflight', 'attest', 'verify'))
        ]
        self.jobs_count = None
        self.artifact = {
            'id': ARTIFACT_ID, 'name': f'nli-asset-preflight-{RUN_ID}-{ATTEMPT}',
            'expired': False,
            'workflow_run': {'id': RUN_ID, 'repository_id': evidence.REPOSITORY_ID,
                             'head_repository_id': evidence.REPOSITORY_ID,
                             'head_branch': 'main', 'head_sha': REVISION},
        }

    def verify(self, *, context=None, artifact=None, raw=None):
        prefix = f'repos/{evidence.REPOSITORY}/actions'
        source = self.raw if self.raw is not None else archive(self.members if self.members is not None else [
            ('nli-asset-preflight.json', self.metadata), ('nli-asset-snapshot.json', self.snapshot)])
        digest = hashlib.sha256(source).hexdigest()
        self.artifact.update(size_in_bytes=len(source), digest='sha256:' + digest)
        if artifact:
            self.artifact.update(artifact)

        def get(path, query):
            self.reads.append((path, query))
            if path == f'{prefix}/workflows/nli-asset-preflight.yml':
                self.assertEqual(query, {})
                return copy.deepcopy(self.workflow)
            if path == f'{prefix}/runs/{RUN_ID}':
                self.assertEqual(query, {})
                self.run_reads += 1
                value = self.changed_run if self.run_reads > 1 and self.changed_run is not None else self.run
                return copy.deepcopy(value)
            if path == f'{prefix}/runs/{RUN_ID}/attempts/{ATTEMPT}/jobs':
                self.assertEqual(query, {'per_page': 100, 'page': 1})
                return {'total_count': len(self.jobs) if self.jobs_count is None else self.jobs_count,
                        'jobs': copy.deepcopy(self.jobs)}
            if path == f'{prefix}/artifacts/{ARTIFACT_ID}':
                self.assertEqual(query, {})
                self.artifact_reads += 1
                result = copy.deepcopy(self.artifact)
                if self.artifact_reads > 1 and self.changed_artifact is not None:
                    result.update(self.changed_artifact)
                return result
            raise AssertionError((path, query))

        def download(path, limit):
            self.downloads.append((path, limit))
            self.assertEqual(path, f'{prefix}/artifacts/{ARTIFACT_ID}/zip')
            self.assertEqual(limit, evidence.MAX_ARCHIVE)
            return source if raw is None else raw

        def authenticate(data, **kwargs):
            self.authentications.append((data, kwargs))
            if isinstance(self.signature, Exception):
                raise self.signature
            if self.signature is not None:
                return self.signature
            return {'artifact_sha256': hashlib.sha256(data).hexdigest(),
                    'producer_attestation_verified': True, 'producer_run_verified': True,
                    'snapshot_verified': False, 'write_authorized': False}

        expected = dict(repository=evidence.REPOSITORY, repository_id=evidence.REPOSITORY_ID,
                        revision=REVISION, run_id=RUN_ID, run_attempt=ATTEMPT,
                        artifact_id=ARTIFACT_ID, sha256=digest)
        expected.update(context or {})
        return evidence.verify_snapshot(get, download, authenticate, **expected)

    def test_exact_signed_receipt_authenticates_bytes_without_granting_authority(self):
        result = self.verify()
        for key in ('producer_attestation_verified', 'producer_run_verified',
                    'source_files_verified', 'asset_receipt_verified'):
            self.assertIs(result[key], True)
        for key in ('model_retained', 'model_executed', 'runtime_qualified', 'licence_approved',
                    'download_authorized', 'inference_authorized',
                    'admission_authorized', 'promotion_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(result[key], False)
        raw, context = self.authentications[0]
        self.assertEqual(context, dict(expected_digest=hashlib.sha256(raw).hexdigest(),
                         producer_repository=evidence.REPOSITORY, producer_revision=REVISION,
                         workflow='nli-asset-preflight.yml', expected_run_id=RUN_ID,
                         expected_run_attempt=ATTEMPT))
        self.assertLess(len(json.dumps(result)), 2048)
        self.assertGreaterEqual(self.run_reads, 2)
        self.assertGreaterEqual(self.artifact_reads, 2)

    def test_current_verification_job_does_not_require_finished_whole_workflow(self):
        for event, status, conclusion in (('push', 'in_progress', None),
                                          ('workflow_dispatch', 'completed', 'success')):
            with self.subTest(event=event):
                self.run.update(event=event, status=status, conclusion=conclusion)
                self.assertIs(self.verify()['asset_receipt_verified'], True)

    def test_invalid_trusted_context_is_refused_before_network(self):
        for change in ({'repository': 'other/project'}, {'repository_id': True},
                       {'revision': 'main'}, {'run_id': False}, {'run_attempt': 0},
                       {'artifact_id': -1}, {'sha256': 'SHA256:' + 'a' * 64}):
            with self.subTest(change=change), self.assertRaises(evidence.EvidenceError):
                self.verify(context=change)
            self.assertEqual(self.reads, [])

    def test_wrong_run_attempt_source_event_or_fork_is_refused_before_authentication(self):
        original = copy.deepcopy(self.run)
        for field, value in (('id', RUN_ID + 1), ('run_attempt', ATTEMPT + 1),
                             ('head_sha', 'b' * 40), ('path', '.github/workflows/other.yml'),
                             ('workflow_id', WORKFLOW_ID + 1), ('head_branch', 'feature'),
                             ('event', 'pull_request'), ('event', 'schedule'),
                             ('repository', {'id': evidence.REPOSITORY_ID + 1, 'full_name': evidence.REPOSITORY}),
                             ('head_repository', {'id': evidence.REPOSITORY_ID, 'full_name': 'other/fork'}),
                             ('status', 'queued'), ('conclusion', 'failure')):
            with self.subTest(field=field, value=value):
                self.run = dict(copy.deepcopy(original), **{field: value})
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()
                self.assertEqual(self.authentications, [])

    def test_wrong_provider_workflow_or_disabled_workflow_is_refused(self):
        for change in ({'id': True}, {'path': '.github/workflows/other.yml'}, {'state': 'disabled_manually'}):
            with self.subTest(change=change):
                self.workflow.update(change)
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()
                self.workflow = {'id': WORKFLOW_ID, 'path': evidence.WORKFLOW, 'state': 'active'}

    def test_only_successful_exact_attempt_preflight_and_attest_jobs_qualify(self):
        original = copy.deepcopy(self.jobs)
        for job_index in (0, 1):
            for change in ({'status': 'in_progress'}, {'conclusion': 'failure'}, {'conclusion': 'skipped'},
                           {'run_attempt': ATTEMPT - 1}, {'run_id': RUN_ID - 1},
                           {'head_sha': 'b' * 40}, {'name': 'other'}):
                with self.subTest(job=job_index, change=change):
                    self.jobs = copy.deepcopy(original)
                    self.jobs[job_index].update(change)
                    with self.assertRaises(evidence.EvidenceError):
                        self.verify()
                    self.assertEqual(self.authentications, [])

    def test_incomplete_or_duplicate_jobs_are_refused(self):
        original = copy.deepcopy(self.jobs)
        for jobs, count in ((original, 1000), (original[:-1], 3),
                            (original + [dict(original[0], id=999)], 4),
                            (original + [original[0]], 4), ([], 0)):
            with self.subTest(count=count):
                self.jobs, self.jobs_count = jobs, count
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()

    def test_artifact_context_and_expected_digest_must_match_provider(self):
        original = copy.deepcopy(self.artifact)
        for change in ({'id': ARTIFACT_ID + 1}, {'name': 'nli-asset-preflight-123-1'},
                       {'expired': True}, {'size_in_bytes': evidence.MAX_ARCHIVE + 1},
                       {'size_in_bytes': True}, {'digest': 'sha256:' + 'b' * 64},
                       {'workflow_run': dict(original['workflow_run'], head_sha='b' * 40)},
                       {'workflow_run': dict(original['workflow_run'], head_repository_id=42)}):
            with self.subTest(change=change):
                self.artifact = copy.deepcopy(original)
                with self.assertRaises(evidence.EvidenceError):
                    self.verify(artifact=change)
                self.assertEqual(self.authentications, [])

    def test_altered_or_oversized_download_fails_before_signature(self):
        for raw in (b'changed', b'x' * (evidence.MAX_ARCHIVE + 1)):
            with self.subTest(size=len(raw)), self.assertRaises(evidence.EvidenceError):
                self.verify(raw=raw)
        self.assertEqual(self.authentications, [])
        self.raw = b'not a ZIP'
        with self.assertRaises(evidence.EvidenceError):
            self.verify(raw=b'not a ZIQ')
        self.assertEqual(self.authentications, [])

    def test_attestation_failure_is_checked_before_any_zip_parsing(self):
        self.raw = b'untrusted invalid ZIP'
        for signature in (AttestationError('attestation_run_mismatch'),
                          AttestationError('attestation_unverified'),
                          {'producer_attestation_verified': True, 'producer_run_verified': False},
                          {'producer_attestation_verified': True, 'producer_run_verified': True,
                           'artifact_sha256': 'c' * 64}):
            with self.subTest(signature=signature):
                self.signature = signature
                with patch.object(evidence.zipfile, 'ZipFile', side_effect=AssertionError('parsed before auth')):
                    with self.assertRaises(evidence.EvidenceError):
                        self.verify()

    def test_even_authenticated_invalid_zip_is_refused(self):
        self.raw = b'authenticated but invalid ZIP'
        with self.assertRaises(evidence.EvidenceError):
            self.verify()
        self.assertEqual(len(self.authentications), 1)

    def test_archive_requires_exact_two_regular_bounded_members(self):
        good = [('nli-asset-preflight.json', self.metadata), ('nli-asset-snapshot.json', self.snapshot)]
        linked = zipfile.ZipInfo('nli-asset-snapshot.json')
        linked.create_system = 3
        linked.external_attr = (stat.S_IFLNK | 0o777) << 16
        variants = (good[:1], good + [('extra.json', {})], [good[0], good[0]],
                    [good[0], ('../nli-asset-snapshot.json', self.snapshot)],
                    [good[0], ('/nli-asset-snapshot.json', self.snapshot)],
                    [good[0], ('nli-asset-snapshot.json/', self.snapshot)],
                    [good[0], (linked, b'outside')],
                    [good[0], ('nli-asset-snapshot.json', b'x' * (evidence.MAX_JSON + 1))])
        for members in variants:
            with self.subTest(names=[str(x[0]) for x in members]):
                self.members = members
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()

    def test_json_duplicate_keys_nonfinite_and_nonobject_are_refused(self):
        for raw in (b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}',
                    b'[]', b'"a"', b'\xff', b'[' * 1500 + b']' * 1500):
            with self.subTest(raw=raw[:40]):
                self.members = [('nli-asset-preflight.json', self.metadata), ('nli-asset-snapshot.json', raw)]
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()

    def test_archive_name_with_embedded_nul_is_not_normalized_into_an_allowed_name(self):
        self.raw = archive([('nli-asset-preflight.json', self.metadata),
                            ('nli-asset-snapshot.jsonX', self.snapshot)])
        self.raw = self.raw.replace(b'nli-asset-snapshot.jsonX', b'nli-asset-snapshot.json\0')
        with self.assertRaises(evidence.EvidenceError):
            self.verify()

    def test_snapshot_identity_pins_sizes_and_source_hashes_are_checked(self):
        original = copy.deepcopy(self.snapshot)
        mutations = [
            {'source_revision': 'b' * 40}, {'model_revision': 'b' * 40},
            {'model_id': 'other/model'}, {'asset_manifest_sha256': 'b' * 64},
            {'total_asset_bytes': 1}, {'disposition': 'failed'}, {'schema_version': True},
            {'assets_verified': 1}, {'snapshot_released': False},
            {'metadata_receipt_sha256': 'c' * 64},
            {'source_files_sha256': dict(original['source_files_sha256'], **{'scripts/nli_asset_snapshot.py': 'b' * 64})},
            {'source_files_sha256': {}},
            {'files': [dict(row, sha256='b' * 64) for row in original['files']]},
        ]
        for change in mutations:
            with self.subTest(change=change):
                self.snapshot = dict(copy.deepcopy(original), **change)
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()

    def test_snapshot_requires_real_boolean_holds_and_exact_false_authority(self):
        original = copy.deepcopy(self.snapshot)
        for key in ('model_retained', 'model_executed', 'runtime_qualified',
                    'licence_approved', 'provenance_authenticated'):
            for value in (True, 0, ''):
                with self.subTest(key=key, value=value):
                    self.snapshot = dict(copy.deepcopy(original), **{key: value})
                    with self.assertRaises(evidence.EvidenceError):
                        self.verify()
        for key in snapshot.AUTHORITY:
            for value in (True, 0, ''):
                with self.subTest(authority=key, value=value):
                    self.snapshot = copy.deepcopy(original)
                    self.snapshot['authority'][key] = value
                    with self.assertRaises(evidence.EvidenceError):
                        self.verify()

    def test_metadata_must_match_successful_fixed_preflight_and_snapshot(self):
        original = copy.deepcopy(self.metadata)
        for key, value in (('metadata_verified', False), ('model_executed', True),
                           ('write_authorized', 0), ('candidates', {}), ('unknown', True)):
            with self.subTest(key=key):
                self.metadata = dict(copy.deepcopy(original), **{key: value})
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()
        for label in CANDIDATES:
            for key, value in (('id', 'other/model'), ('revision', 'b' * 40),
                               ('weights_downloaded', True), ('licence_approved', 0),
                               ('configuration_label_mapping_verified', False),
                               ('declared_licence', 'unreviewed'), ('model_file_bytes', 1),
                               ('small_file_sha256', {'config.json': 'b' * 64})):
                with self.subTest(label=label, key=key):
                    self.metadata = copy.deepcopy(original)
                    self.metadata['candidates'][label][key] = value
                    with self.assertRaises(evidence.EvidenceError):
                        self.verify()

    def test_run_or_artifact_changed_during_verification_is_refused(self):
        self.changed_run = dict(self.run, run_attempt=ATTEMPT + 1)
        with self.assertRaises(evidence.EvidenceError):
            self.verify()
        self.changed_run = None
        self.run_reads = self.artifact_reads = 0
        self.changed_artifact = {'expired': True}
        with self.assertRaises(evidence.EvidenceError):
            self.verify()

    def test_cli_failure_has_only_fixed_reason_and_no_authority(self):
        output = io.StringIO()
        with patch('inventory_coverage.gh_get', side_effect=OSError('private provider token text')):
            with redirect_stdout(output):
                status = evidence.main(['--repository', evidence.REPOSITORY,
                    '--repository-id', str(evidence.REPOSITORY_ID), '--revision', REVISION,
                    '--run-id', str(RUN_ID), '--run-attempt', str(ATTEMPT),
                    '--artifact-id', str(ARTIFACT_ID), '--sha256', 'a' * 64])
        self.assertEqual(status, 2)
        self.assertNotIn('private', output.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result['reason'], 'evidence_unavailable')
        for key, value in result.items():
            if key.endswith(('_verified', '_authorized', '_qualified', '_approved')):
                self.assertIs(value, False)


if __name__ == '__main__':
    unittest.main()
