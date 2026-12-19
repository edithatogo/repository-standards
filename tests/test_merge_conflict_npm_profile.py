"""Synthetic Node profile must reuse the existing restricted container boundary."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import merge_conflict_external_check as external
import merge_conflict_npm_canary as npm
from test_merge_conflict_external_check import DockerFixture


class NpmDocker(DockerFixture):
    """Protocol fake only; cannot establish actual execution or isolation."""
    def __init__(self, *, extra_env=None, wrong_version=False, control_mutation=None):
        super().__init__()
        self.extra_env, self.wrong_version = extra_env, wrong_version
        self.control_mutation = control_mutation

    def __call__(self, args, **kwargs):
        if args[:2] == ['image', 'inspect']:
            self.calls.append(args)
            return json.dumps({'Id': self.image_id, 'RepoDigests': [npm.IMAGE],
                               'Config': {'Env': ['PATH=/usr/bin', 'NODE_VERSION=24.2.0',
                                                  'YARN_VERSION=1.22.22']}}).encode()
        if args[0] == 'create':
            result = super().__call__(args, **kwargs)
            self.item['Config'].update(Env=['PATH=/usr/bin', 'NODE_VERSION=24.2.0',
                                            'YARN_VERSION=1.22.22', 'HOME=/tmp', 'TMPDIR=/tmp'],
                                       Entrypoint=['node'], Cmd=['/check.cjs'])
            if self.extra_env:
                self.item['Config']['Env'].append(self.extra_env)
            if self.control_mutation:
                self.control_mutation(self.item)
            return result
        if args[0] == 'start':
            self.calls.append(args)
            self.item['State'].update(Status='exited', Running=False)
            raw = (self.view / 'inputs.json').read_bytes()
            manifest = json.loads(raw)
            return json.dumps({'schema_version': 1, 'tree_sha': manifest['tree_sha'],
                               'manifest_sha256': external.sha(raw),
                               'check_source_sha256': manifest['check_source_sha256'],
                               'checks': dict.fromkeys(npm.CHECKS, True),
                               'controls': dict.fromkeys(npm.CONTROLS, True),
                               'toolchain': {'node': 'v24.3.0' if self.wrong_version else 'v24.2.0',
                                             'npm': '11.4.1'}, 'lockfile_sha256': 'a' * 64}).encode()
        return super().__call__(args, **kwargs)


class NpmProfileTests(unittest.TestCase):
    def test_fixed_profile_has_no_general_command_or_write_mount(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = external.container_args('merge-check-fixed', 'a' * 32, root / 'view',
                                           root / 'check.cjs', profile='npm')
            self.assertEqual(args[-4:], ['--entrypoint', 'node', npm.IMAGE, '/check.cjs'])
            self.assertEqual(args.count('--mount'), 2)
            self.assertIn('type=bind,src=' + str(root / 'check.cjs') + ',dst=/check.cjs,readonly', args)
            for flag in ('--network=none', '--read-only', '--cap-drop=ALL', '--pull=never',
                         '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=32',
                         '--memory=256m', '--memory-swap=256m', '--cpus=1', '--log-driver=none'):
                self.assertIn(flag, args)
            for profile, deadline in [('shell', False), ('npm', True)]:
                with self.assertRaises(external.ExternalCheckError):
                    external.container_args('merge-check-fixed', 'a' * 32, root / 'view',
                                            root / 'check.cjs', profile=profile, deadline=deadline)

    def test_fake_protocol_reuses_supervisor_and_cleanup_without_authority(self):
        checker = (external.ROOT / npm.CHECKER).read_bytes()
        snapshot = npm.build_snapshot()
        docker = NpmDocker()
        report = external.execute(snapshot, checker, command=docker, profile='npm')
        self.assertTrue(npm.qualify_outcome(report, snapshot['tree_sha']))
        self.assertEqual(sum(args[0] == 'create' for args in docker.calls), 1)
        self.assertEqual(sum(args[0] == 'start' for args in docker.calls), 1)
        self.assertEqual(sum(args[0] == 'rm' for args in docker.calls), 1)
        self.assertIsNone(docker.item)

    def test_arbitrary_fixture_and_checker_are_refused_before_docker(self):
        checker = (external.ROOT / npm.CHECKER).read_bytes()
        snapshot = npm.build_snapshot()
        mutated = copy.deepcopy(snapshot)
        mutated['contents']['verify.cjs'] = b'untrusted'
        for data, source in ((mutated, checker), (snapshot, b'arbitrary command')):
            docker = NpmDocker()
            with self.assertRaises(external.ExternalCheckError):
                external.execute(data, source, command=docker, profile='npm')
            self.assertEqual(docker.calls, [])

    def test_changed_runtime_and_boundary_never_qualify(self):
        snapshot, checker = npm.build_snapshot(), (external.ROOT / npm.CHECKER).read_bytes()
        for docker in (NpmDocker(extra_env='NODE_OPTIONS=--require=/tmp/foreign'),
                       NpmDocker(wrong_version=True),
                       NpmDocker(control_mutation=lambda item: item['HostConfig'].update(Privileged=True))):
            with self.subTest(docker=docker):
                with self.assertRaises(external.ExternalCheckError):
                    external.execute(snapshot, checker, command=docker, profile='npm')
                self.assertIsNone(docker.item)

    def test_npm_report_cannot_substitute_for_python_or_omit_controls(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        report = {**expected, 'schema_version': 1, 'checks': dict.fromkeys(npm.CHECKS, True),
                  'controls': dict.fromkeys(npm.CONTROLS, True),
                  'toolchain': {'node': 'v24.2.0', 'npm': '11.4.1'}, 'lockfile_sha256': 'd' * 64}
        self.assertEqual(external.verify_report(report, expected, profile='npm'), report['checks'])
        with self.assertRaises(external.ExternalCheckError):
            external.verify_report(report, expected)
        report['controls']['network_denied'] = False
        with self.assertRaises(external.ExternalCheckError):
            external.verify_report(report, expected, profile='npm')


if __name__ == '__main__':
    unittest.main()
