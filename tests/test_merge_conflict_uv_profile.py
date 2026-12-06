"""The uv profile reuses the fixed supervisor, not a new execution service."""
import copy
import hashlib
import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import merge_conflict_external_check as external
import merge_conflict_uv_canary as uv
from test_merge_conflict_external_check import DockerFixture


class UvDocker(DockerFixture):
    def __call__(self, args, **kwargs):
        if args[0] == 'create':
            result = super().__call__(args, **kwargs)
            self.item['Config']['Cmd'] = ['-I', '-S', '-B', '/check.py', '--inside']
            return result
        if args[0] == 'start':
            self.calls.append(args)
            self.item['State'].update(Status='exited', Running=False)
            if stat.S_IMODE((self.view / 'uv').stat().st_mode) != 0o555:
                raise AssertionError('binary not executable read-only')
            raw = (self.view / 'inputs.json').read_bytes()
            manifest = json.loads(raw)
            return json.dumps({'schema_version': 1, 'tree_sha': manifest['tree_sha'],
                               'manifest_sha256': external.sha(raw),
                               'check_source_sha256': manifest['check_source_sha256'],
                               'checks': dict.fromkeys(uv.CHECKS, True),
                               'controls': dict.fromkeys(uv.CONTROLS, True),
                               'toolchain': {'python': '3.15.2', 'uv': uv.VERSION},
                               'lockfile_sha256': 'a' * 64, 'failure': None}).encode()
        return super().__call__(args, **kwargs)


class UvProfileTests(unittest.TestCase):
    def setUp(self):
        binary = b'fixture tool bytes'
        for key, value in [('BINARY_SIZE', len(binary)), ('BINARY_SHA256', hashlib.sha256(binary).hexdigest())]:
            context = patch.object(uv, key, value)
            context.start()
            self.addCleanup(context.stop)
        self.snapshot = uv.build_snapshot(binary)
        self.checker = (external.ROOT / uv.CHECKER).read_bytes()

    def test_profile_reuses_containment_and_fixed_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = external.container_args('merge-check-fixed', 'a' * 32, root / 'view',
                                           root / 'check.py', profile='uv')
            self.assertEqual(args[-8:], ['--entrypoint', 'python', uv.IMAGE, '-I', '-S', '-B', '/check.py', '--inside'])
            self.assertEqual(args.count('--mount'), 2)
            for flag in ('--network=none', '--read-only', '--pull=never', '--cap-drop=ALL',
                         '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=32',
                         '--memory=256m', '--memory-swap=256m', '--cpus=1', '--log-driver=none'):
                self.assertIn(flag, args)
            with self.assertRaises(external.ExternalCheckError):
                external.container_args('merge-check-fixed', 'a' * 32, root / 'view', root / 'check.py',
                                        profile='uv', deadline=True)

    def test_fixed_profile_and_owned_cleanup(self):
        docker = UvDocker()
        result = external.execute(self.snapshot, self.checker, command=docker, profile='uv')
        self.assertTrue(uv.qualify_outcome(result, self.snapshot['tree_sha']))
        self.assertIsNone(docker.item)
        self.assertEqual(sum(args[0] == 'start' for args in docker.calls), 1)

    def test_changed_fixture_binary_or_checker_rejected_before_docker(self):
        for name in ('uv', 'after.toml'):
            changed = copy.deepcopy(self.snapshot)
            changed['contents'][name] = b'foreign'
            docker = UvDocker()
            with self.assertRaises(external.ExternalCheckError):
                external.execute(changed, self.checker, command=docker, profile='uv')
            self.assertEqual(docker.calls, [])
        docker = UvDocker()
        with self.assertRaises(external.ExternalCheckError):
            external.execute(self.snapshot, b'foreign checker', command=docker, profile='uv')
        self.assertEqual(docker.calls, [])

    def test_receipt_does_not_accept_wrong_runtime_or_missing_controls(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        report = {**expected, 'schema_version': 1, 'checks': dict.fromkeys(uv.CHECKS, True),
                  'controls': dict.fromkeys(uv.CONTROLS, True),
                  'toolchain': {'python': '3.15.2', 'uv': uv.VERSION}, 'lockfile_sha256': 'd' * 64, 'failure': None}
        self.assertEqual(external.verify_report(report, expected, profile='uv'), report['checks'])
        with self.assertRaises(external.ExternalCheckError):
            external.verify_report(report, expected)
        for changed in ({**report, 'toolchain': {'python': '3.13.5', 'uv': uv.VERSION}},
                        {**report, 'controls': {**report['controls'], 'network_denied': False}}):
            with self.assertRaises(external.ExternalCheckError):
                external.verify_report(changed, expected, profile='uv')


    def test_failed_receipt_requires_exact_failure_union_and_cannot_pass(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        report = {**expected, 'schema_version': 1, 'checks': dict.fromkeys(uv.CHECKS, False),
                  'controls': dict.fromkeys(uv.CONTROLS, True),
                  'toolchain': None, 'lockfile_sha256': None, 'failure': 'locked_sync_failed'}
        self.assertEqual(external.verify_report(report, expected, profile='uv'), report['checks'])
        self.assertFalse(uv.qualify_outcome(report, expected['tree_sha']))
        for change in ({'failure': 'raw provider text'}, {'failure': ['locked_sync_failed']},
                       {'checks': {**report['checks'], uv.CHECKS[0]: True}},
                       {'toolchain': {'python': '3.15.2', 'uv': uv.VERSION}},
                       {'lockfile_sha256': 'd' * 64}, {'failure': 'container_controls'}):
            with self.subTest(change=change), self.assertRaises(external.ExternalCheckError):
                external.verify_report({**report, **change}, expected, profile='uv')


if __name__ == '__main__':
    unittest.main()
