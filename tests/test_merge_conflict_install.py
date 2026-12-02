"""Native installed-form qualification and adversarial installation controls."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import merge_conflict_canary as canary
from merge_conflict_batch import BatchError
import merge_conflict_install as installer
import merge_conflict_launch as launcher


class CentralInstallationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='central-install-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / 'source'
        (self.source / 'scripts').mkdir(parents=True)
        current = Path(installer.__file__).absolute().parents[1]
        for name in installer.SOURCE_PATHS:
            shutil.copyfile(current / name, self.source / name)
        self.git_path = Path(shutil.which('git')).resolve()
        self.env = canary._environment()
        self.git('init', '--initial-branch=main', '--template=', '--object-format=sha1')
        self.git('add', 'scripts')
        self.git('-c', 'commit.gpgsign=false', 'commit', '-m', 'invented installation source')
        self.revision = self.git('rev-parse', 'HEAD').strip()
        self.destination = self.root / 'installed'

    def git(self, *args):
        return subprocess.check_output([str(self.git_path), '-C', str(self.source), *args],
                                       env=self.env, stderr=subprocess.DEVNULL,
                                       timeout=10, text=True)

    def install(self, **changes):
        return installer.install(**{'source_root': self.source, 'revision': self.revision,
                                    'destination': self.destination, 'git_path': self.git_path,
                                    **changes})

    def invoke(self, receipt, command, *arguments, cwd=None, env=None):
        return subprocess.run([sys.executable, '-I', '-S', '-B',
                               str(self.destination / 'scripts/merge_conflict_launch.py'),
                               '--installation-sha256', receipt['manifest_sha256'], command,
                               *map(str, arguments)], cwd=cwd, env=env, capture_output=True,
                              timeout=30)

    def change_manifest(self, change):
        path = self.destination / 'installation.json'
        value = json.loads(path.read_bytes())
        change(value)
        raw = (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()
        path.chmod(0o600)
        path.write_bytes(raw)
        path.chmod(0o400)
        return hashlib.sha256(raw).hexdigest()

    def test_exact_private_installation_and_no_overwrite(self):
        receipt = self.install()
        manifest, payloads = launcher.verify_installation(self.destination, receipt['manifest_sha256'])
        self.assertEqual(manifest['source_revision'], self.revision)
        self.assertEqual(set(payloads), set(launcher.PAYLOAD_PATHS))
        self.assertEqual(receipt['payload_files'], 7)
        self.assertIs(receipt['evidence_authenticated'], False)
        self.assertTrue(all(value is False for value in receipt['authority'].values()))
        self.assertEqual(self.destination.stat().st_mode & 0o777, 0o700)
        for path in (self.destination / 'installation.json',
                     *(self.destination / name for name in launcher.PAYLOAD_PATHS)):
            self.assertEqual(path.stat().st_mode & 0o777, 0o400)
        original = {str(p.relative_to(self.destination)): p.read_bytes()
                    for p in self.destination.rglob('*') if p.is_file()}
        with self.assertRaises(installer.InstallError):
            self.install()
        self.assertEqual(original, {str(p.relative_to(self.destination)): p.read_bytes()
                                   for p in self.destination.rglob('*') if p.is_file()})

    def test_installed_batch_uses_existing_independent_two_store_oracle(self):
        receipt = self.install()
        unrelated = self.root / 'unrelated'
        unrelated.mkdir()

        def installed_batch(*, manifest_path, output_dir):
            existed = output_dir.exists()
            result = self.invoke(receipt, 'batch', '--manifest', manifest_path,
                                 '--output-dir', output_dir, cwd=unrelated)
            if result.returncode not in (0, 2) or existed or not (output_dir / 'summary.json').is_file():
                raise BatchError('installed_dispatch_refused')
            return json.loads((output_dir / 'summary.json').read_bytes())

        result = canary.run_canary(self.revision, batch=installed_batch)
        self.assertTrue(result['passed'], result)
        self.assertTrue(result['checks']['batch_both_intents_preserved'])
        self.assertTrue(result['checks']['batch_mixed_hold_accounted'])
        self.assertTrue(result['checks']['batch_repeat_output_refused'])
        self.assertTrue(result['checks']['batch_refs_unchanged'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(any(self.destination.rglob('__pycache__')))

    def test_ambient_python_and_git_code_is_not_loaded(self):
        from test_merge_conflict_batch import BareFixture
        receipt = self.install()
        hostile = self.root / 'hostile'
        hostile.mkdir()
        marker = self.root / 'ambient-code-ran'
        bait = 'from pathlib import Path\nPath(' + repr(str(marker)) + ').touch()\nraise RuntimeError("ambient")\n'
        for name in ('sitecustomize.py', 'json.py', 'merge_conflict_candidate.py', 'bounded_process.py'):
            (hostile / name).write_text(bait)
        fake_git = hostile / 'git'
        fake_git.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\nexit 99\n')
        fake_git.chmod(0o700)
        env = {**os.environ, 'PYTHONPATH': str(hostile), 'PYTHONHOME': str(hostile),
               'PATH': str(hostile), 'GIT_CONFIG_GLOBAL': str(hostile / 'config')}
        store = BareFixture(self.root / 'objects.git')
        target = store.target('actual')
        result = self.invoke(receipt, 'candidate', '--repo', store.path, '--head', target['head'],
                             '--base', target['base'], '--allow-path', 'src/options.json',
                             '--output', self.root / 'candidate.json',
                             cwd=hostile, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(marker.exists())
        self.assertNotIn(b'ambient', result.stdout + result.stderr)
        candidate = json.loads((self.root / 'candidate.json').read_bytes())
        self.assertEqual(json.loads(candidate['candidate_files'][0]['content']),
                         {'left': 2, 'right': 3, 'private': 'source-only-sentinel'})

    def test_installed_clean_native_candidate_is_success(self):
        from test_merge_conflict_batch import BareFixture
        receipt = self.install()
        store = BareFixture(self.root / 'objects.git')
        target = store.target('native')
        output = self.root / 'native.json'
        result = self.invoke(receipt, 'candidate', '--repo', store.path, '--head', target['head'],
                             '--base', target['head'], '--output', output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        candidate = json.loads(output.read_bytes())
        self.assertEqual(candidate['disposition'], 'native_candidate_tree')
        self.assertEqual(candidate['candidate_files'], [])
        self.assertFalse(candidate['write_authorized'])

    def test_installed_assembly_binds_candidate_and_preserves_refs_and_index(self):
        from test_merge_conflict_batch import BareFixture
        receipt = self.install()
        store = BareFixture(self.root / 'objects.git')
        target = store.target('assembly')
        proposal = self.root / 'candidate.json'
        generated = self.invoke(receipt, 'candidate', '--repo', store.path,
                                '--head', target['head'], '--base', target['base'],
                                '--allow-path', 'src/options.json', '--output', proposal)
        self.assertEqual(generated.returncode, 0, generated.stdout + generated.stderr)
        raw = proposal.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        output = self.root / 'assembled.json'
        refs = store.git('show-ref')
        index = store.path / 'index'
        index.write_bytes(b'existing index must remain untouched')

        def assemble(path, expected_digest=digest):
            return self.invoke(receipt, 'assemble', '--repo', store.path,
                               '--head', target['head'], '--base', target['base'],
                               '--allow-path', 'src/options.json', '--candidate', proposal,
                               '--candidate-sha256', expected_digest, '--output', path)

        result = assemble(output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['disposition'], 'assembled')
        report = json.loads(output.read_bytes())
        self.assertEqual(report['disposition'], 'assembled')
        self.assertEqual(report['candidate_sha256'], digest)
        self.assertEqual(json.loads(store.git('show', report['assembled_tree_sha'] + ':src/options.json')),
                         {'left': 2, 'right': 3, 'private': 'source-only-sentinel'})
        self.assertTrue(report['requires_independent_verification'])
        for name in ('write_authorized', 'merge_authorized', 'consumer_suite_verified',
                     'sandbox_qualified', 'evidence_authenticated'):
            self.assertIs(report[name], False)
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b'source-only-sentinel', output.read_bytes() + result.stdout)
        original = output.read_bytes()
        self.assertEqual(assemble(output).returncode, 2)
        self.assertEqual(output.read_bytes(), original)
        rejected = self.root / 'rejected.json'
        self.assertEqual(assemble(rejected, '0' * 64).returncode, 2)
        self.assertFalse(rejected.exists())
        alias = self.root / 'linked-parent'
        alias.symlink_to(self.root, target_is_directory=True)
        self.assertEqual(assemble(alias / 'linked-output.json').returncode, 2)
        self.assertFalse((self.root / 'linked-output.json').exists())
        self.assertEqual(proposal.read_bytes(), raw)
        self.assertEqual(store.git('show-ref'), refs)
        self.assertEqual(index.read_bytes(), b'existing index must remain untouched')

    def test_source_revision_and_working_bytes_are_required(self):
        for revision in ('main', 'a' * 39, 'f' * 40):
            with self.subTest(revision=revision), self.assertRaises(installer.InstallError):
                self.install(revision=revision)
            self.assertFalse(self.destination.exists())
        (self.source / 'scripts/merge_conflict_repair.py').write_text('raise RuntimeError("substitution")\n')
        with self.assertRaises(installer.InstallError):
            self.install()
        self.assertFalse(self.destination.exists())

    def test_source_symlink_and_wrong_git_root_are_refused(self):
        path = self.source / 'scripts/integration_baseline.py'
        raw = path.read_bytes()
        outside = self.root / 'outside.py'
        outside.write_bytes(raw)
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaises(installer.InstallError):
            self.install()
        path.unlink()
        path.write_bytes(raw)
        with self.assertRaises(installer.InstallError):
            self.install(source_root=self.source / 'scripts')
        self.assertFalse(self.destination.exists())

    def test_destination_escape_link_and_nonexclusive_parent_are_refused(self):
        linked = self.root / 'linked'
        linked.symlink_to(self.root, target_is_directory=True)
        public = self.root / 'public'
        public.mkdir(mode=0o777)
        public.chmod(0o777)
        for destination in (self.source / 'nested', Path(str(self.root) + '/../escape'),
                            linked / 'installed', public / 'installed', Path('relative')):
            with self.subTest(destination=str(destination)), self.assertRaises(installer.InstallError):
                self.install(destination=destination)
        self.assertFalse(self.destination.exists())

    def test_partial_installation_is_removed_without_touching_neighbours(self):
        sentinel = self.root / 'keep'
        sentinel.write_text('unrelated')
        original = installer._write_file
        count = 0

        def failed(*args, **kwargs):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError('private failure body')
            return original(*args, **kwargs)

        with patch.object(installer, '_write_file', failed), self.assertRaises(installer.InstallError):
            self.install()
        self.assertEqual(count, 2)
        self.assertFalse(self.destination.exists())
        self.assertEqual(sentinel.read_text(), 'unrelated')

    def test_early_directory_open_failures_remove_only_created_empty_directories(self):
        original = os.open
        sentinel = self.root / 'keep'
        sentinel.write_text('unrelated')
        for stage in ('destination', 'scripts'):
            attempted = []

            def failed(name, *args, **kwargs):
                target = self.destination if stage == 'destination' else self.destination / 'scripts'
                expected = self.destination.name if stage == 'destination' else 'scripts'
                if name == expected and 'dir_fd' in kwargs and target.is_dir():
                    attempted.append(stage)
                    raise OSError('private native open failure')
                return original(name, *args, **kwargs)

            with self.subTest(stage=stage), patch.object(os, 'open', failed):
                with self.assertRaises(installer.InstallError):
                    self.install()
            self.assertEqual(attempted, [stage])
            self.assertFalse(self.destination.exists(), stage)
            self.assertEqual(sentinel.read_text(), 'unrelated')

    def test_cleanup_refuses_a_substituted_destination(self):
        original = os.open
        retained = self.root / 'original-directory'

        def substituted(name, *args, **kwargs):
            if name == self.destination.name and 'dir_fd' in kwargs and self.destination.is_dir():
                self.destination.rename(retained)
                self.destination.mkdir()
                (self.destination / 'unrelated').write_text('preserve')
                raise OSError('private replacement')
            return original(name, *args, **kwargs)

        with patch.object(os, 'open', substituted):
            with self.assertRaisesRegex(installer.InstallError, '^installation_cleanup_failed$'):
                self.install()
        self.assertEqual((self.destination / 'unrelated').read_text(), 'preserve')
        self.assertTrue(retained.is_dir())

    def test_manifest_external_digest_is_required_and_cannot_be_replaced(self):
        receipt = self.install()
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(self.destination, '0' * 64)
        result = subprocess.run([sys.executable, '-I', '-S', '-B',
                                 str(self.destination / 'scripts/merge_conflict_launch.py'), 'batch'],
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b'Traceback', result.stderr)
        digest = self.change_manifest(lambda value: value.update(source_revision='0' * 40))
        self.assertNotEqual(digest, receipt['manifest_sha256'])
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(self.destination, receipt['manifest_sha256'])

    def test_manifest_shape_bounds_and_false_authority_are_strict(self):
        for name, change in (
            ('unknown', lambda value: value.update(unexpected=True)),
            ('authority', lambda value: value['authority'].update(write_authorized=True)),
            ('bool_version', lambda value: value.update(schema_version=True)),
            ('escape', lambda value: value['files'].update({'../outside.py': {}})),
            ('missing', lambda value: value['files'].pop('scripts/integration_baseline.py')),
        ):
            with self.subTest(name=name):
                self.destination = self.root / name
                self.install()
                digest = self.change_manifest(change)
                with self.assertRaises(launcher.InstallError):
                    launcher.verify_installation(self.destination, digest)
        path = self.destination / 'installation.json'
        for raw in (b'{"schema_version":1,"schema_version":1}', b'{}' * 10000, b'\xff', b'NaN'):
            path.chmod(0o600)
            path.write_bytes(raw)
            path.chmod(0o400)
            with self.subTest(raw=raw[:30]), self.assertRaises(launcher.InstallError):
                launcher.verify_installation(self.destination, hashlib.sha256(raw).hexdigest())

    def test_changed_extra_linked_or_oversized_payload_is_refused(self):
        receipt = self.install()
        path = self.destination / 'scripts/merge_conflict_candidate.py'
        raw = path.read_bytes()
        for replacement in (b'raise RuntimeError("private source")\n', b'x' * (launcher.MAX_FILE_BYTES + 1)):
            path.chmod(0o600)
            path.write_bytes(replacement)
            path.chmod(0o400)
            with self.assertRaises(launcher.InstallError):
                launcher.verify_installation(self.destination, receipt['manifest_sha256'])
        path.unlink()
        original = self.source / 'scripts/merge_conflict_candidate.py'
        path.symlink_to(original)
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(self.destination, receipt['manifest_sha256'])
        path.unlink()
        path.write_bytes(raw)
        path.chmod(0o400)
        extra = self.destination / 'scripts/sitecustomize.py'
        extra.write_text('raise RuntimeError("unexpected")\n')
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(self.destination, receipt['manifest_sha256'])
        extra.unlink()
        os.link(path, self.root / 'linked-payload')
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(self.destination, receipt['manifest_sha256'])

    def test_runtime_identity_drift_is_refused_before_candidate_dispatch(self):
        for kind in ('python', 'git'):
            with self.subTest(kind=kind):
                self.destination = self.root / ('runtime-' + kind)
                receipt = self.install()
                receipt['manifest_sha256'] = self.change_manifest(
                    lambda value: value['runtime'][kind].update(sha256='0' * 64))
                output = self.root / (kind + '-candidate.json')
                result = self.invoke(receipt, 'candidate', '--repo', self.root / 'absent.git',
                                     '--head', 'a' * 40, '--base', 'b' * 40, '--output', output)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'runtime_identity_mismatch', result.stdout)
                self.assertFalse(output.exists())

    def test_writable_runtime_directory_and_unsupported_git_are_refused(self):
        native = self.root / 'native'
        native.mkdir()
        selected = native / 'git'
        shutil.copyfile(self.git_path, selected)
        selected.chmod(0o755)
        native.chmod(0o777)
        with self.assertRaises(installer.InstallError):
            self.install(git_path=selected)
        self.assertFalse(self.destination.exists())
        native.chmod(0o700)
        for raw in (b'git version 2.37.9\n', b'not a supported native Git version\n'):
            with self.subTest(raw=raw), patch.object(installer.bounded_process, 'run_bounded', return_value=raw):
                with self.assertRaises(installer.InstallError):
                    self.install()
        self.assertFalse(self.destination.exists())

    def test_launcher_requires_isolation_and_site_disabled(self):
        receipt = self.install()
        path = self.destination / 'scripts/merge_conflict_launch.py'
        for flags in ([], ['-I'], ['-I', '-S']):
            result = subprocess.run([sys.executable, *flags, str(path),
                                     '--installation-sha256', receipt['manifest_sha256'], 'batch'],
                                    capture_output=True, timeout=10)
            with self.subTest(flags=flags):
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'isolated_python_required', result.stdout)

    def test_installed_directory_cannot_be_an_output_or_relocation_symlink(self):
        receipt = self.install()
        result = self.invoke(receipt, 'candidate', '--repo', self.root / 'absent.git',
                             '--head', 'a' * 40, '--base', 'b' * 40,
                             '--output', self.destination / 'new.json')
        self.assertEqual(result.returncode, 2)
        self.assertIn(b'unsafe_output_location', result.stdout)
        self.assertFalse((self.destination / 'new.json').exists())
        alias = self.root / 'installation-link'
        alias.symlink_to(self.destination, target_is_directory=True)
        with self.assertRaises(launcher.InstallError):
            launcher.verify_installation(alias, receipt['manifest_sha256'])

    def test_fixed_diagnostics_do_not_echo_private_input(self):
        receipt = self.install()
        private = 'private-customer-project-sentinel'
        result = self.invoke(receipt, 'batch', '--unknown', private)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(private.encode(), result.stdout + result.stderr)
        self.assertNotIn(b'Traceback', result.stdout + result.stderr)

    def test_installed_canary_reuses_oracles_and_releases_installation(self):
        with patch.object(canary, '__file__', str(self.source / 'scripts/merge_conflict_canary.py')):
            report = canary.run_installed_canary(self.revision)
        self.assertTrue(report['passed'], report)
        self.assertTrue(report['installed_form_verified'])
        self.assertTrue(report['installation_released'])
        self.assertEqual(report['installed_batch_invocations'], 3)
        self.assertEqual(report['installed_assembly_invocations'], 2)
        self.assertEqual(report['installation_payload_files'], 7)
        self.assertFalse(report['write_authorized'])

    def test_workflow_and_canary_bind_installed_implementation(self):
        root = Path(installer.__file__).absolute().parents[1]
        text = (root / '.github/workflows/merge-conflict-qualification.yml').read_text()
        self.assertIn('test_merge_conflict_install.py -v', text)
        self.assertIn('test_merge_conflict_verify.py -v', text)
        self.assertIn('--installed-form', text)
        for path in ('scripts/merge_conflict_install.py', 'scripts/merge_conflict_launch.py',
                     'scripts/bounded_process.py', 'tests/test_merge_conflict_install.py',
                     'scripts/merge_conflict_verify.py', 'tests/test_merge_conflict_verify.py'):
            self.assertIn(path, canary.SOURCE_PATHS)


if __name__ == '__main__':
    unittest.main()
