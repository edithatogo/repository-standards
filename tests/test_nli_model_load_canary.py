"""Controller failure and cleanup tests; no Docker daemon or model is executed."""

import copy
import json
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout

import nli_model_load_canary as canary


class LoadCanaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='model-load-controller-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.parent = self.root / 'private'
        self.parent.mkdir(mode=0o700)
        self.assets = self.parent / 'assets'
        self.assets.mkdir(mode=0o700)
        for name in canary.snapshot.verifier.ASSET_NAMES:
            (self.assets / name).write_bytes(b'synthetic bytes; not a real model')
            (self.assets / name).chmod(0o600)
        self.installed = self.root / 'installed'
        self.installed.mkdir()
        (self.installed / 'synthetic.txt').write_text('not an installed runtime')
        self.name = 'nli-load-12345-1'
        self.identifier = 'd' * 64
        self.calls = []
        self.started = False
        self.created = False
        self.owner = 'e' * 32
        self.image_env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'LANG': 'C.UTF-8', 'PYTHON_VERSION': '3.12.16'}
        self.removed = False
        self.existing = False
        self.fail_start = False
        self.fail_cleanup = False
        self.bad_mount = False
        self.mutate_tree = False
        self.lose_create_response = False
        self.wrong_owner = False
        self.wrong_create_id = False
        self.report = {'synthetic': 'only'}
        self.tree = canary.imports.inventory(self.installed)
        verifier = patch('nli_model_load_probe.verify_report', return_value=True)
        self.verify = verifier.start()
        self.addCleanup(verifier.stop)
        owner = patch.object(canary.secrets, 'token_hex', return_value=self.owner)
        owner.start()
        self.addCleanup(owner.stop)

    def inspect(self):
        mounts = [(self.installed, '/installed'), (self.assets, '/assets'),
                  (canary.LOCK, '/app/tooling/nli-runtime-candidate.lock'),
                  (canary.MANIFEST, '/app/tooling/integration-model.sha256')]
        mounts += [(canary.ROOT / 'scripts' / name, '/app/scripts/' + name) for name in canary.CODE_FILES]
        return [{'Id': self.identifier, 'Name': '/' + self.name, 'Image': canary.IMAGE_CONFIG,
                 'HostConfig': {'NetworkMode': 'none', 'ReadonlyRootfs': True, 'Privileged': False,
                                'CapDrop': ['ALL'], 'CapAdd': None, 'SecurityOpt': ['no-new-privileges'],
                                'Memory': 1073741824, 'MemorySwap': 1073741824, 'PidsLimit': 64,
                                'NanoCpus': 1000000000, 'IpcMode': 'none', 'PidMode': '',
                                'LogConfig': {'Type': 'none'},
                                'Tmpfs': {'/tmp': 'rw,noexec,nosuid,nodev,size=128m,mode=1777'}},
                 'Config': {'User': '65534:65534', 'Entrypoint': ['python'],
                            'Cmd': list(canary.CONTAINER_CMD), 'Env': list(canary.CONTAINER_ENV)
                            + [key + '=' + value for key, value in self.image_env.items()], 'Labels': {
                     'repository-standards.nli-load-owner': 'f' * 32 if self.wrong_owner else self.owner}},
                 'State': {'Status': 'exited' if self.started else 'created', 'Running': False,
                           'OOMKilled': False, 'ExitCode': 0, 'Error': ''},
                 'Mounts': [{'Source': str(source), 'Destination': target, 'Type': 'bind', 'RW': self.bad_mount}
                            for source, target in mounts]}]

    def command(self, args, *, timeout=15):
        self.calls.append((args, timeout))
        if args[0] == 'ps':
            return (self.identifier + '\n').encode() if self.existing or (self.created and not self.removed) else b''
        if args[0] == 'image':
            return json.dumps([key + '=' + value for key, value in self.image_env.items()]).encode()
        if args[0] == 'create':
            self.assertEqual(stat.S_IMODE(self.parent.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(self.assets.stat().st_mode), 0o555)
            for path in self.assets.iterdir():
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o444)
            self.created = True
            if self.lose_create_response:
                raise canary.LoadError('native_command_failed')
            if self.wrong_create_id:
                return ('c' * 64 + '\n').encode()
            return (self.identifier + '\n').encode()
        if args[0] == 'inspect':
            if args[1] != self.identifier:
                return json.dumps([{'Id': args[1], 'Name': '/foreign', 'Config': {'Labels': {}}}]).encode()
            return json.dumps(self.inspect()).encode()
        if args[0] == 'start':
            self.started = True
            if self.fail_start:
                raise canary.LoadError('native_command_failed')
            if self.mutate_tree:
                (self.installed / 'synthetic.txt').write_text('changed')
            return json.dumps(self.report).encode()
        if args[0] == 'rm':
            if self.fail_cleanup:
                raise canary.LoadError('native_command_failed')
            self.removed = True
            return (self.identifier + '\n').encode()
        raise AssertionError('Unexpected native operation')

    def load(self):
        return canary.load_snapshot(self.installed, self.assets, self.name, command=self.command)

    def test_only_verified_readonly_view_is_mounted_and_removed_before_success(self):
        result = self.load()
        self.assertTrue(result['container']['removed'])
        self.assertTrue(self.removed)
        self.assertEqual(stat.S_IMODE(self.assets.stat().st_mode), 0o700)
        self.verify.assert_called_once_with(self.report, canary.LOCK.read_bytes(),
                                            canary.MANIFEST.read_bytes(), self.tree)
        create = next(args for args, _ in self.calls if args[0] == 'create')
        self.assertIn('--network=none', create)
        self.assertIn('--log-driver=none', create)
        self.assertNotIn('/var/run/docker.sock', ' '.join(create))
        self.assertNotIn('GH_TOKEN', ' '.join(create))
        self.assertEqual(sum(value == '--mount' for value in create), 7)
        self.assertIn((['start', '--attach', self.identifier], 90), self.calls)
        self.assertEqual(self.calls[-1][0], ['ps', '-aq', '--no-trunc', '--filter', 'id=' + self.identifier])

    def test_timeout_removes_by_exact_id_and_restores_directory_for_owner_cleanup(self):
        self.fail_start = True
        with self.assertRaisesRegex(canary.LoadError, '^native_command_failed$'):
            self.load()
        self.assertTrue(self.removed)
        self.assertEqual(stat.S_IMODE(self.assets.stat().st_mode), 0o700)
        self.verify.assert_not_called()

    def test_bad_actual_mount_prevents_start_and_still_cleans_container(self):
        self.bad_mount = True
        with self.assertRaisesRegex(canary.LoadError, '^container_mounts$'):
            self.load()
        self.assertFalse(self.started)
        self.assertTrue(self.removed)

    def test_installed_tree_mutation_cannot_qualify(self):
        self.mutate_tree = True
        with self.assertRaisesRegex(canary.LoadError, '^installed_tree_changed$'):
            self.load()
        self.assertTrue(self.removed)

    def test_failed_cleanup_overrides_success_or_timeout(self):
        for failed_start in (False, True):
            self.created = False
            self.fail_cleanup, self.fail_start = True, failed_start
            with self.subTest(timeout=failed_start), self.assertRaisesRegex(canary.LoadError, '^container_cleanup_failed$'):
                self.load()
            self.assertEqual(stat.S_IMODE(self.assets.stat().st_mode), 0o700)

    def test_existing_name_is_not_started_or_removed(self):
        self.existing = True
        with self.assertRaisesRegex(canary.LoadError, '^container_name_in_use$'):
            self.load()
        self.assertFalse(self.started)
        self.assertFalse(self.removed)

    def test_mount_alias_or_delimiter_is_rejected(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.assets, target_is_directory=True)
        for path in (alias, self.root / 'comma,path', self.assets / '..'):
            with self.subTest(path=path), self.assertRaises((ValueError, OSError)):
                canary.docker_args(self.name, self.installed, path, self.owner)

    def test_lost_create_response_recovers_owned_id_and_cleans_before_release(self):
        self.lose_create_response = True
        with self.assertRaisesRegex(canary.LoadError, '^native_command_failed$'):
            self.load()
        self.assertTrue(self.removed)
        self.assertFalse(self.started)
        self.assertIn((['rm', '-f', self.identifier], 15), self.calls)

    def test_lost_create_response_cannot_remove_another_owners_container(self):
        self.lose_create_response, self.wrong_owner = True, True
        with self.assertRaisesRegex(canary.LoadError, '^container_cleanup_failed$'):
            self.load()
        self.assertFalse(self.removed)
        self.assertFalse(any(args[0] == 'rm' for args, _ in self.calls))

    def test_wrong_valid_id_is_not_removed_before_ownership_verification(self):
        self.wrong_create_id = True
        with self.assertRaisesRegex(canary.LoadError, '^container_ownership$'):
            self.load()
        self.assertTrue(self.removed)
        self.assertFalse(self.started)
        self.assertNotIn((['rm', '-f', 'c' * 64], 15), self.calls)

    def test_all_native_output_is_bounded_during_capture(self):
        with patch.object(canary.bounded_process, 'run_bounded', return_value=b'{}') as runner:
            self.assertEqual(canary.native(['inspect', self.identifier]), b'{}')
        kwargs = runner.call_args.kwargs
        self.assertEqual(kwargs['limit'], 32768)
        self.assertEqual(kwargs['timeout'], 15)
        self.assertEqual(set(kwargs['env']), {'PATH', 'HOME', 'LANG'})

    def test_duplicate_nonfinite_and_oversized_native_json_are_rejected(self):
        for raw in (b'{"id":1,"id":2}', b'{"x":NaN}', b' ' * (canary.MAX_REPORT + 1)):
            with self.subTest(raw=raw[:40]), self.assertRaises(canary.LoadError):
                canary._json(raw)

    def test_cli_bounds_only_its_receipt_and_never_writes_oversized_details(self):
        result = canary._receipt('a' * 40)
        result['source_files_sha256'] = {'private': 'not-public' * canary.MAX_REPORT}
        result['model_retained'] = True
        out = io.StringIO()
        argv = ['--revision', 'a' * 40, '--temp-parent', str(self.parent),
                '--installed', str(self.installed), '--container-name', self.name]
        with patch.object(canary, 'run', return_value=result), redirect_stdout(out):
            self.assertEqual(canary.main(argv), 2)
        self.assertLessEqual(len(out.getvalue().encode()), canary.MAX_REPORT)
        receipt = json.loads(out.getvalue())
        self.assertEqual(receipt['reason'], 'report_size')
        self.assertTrue(receipt['model_retained'])
        self.assertFalse(receipt['load_only_qualified'])
        self.assertNotIn('not-public', out.getvalue())
        boundary = canary._receipt('a' * 40)
        boundary['reason'] = ''
        boundary['reason'] = 'x' * (canary.MAX_REPORT - len(canary.snapshot.canonical_json(boundary)))
        self.assertEqual(len(canary.snapshot.canonical_json(boundary)), canary.MAX_REPORT)
        exact = io.StringIO()
        with patch.object(canary, 'run', return_value=boundary), redirect_stdout(exact):
            self.assertEqual(canary.main(argv), 2)
        self.assertLessEqual(len(exact.getvalue().encode()), canary.MAX_REPORT)
        self.assertEqual(json.loads(exact.getvalue())['reason'], 'report_size')

    def test_actual_host_controls_and_exit_are_mandatory(self):
        original = self.inspect()
        for key, value in (('Memory', 2**31), ('Privileged', True), ('NetworkMode', 'bridge'),
                           ('ReadonlyRootfs', False), ('SecurityOpt', []), ('CapAdd', ['SYS_ADMIN']),
                           ('PidMode', 'host'), ('PidsLimit', True), ('NanoCpus', 0)):
            changed = copy.deepcopy(original)
            changed[0]['HostConfig'][key] = value
            with self.subTest(key=key), self.assertRaises(canary.LoadError):
                canary._check_container(changed, identifier=self.identifier, name=self.name,
                                       owner=self.owner, installed=self.installed, assets=self.assets,
                                       image_env=self.image_env, completed=False)
        self.started = True
        for key, value in (('ExitCode', 1), ('ExitCode', False), ('OOMKilled', True), ('Running', True)):
            changed = self.inspect()
            changed[0]['State'][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(canary.LoadError):
                canary._check_container(changed, identifier=self.identifier, name=self.name,
                                       owner=self.owner, installed=self.installed, assets=self.assets,
                                       image_env=self.image_env, completed=True)

    def test_actual_entrypoint_argv_and_environment_cannot_forge_a_probe(self):
        original = self.inspect()
        for key, value in (('Entrypoint', ['sh']), ('Cmd', ['-c', 'print("forged")']),
                           ('Env', list(canary.CONTAINER_ENV) + ['GH_TOKEN=synthetic-secret']),
                           ('Env', original[0]['Config']['Env'] + ['LD_PRELOAD=/installed/injected.so']),
                           ('Env', [row for row in canary.CONTAINER_ENV if not row.startswith('HF_HUB_OFFLINE=')]),
                           ('Env', list(canary.CONTAINER_ENV) + ['HOME=/source'])):
            changed = copy.deepcopy(original)
            changed[0]['Config'][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(canary.LoadError, '^container_command_or_environment$'):
                canary._check_container(changed, identifier=self.identifier, name=self.name,
                                       owner=self.owner, installed=self.installed, assets=self.assets,
                                       image_env=self.image_env, completed=False)


if __name__ == '__main__':
    unittest.main()
