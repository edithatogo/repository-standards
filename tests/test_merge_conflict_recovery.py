"""Writer-disabled recovery package verification using actual private installations."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import merge_conflict_launch as launch
import merge_conflict_recovery as recovery


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'


NOW = '2026-12-06T01:00:00Z'
POLICY = 'a' * 64
RUNTIME = 'b' * 64


class RecoveryPackageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='recovery-package-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.previous = self.root / 'previous'
        self.previous.mkdir(mode=0o700)
        (self.previous / 'scripts').mkdir(mode=0o700)
        self.manifest = {
            'schema_version': 1, 'scope': 'central_conflict_installation',
            'source_revision': '1' * 40, 'source_tree': '2' * 40,
            'installer_sha256': '3' * 64, 'files': {},
            'runtime': {'python': {'implementation': 'cpython', 'version': '3.15.2',
                                   'bytes': 1, 'sha256': '4' * 64},
                        'git': {'path': '/usr/bin/git', 'version': '2.56.1',
                                'bytes': 1, 'sha256': '5' * 64}},
            'evidence_authenticated': False, 'authority': dict(launch.AUTHORITY),
        }
        for name in launch.PAYLOAD_PATHS:
            # Deliberately nonexecutable invented bytes: no package code is loaded.
            raw = ('raise RuntimeError("do not execute fixture ' + name + '")\n').encode()
            path = self.previous / name
            path.write_bytes(raw)
            path.chmod(0o400)
            self.manifest['files'][name] = {'bytes': len(raw), 'sha256': sha(raw),
                                           'git_blob': launch._blob(raw)}
        raw = canonical(self.manifest)
        manifest = self.previous / 'installation.json'
        manifest.write_bytes(raw)
        manifest.chmod(0o400)
        self.canary = {
            'schema_version': 1,
            'checks': dict.fromkeys((
    'batch_two_candidates', 'batch_both_intents_preserved',
    'batch_grants_no_authority', 'batch_two_trees_assembled',
    'batch_full_tree_verified', 'batch_assembly_tree_bound',
    'batch_verification_grants_no_authority', 'batch_repeat_output_refused',
    'batch_mixed_hold_accounted', 'batch_refs_unchanged',
    'native_conflict_observed', 'preview_did_not_mutate_refs',
    'candidate_input_binding', 'both_intents_preserved',
    'proposal_grants_no_authority', 'candidate_uses_verified_tree',
    'candidate_parents_bound', 'transaction_applied',
    'main_unchanged', 'transaction_preserves_nonconflicting_files',
    'repeat_apply_refused', 'rollback_restored_tree',
    'stale_compensation_refused', 'stale_base_refused',
            ), True),
            'installed_batch_invocations': 3,
            'installed_assembly_invocations': 2,
            'scope': 'synthetic_disposable_local_git',
            'source_revision': self.manifest['source_revision'],
            'source_bytes_match_revision': True, 'passed': True,
            'installed_form_verified': True, 'installation_released': True,
            'installation_manifest_sha256': sha(raw),
            'installation_payload_files': len(launch.PAYLOAD_PATHS),
            'installation_runtime_binary_sha256': {
                name: row['sha256'] for name, row in self.manifest['runtime'].items()},
            'source_sha256': {'scripts/merge_conflict_install.py': self.manifest['installer_sha256'],
                              **{name: row['sha256'] for name, row in self.manifest['files'].items()}},
            'write_authorized': False, 'merge_authorized': False,
            'remote_canary_verified': False, 'model_inference_executed': False,
        }
        self.receipt = canonical(self.canary)
        previous = dict(revision=self.manifest['source_revision'], tree=self.manifest['source_tree'],
                        manifest_sha256=sha(raw), qualification_sha256=sha(self.receipt),
                        state='qualified', valid_until='2026-12-07T00:00:00Z')
        self.catalogue = dict(schema_version=1, scope='synthetic', policy_sha256=POLICY,
                              runtime_contract_sha256=RUNTIME,
                              bootstrap_sha256=sha(Path(launch.__file__).read_bytes()),
                              current=dict(previous, revision='6' * 40, tree='7' * 40,
                                           manifest_sha256='8' * 64, qualification_sha256='9' * 64),
                              previous=previous)
        self.health = dict(revision=self.catalogue['current']['revision'],
                           status='failed', observed_at=NOW)

    def verify(self, **overrides):
        raw = canonical(self.catalogue)
        args = dict(catalogue_bytes=raw, expected_catalogue_sha256=sha(raw),
                    expected_policy_sha256=POLICY, expected_runtime_contract_sha256=RUNTIME,
                    previous_root=self.previous, qualification_bytes=self.receipt,
                    health=self.health, now=NOW, scope='synthetic')
        args.update(overrides)
        result = recovery.verify_fallback(**args)
        for name in ('evidence_authenticated', 'runtime_qualified', 'execute_authorized',
                     'inference_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(result[name], False)
        return result

    def test_failed_primary_selects_verified_retained_installation_without_primary_files(self):
        result = self.verify()
        self.assertEqual(result['disposition'], 'verified_fixture_fallback')
        self.assertEqual(result['selected_revision'], self.manifest['source_revision'])
        self.assertEqual(result['manifest_sha256'], self.catalogue['previous']['manifest_sha256'])
        self.assertNotIn(str(self.root), repr(result))

    def test_healthy_disabled_revoked_pending_or_unobservable_never_select_fallback(self):
        for status in ('healthy', 'disabled', 'revoked', 'queued', 'unknown', 'provider_unavailable'):
            with self.subTest(status=status):
                result = self.verify(health=dict(self.health, status=status))
                self.assertIsNone(result['selected_revision'])
                self.assertNotEqual(result['disposition'], 'verified_fixture_fallback')

    def test_stale_observation_wrong_revision_and_future_are_holds(self):
        for change in ({'revision': 'f' * 40}, {'observed_at': '2026-12-05T23:00:00Z'},
                       {'observed_at': '2026-12-06T01:00:01Z'}, {'status': 'stale'}):
            with self.subTest(change=change):
                self.assertEqual(self.verify(health=dict(self.health, **change))['disposition'], 'hold')

    def test_expired_revoked_and_unqualified_fallback_are_held(self):
        original = copy.deepcopy(self.catalogue)
        for slot, change in (('previous', {'state': 'revoked'}),
                             ('current', {'state': 'revoked'}),
                             ('previous', {'state': 'unqualified'}),
                             ('previous', {'valid_until': NOW})):
            with self.subTest(slot=slot, change=change):
                self.catalogue = copy.deepcopy(original)
                self.catalogue[slot].update(change)
                self.assertEqual(self.verify()['disposition'], 'hold')

    def test_external_pin_policy_runtime_and_bootstrap_mismatch_refused(self):
        for kw in ({'expected_catalogue_sha256': '0' * 64},
                   {'expected_policy_sha256': '0' * 64},
                   {'expected_runtime_contract_sha256': '0' * 64},
                   {'scope': 'live'}):
            with self.subTest(kw=kw):
                self.assertEqual(self.verify(**kw)['disposition'], 'hold')
        self.catalogue['bootstrap_sha256'] = '0' * 64
        self.assertEqual(self.verify()['disposition'], 'hold')

    def test_package_corruption_or_extra_file_or_missing_file_refused(self):
        path = self.previous / launch.PAYLOAD_PATHS[0]
        raw = path.read_bytes()
        path.chmod(0o600)
        path.write_bytes(raw + b'changed')
        path.chmod(0o400)
        self.assertEqual(self.verify()['disposition'], 'hold')
        path.chmod(0o600)
        path.write_bytes(raw)
        path.chmod(0o400)
        extra = self.previous / 'extra'
        extra.write_bytes(b'extra')
        self.assertEqual(self.verify()['disposition'], 'hold')
        extra.unlink()
        path.unlink()
        self.assertEqual(self.verify()['disposition'], 'hold')

    def test_substituted_or_unqualified_receipt_not_accepted_even_if_rehashed(self):
        self.assertEqual(self.verify(qualification_bytes=self.receipt + b' ')['disposition'], 'hold')
        for change in ({'passed': False}, {'installed_form_verified': False},
                       {'source_revision': 'f' * 40}, {'write_authorized': True},
                       {'source_sha256': {}}, {'installation_runtime_binary_sha256': {}}):
            with self.subTest(change=change):
                raw = canonical(dict(self.canary, **change))
                self.catalogue['previous']['qualification_sha256'] = sha(raw)
                self.assertEqual(self.verify(qualification_bytes=raw)['disposition'], 'hold')

    def test_catalogue_duplicate_keys_and_identical_revisions_refused(self):
        raw = canonical(self.catalogue).replace(b'"schema_version":1',
                                                b'"schema_version":1,"schema_version":1')
        self.assertEqual(self.verify(catalogue_bytes=raw,
                                    expected_catalogue_sha256=sha(raw))['disposition'], 'hold')
        self.catalogue['current']['revision'] = self.catalogue['previous']['revision']
        self.assertEqual(self.verify()['disposition'], 'hold')

    def test_missing_check_or_wrong_invocation_count_refused(self):
        for change in ({'checks': {}}, {'installed_batch_invocations': 2},
                       {'installed_assembly_invocations': True}):
            with self.subTest(change=change):
                raw = canonical(dict(self.canary, **change))
                self.catalogue['previous']['qualification_sha256'] = sha(raw)
                self.assertEqual(self.verify(qualification_bytes=raw)['disposition'], 'hold')

    def test_symlink_payload_and_substituted_tree_refused(self):
        self.catalogue['previous']['tree'] = 'f' * 40
        self.assertEqual(self.verify()['disposition'], 'hold')
        self.catalogue['previous']['tree'] = self.manifest['source_tree']
        path = self.previous / launch.PAYLOAD_PATHS[0]
        raw = path.read_bytes()
        outside = self.root / 'outside'
        outside.write_bytes(raw)
        outside.chmod(0o400)
        path.unlink()
        path.symlink_to(outside)
        self.assertEqual(self.verify()['disposition'], 'hold')

    def test_real_retained_installation_matches_native_canary_receipt(self):
        # Execute only the existing trusted local-Git synthetic canary.
        # The recovery verifier itself must not execute any retained payload.
        import shutil
        import subprocess
        import merge_conflict_canary as canary
        import merge_conflict_install as installer

        source = Path(installer.__file__).absolute().parents[1]
        native_git = Path(shutil.which('git')).resolve()
        revision = subprocess.check_output(
            [str(native_git), '-C', str(source), 'rev-parse', 'HEAD'],
            env=canary._environment(), text=True, timeout=10).strip()
        binding = canary.source_binding(revision)
        self.assertTrue(binding['source_bytes_match_revision'])
        receipt = canary.run_installed_canary(revision)
        receipt.update(binding)
        self.assertTrue(receipt['installed_form_verified'], receipt)
        self.assertTrue(receipt['installation_released'])
        # Retain the same qualified bytes separately from the canary's
        # ephemeral installation, rather than restoring the primary.
        retained = self.root / 'retained-real'
        installation = installer.install(source_root=source, revision=revision,
                                         destination=retained, git_path=native_git)
        self.assertEqual(installation['manifest_sha256'],
                         receipt['installation_manifest_sha256'])
        receipt_bytes = canonical(receipt)
        self.catalogue['previous'].update(
            revision=revision, tree=installation['source_tree'],
            manifest_sha256=installation['manifest_sha256'],
            qualification_sha256=sha(receipt_bytes))
        # The fixture's current revision is not an actual primary deployment.
        self.assertNotEqual(self.catalogue['current']['revision'], revision)
        report = self.verify(previous_root=retained, qualification_bytes=receipt_bytes)
        self.assertEqual(report['disposition'], 'verified_fixture_fallback', report)
        self.assertEqual(report['selected_revision'], revision)
