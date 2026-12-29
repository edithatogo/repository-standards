"""Original-archive authentication controls; fixtures are not model executions."""
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import conflict_coding_evidence as evidence


REVISION = 'a' * 40
RUN_ID, ARTIFACT_ID, WORKFLOW_ID = 123, 456, 789


class ConflictCodingEvidenceTests(unittest.TestCase):
    def setUp(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as output:
            output.writestr('report.json', json.dumps({'correct': 5, 'planned': 6}))
        self.raw = stream.getvalue()
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.workflow = {'id': WORKFLOW_ID, 'path': evidence.WORKFLOW, 'state': 'active'}
        repository = {'id': evidence.REPOSITORY_ID, 'full_name': evidence.REPOSITORY}
        self.run = dict(id=RUN_ID, run_attempt=1, workflow_id=WORKFLOW_ID,
                        path=evidence.WORKFLOW, head_branch='main', head_sha=REVISION,
                        event='workflow_dispatch', status='in_progress', conclusion=None,
                        repository=repository, head_repository=copy.deepcopy(repository))
        self.jobs = [dict(id=1000 + index, run_id=RUN_ID, run_attempt=1, head_sha=REVISION,
                          name=name, status='in_progress' if name == 'verify-development' else 'completed',
                          conclusion=None if name == 'verify-development' else 'success')
                     for index, name in enumerate(evidence.JOBS)]
        self.artifact = dict(id=ARTIFACT_ID, name=f'conflict-coding-development-{RUN_ID}-1',
                             size_in_bytes=len(self.raw), digest='sha256:' + self.digest, expired=False,
                             workflow_run=dict(id=RUN_ID, repository_id=evidence.REPOSITORY_ID,
                                               head_repository_id=evidence.REPOSITORY_ID,
                                               head_branch='main', head_sha=REVISION))
        self.reads, self.authentications, self.downloads = [], [], []
        self.recheck, self.signature = None, None

    def get(self, path, query):
        self.reads.append((path, query))
        prefix = f'repos/{evidence.REPOSITORY}/actions'
        if self.recheck and path == self.recheck[0] and self.reads.count((path, query)) == 2:
            return copy.deepcopy(self.recheck[1])
        mapping = {
            prefix + '/workflows/conflict-coding-development.yml': self.workflow,
            prefix + f'/runs/{RUN_ID}': self.run,
            prefix + f'/runs/{RUN_ID}/attempts/1/jobs': {'total_count': len(self.jobs), 'jobs': self.jobs},
            prefix + f'/artifacts/{ARTIFACT_ID}': self.artifact}
        self.assertIn(path, mapping)
        self.assertEqual(query, {'per_page': 100, 'page': 1} if path.endswith('/jobs') else {})
        return copy.deepcopy(mapping[path])

    def download(self, path, limit):
        self.downloads.append((path, limit))
        self.assertEqual(path, f'repos/{evidence.REPOSITORY}/actions/artifacts/{ARTIFACT_ID}/zip')
        self.assertEqual(limit, evidence.MAX_ARCHIVE)
        return self.raw

    def authenticate(self, raw, **context):
        self.authentications.append((raw, context))
        if isinstance(self.signature, Exception):
            raise self.signature
        return self.signature if self.signature is not None else {
            'artifact_sha256': self.digest, 'producer_attestation_verified': True,
            'producer_run_verified': True, 'snapshot_verified': False, 'write_authorized': False}

    def verify(self, **changes):
        context = dict(repository=evidence.REPOSITORY, repository_id=evidence.REPOSITORY_ID,
                       revision=REVISION, run_id=RUN_ID, run_attempt=1,
                       artifact_id=ARTIFACT_ID, sha256=self.digest)
        return evidence.verify_archive(self.get, self.download, self.authenticate, **dict(context, **changes))

    def test_exact_original_is_authenticated_without_admitting_failed_task(self):
        result = self.verify()
        self.assertEqual(result['status'], 'archive_authenticated')
        self.assertEqual(result['archive_sha256'], self.digest)
        self.assertEqual(result['native_job_conclusion'], 'success')
        self.assertFalse(result['payload_evaluated'])
        self.assertTrue(all(result[flag] is False for flag in evidence.AUTHORITY))
        self.assertEqual(self.authentications, [(self.raw, dict(
            expected_digest=self.digest, producer_repository=evidence.REPOSITORY,
            producer_revision=REVISION, workflow='conflict-coding-development.yml',
            expected_run_id=RUN_ID, expected_run_attempt=1))])
        self.assertEqual((len(self.downloads), len(self.reads)), (1, 7))

    def test_failed_native_collection_stays_a_failure_after_authentication(self):
        next(job for job in self.jobs if job['name'] == 'native-development')['conclusion'] = 'failure'
        result = self.verify()
        self.assertEqual(result['native_job_conclusion'], 'failure')
        self.assertTrue(result['producer_attestation_verified'])
        self.assertTrue(all(result[flag] is False for flag in evidence.AUTHORITY))

    def test_payload_claims_cannot_supply_admission_or_expected_source(self):
        self.raw = b'{"task_qualified":true,"runtime_qualified":true,"head_sha":"payload"}'
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.artifact.update(size_in_bytes=len(self.raw), digest='sha256:' + self.digest)
        result = self.verify()
        self.assertEqual(result['producer_revision'], REVISION)
        self.assertFalse(result['payload_evaluated'])
        self.assertTrue(all(result[flag] is False for flag in evidence.AUTHORITY))

    def test_invalid_trusted_context_refuses_before_provider_access(self):
        for change in ({'repository': 'other/repo'}, {'repository_id': True}, {'revision': 'main'},
                       {'run_id': True}, {'run_attempt': 2}, {'artifact_id': 0}, {'sha256': 'missing'}):
            with self.subTest(change=change), self.assertRaisesRegex(evidence.EvidenceError, 'invalid_trusted_context'):
                self.verify(**change)
        self.assertEqual(self.reads, [])

    def test_pr_fork_changed_source_and_unstarted_run_refuse(self):
        for change in ({'event': 'pull_request'}, {'head_branch': 'feature'}, {'head_sha': 'b' * 40},
                       {'run_attempt': 2}, {'status': 'queued'}, {'status': 'completed', 'conclusion': 'cancelled'},
                       {'head_repository': {'id': 2, 'full_name': evidence.REPOSITORY}}):
            original = copy.deepcopy(self.run)
            self.run.update(change)
            with self.subTest(change=change), self.assertRaises(evidence.EvidenceError):
                self.verify()
            self.run = original
        self.assertEqual(self.authentications, [])

    def test_incomplete_jobs_or_skipped_producer_and_signer_refuse(self):
        for name in ('offline-contract', 'native-development', 'attest-development'):
            selected = next(job for job in self.jobs if job['name'] == name)
            selected['conclusion'] = 'skipped'
            with self.subTest(name=name), self.assertRaises(evidence.EvidenceError):
                self.verify()
            selected['conclusion'] = 'success'
        self.jobs.pop()
        with self.assertRaises(evidence.EvidenceError):
            self.verify()
        self.assertEqual(self.authentications, [])

    def test_artifact_substitution_expiry_and_budget_refuse_before_download(self):
        for change in ({'id': ARTIFACT_ID + 1}, {'name': 'other'}, {'expired': True},
                       {'digest': 'sha256:' + 'b' * 64}, {'size_in_bytes': True},
                       {'size_in_bytes': evidence.MAX_ARCHIVE + 1}):
            original = copy.deepcopy(self.artifact)
            self.artifact.update(change)
            with self.subTest(change=change), self.assertRaises(evidence.EvidenceError):
                self.verify()
            self.artifact = original
        self.assertEqual(self.downloads, [])

    def test_wrong_original_bytes_refuse_before_authentication(self):
        self.raw = bytes([self.raw[0] ^ 1]) + self.raw[1:]
        with self.assertRaisesRegex(evidence.EvidenceError, 'archive_digest_mismatch'):
            self.verify()
        self.assertEqual(self.authentications, [])

    def test_unverified_signature_or_wrong_bound_result_refuses(self):
        for value in (ValueError('unverified'), {}, {'producer_attestation_verified': True},
                      {'producer_attestation_verified': True, 'producer_run_verified': True,
                       'artifact_sha256': 'f' * 64}):
            self.signature = value
            with self.subTest(value=type(value).__name__), self.assertRaisesRegex(
                    evidence.EvidenceError, 'archive_attestation_unverified'):
                self.verify()

    def test_run_jobs_and_artifact_rechecks_refuse_changed_observations(self):
        prefix = f'repos/{evidence.REPOSITORY}/actions'
        for endpoint, value in (
            (f'{prefix}/runs/{RUN_ID}', dict(self.run, head_sha='b' * 40)),
            (f'{prefix}/artifacts/{ARTIFACT_ID}', dict(self.artifact, expired=True)),
            (f'{prefix}/runs/{RUN_ID}/attempts/1/jobs', {'total_count': 0, 'jobs': []}),
        ):
            self.reads.clear()
            self.recheck = endpoint, value
            with self.subTest(endpoint=endpoint), self.assertRaises(evidence.EvidenceError):
                self.verify()

    def cli(self, directory):
        arguments = ['--repository', evidence.REPOSITORY, '--repository-id', str(evidence.REPOSITORY_ID),
                     '--revision', REVISION, '--run-id', str(RUN_ID), '--run-attempt', '1',
                     '--artifact-id', str(ARTIFACT_ID), '--sha256', self.digest,
                     '--output-directory', str(directory)]
        output = io.StringIO()
        with (patch('inventory_coverage.gh_get', self.get),
              patch('inventory_coverage.gh_read', side_effect=lambda path, query, limit: self.download(path, limit)),
              patch('attested_evidence.authenticate_bytes', self.authenticate), redirect_stdout(output)):
            code = evidence.main(arguments)
        return code, json.loads(output.getvalue())

    def test_cli_retains_exact_private_original_and_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            previous = os.umask(0)
            try:
                code, report = self.cli(directory)
            finally:
                os.umask(previous)
            self.assertEqual(code, 0)
            self.assertEqual((directory / 'original.zip').read_bytes(), self.raw)
            self.assertEqual(json.loads((directory / 'verification.json').read_bytes()), report)
            self.assertEqual(report['retained_original'], {'bytes': len(self.raw), 'sha256': self.digest})
            for name in ('original.zip', 'verification.json'):
                self.assertEqual((directory / name).stat().st_mode & 0o777, 0o600)

    def test_cli_signature_refusal_keeps_original_and_expected_source(self):
        self.signature = ValueError('unverified provider details must not escape')
        with tempfile.TemporaryDirectory() as temporary:
            code, report = self.cli(Path(temporary))
            self.assertEqual(code, 2)
            self.assertEqual((Path(temporary) / 'original.zip').read_bytes(), self.raw)
            self.assertEqual(report['reason'], 'archive_attestation_unverified')
            self.assertEqual(report['producer_revision'], REVISION)
            self.assertEqual(report['producer_run_id'], RUN_ID)
            self.assertEqual(report['producer_run_attempt'], 1)
            self.assertEqual(report['artifact_id'], ARTIFACT_ID)
            self.assertEqual(report['expected_archive_sha256'], self.digest)
            self.assertTrue(all(report[flag] is False for flag in evidence.AUTHORITY))
            self.assertFalse(report['producer_attestation_verified'])

    def test_cli_metadata_refusal_records_no_download(self):
        self.artifact['expired'] = True
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            code, report = self.cli(directory)
            self.assertEqual(code, 2)
            self.assertEqual(report['reason'], 'artifact_identity')
            self.assertIsNone(report['retained_original'])
            self.assertEqual({path.name for path in directory.iterdir()}, {'verification.json'})
            self.assertEqual(self.downloads, [])

    def test_cli_refuses_nonprivate_symlinked_and_reused_destinations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            public = root / 'public'
            public.mkdir(mode=0o755)
            existing = root / 'existing'
            existing.mkdir(mode=0o700)
            (existing / 'original.zip').write_bytes(b'prior bytes')
            private = root / 'private'
            private.mkdir(mode=0o700)
            link = root / 'link'
            link.symlink_to(private, target_is_directory=True)
            for directory in (public, existing, link):
                with self.subTest(directory=directory.name):
                    code, report = self.cli(directory)
                    self.assertEqual(code, 2)
                    self.assertEqual(report['reason'], 'unsafe_output_directory')
                    self.assertFalse((directory / 'verification.json').exists())
            self.assertEqual((existing / 'original.zip').read_bytes(), b'prior bytes')
            self.assertEqual(self.reads, [])


class ConflictCodingSigningWorkflowTests(unittest.TestCase):
    def setUp(self):
        # Full policy validation installs its existing YAML dependency. The
        # hosted stdlib-only offline job runs the receiver class above.
        import yaml

        path = Path(__file__).resolve().parents[1] / '.github/workflows/conflict-coding-development.yml'
        self.workflow = yaml.safe_load(path.read_text())

    def test_signing_does_not_add_automatic_inference(self):
        events = self.workflow.get('on', self.workflow.get(True))
        self.assertEqual(set(events), {'pull_request', 'workflow_dispatch'})
        self.assertIs(events['workflow_dispatch']['inputs']['execute_development']['default'], False)
        self.assertEqual(self.workflow['permissions'], {'contents': 'read'})
        for path in ('scripts/conflict_coding_evidence.py', 'tests/test_conflict_coding_evidence.py',
                     'scripts/attested_evidence.py', 'scripts/inventory_coverage.py'):
            self.assertIn(path, events['pull_request']['paths'])

    def test_main_signer_is_isolated_and_has_only_original_upload_identity(self):
        job = self.workflow['jobs']['attest-development']
        self.assertEqual(job['needs'], ['native-development'])
        self.assertEqual(job['permissions'], {'contents': 'read', 'id-token': 'write', 'attestations': 'write'})
        for condition in ("github.ref == 'refs/heads/main'", "github.event_name == 'workflow_dispatch'",
                          "github.run_attempt == '1'", 'needs.native-development.outputs.archive-id'):
            self.assertIn(condition, job['if'])
        self.assertEqual(len(job['steps']), 1)
        step = job['steps'][0]
        self.assertEqual(step['uses'], 'actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8')
        self.assertEqual(step['with']['subject-digest'], 'sha256:${{ needs.native-development.outputs.archive-digest }}')
        self.assertIs(step['with']['create-storage-record'], False)

    def test_original_archive_verifier_has_read_permissions_and_retains_failures(self):
        jobs = self.workflow['jobs']
        self.assertEqual(jobs['native-development']['outputs'], {
            'archive-id': '${{ steps.development-archive.outputs.artifact-id }}',
            'archive-digest': '${{ steps.development-archive.outputs.artifact-digest }}'})
        upload = next(step for step in jobs['native-development']['steps'] if step.get('id') == 'development-archive')
        self.assertEqual(upload['if'], 'always()')
        verify = jobs['verify-development']
        self.assertEqual(verify['needs'], ['native-development', 'attest-development'])
        self.assertEqual(verify['permissions'], {'contents': 'read', 'actions': 'read', 'attestations': 'read'})
        for condition in ("github.ref == 'refs/heads/main'", "github.event_name == 'workflow_dispatch'"):
            self.assertIn(condition, verify['if'])
        step = next(step for step in verify['steps'] if 'conflict_coding_evidence.py' in step.get('run', ''))
        self.assertEqual(step['env']['ARCHIVE_SHA256'], '${{ needs.native-development.outputs.archive-digest }}')
        for variable in ('$GITHUB_REPOSITORY', '$GITHUB_SHA', '$GITHUB_RUN_ID', '$GITHUB_RUN_ATTEMPT', '$ARTIFACT_ID', '$ARCHIVE_SHA256'):
            self.assertIn(variable, step['run'])
        self.assertTrue(any(step.get('if') == 'always()' and step.get('uses', '').startswith('actions/upload-artifact@')
                            for step in verify['steps']))
        for name, job in jobs.items():
            if name != 'attest-development':
                self.assertNotIn('write', job.get('permissions', {}).values())


if __name__ == '__main__':
    unittest.main()
