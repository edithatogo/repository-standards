import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from runtime_isolation_canary import IMAGE, FIXTURE_FIELDS, CanaryError, docker_args, check_probe, cleanup, run_container, make_fixture, verify_image


class RuntimeCanaryTests(unittest.TestCase):
    def test_exact_image_platform_and_config_identity_required(self):
        def command(args, **kw):
            return b'sha256:f4a31709c79ea38eafccf1234211e87d36625b5f9752d3df28319b43b48c0f23 linux amd64\n'
        self.assertTrue(verify_image(command=command))
        with self.assertRaises(CanaryError):
            verify_image(command=lambda *a, **k: b'sha256:' + b'0'*64 + b' linux amd64\n')

    def test_fixture_wheel_digests_are_bound_and_negative_locks_differ(self):
        import hashlib
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'input'
            make_fixture(root, Path(directory) / 'host-only-sentinel')
            lines = (root / 'complete.lock').read_text().splitlines()
            self.assertEqual(len(lines), 2)
            for wheel in (root / 'wheels').iterdir():
                self.assertIn(hashlib.sha256(wheel.read_bytes()).hexdigest(), '\n'.join(lines))
            self.assertEqual((root / 'missing.lock').read_text().splitlines(), lines[:1])
            self.assertTrue((root / 'wrong.lock').read_text().rstrip().endswith('0'*64))

    def test_fixed_read_only_offline_flags(self):
        with TemporaryDirectory() as directory:
            args = docker_args('f06-runtime-' + 'a' * 32, Path(directory), 'probe')
        for expected in ('--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
                         '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=64',
                         '--memory=1g', '--memory-swap=1g', '--cpus=1', '--ipc=none', IMAGE):
            self.assertIn(expected, args)
        self.assertIn('readonly', args[args.index('--mount') + 1])
        self.assertEqual(args[-1], 'probe')
        self.assertNotIn('--privileged', args)

    def test_rejects_arbitrary_name_mode_or_path(self):
        with TemporaryDirectory() as directory:
            for name, root, mode in [('unsafe', Path(directory), 'probe'), ('f06-runtime-'+'a'*32, Path(directory), 'sh'),
                                     ('f06-runtime-'+'a'*32, Path('/'), 'probe')]:
                with self.subTest(name=name, root=root, mode=mode), self.assertRaises(CanaryError):
                    docker_args(name, root, mode)

    def test_every_native_boundary_required(self):
        valid = dict.fromkeys(FIXTURE_FIELDS, True)
        self.assertTrue(check_probe(valid))
        for key in FIXTURE_FIELDS:
            with self.subTest(key=key), self.assertRaises(CanaryError):
                check_probe(dict(valid, **{key: False}))
        with self.assertRaises(CanaryError):
            check_probe(dict(valid, arbitrary=True))
        with self.assertRaises(CanaryError):
            check_probe(dict(valid, nonroot=1))

    def test_cleanup_requires_removal_and_independent_absence(self):
        calls = []
        def command(args, **kw):
            calls.append(args)
            return b''
        cleanup('a'*64, command=command)
        self.assertEqual(calls[0], ['rm', '-f', 'a'*64])
        self.assertEqual(calls[1], ['ps', '-aq', '--no-trunc', '--filter', 'id='+'a'*64])
        def still_present(args, **kw):
            return b'a'*64 if args[0] == 'ps' else b''
        with self.assertRaises(CanaryError):
            cleanup('a'*64, command=still_present)
        with self.assertRaises(CanaryError):
            cleanup('not-an-id', command=command)

    def test_probe_failure_still_cleans_owned_container(self):
        calls = []
        def command(args, **kw):
            calls.append(args)
            if args[0] == 'create':
                return b'a'*64
            if args[0] == 'start':
                raise CanaryError('native_command_failed')
            return b''
        with TemporaryDirectory() as directory, self.assertRaises(CanaryError):
            run_container(Path(directory), 'probe', command=command)
        self.assertEqual(calls[-2][0], 'rm')
        self.assertEqual(calls[-1][0], 'ps')

    def test_timeout_probe_requires_actual_timeout(self):
        def command(args, **kw):
            if args[0] == 'create':
                return b'a'*64
            if args[0] == 'start':
                return b'unexpected completion'
            return b''
        with TemporaryDirectory() as directory, self.assertRaises(CanaryError):
            run_container(Path(directory), 'timeout', command=command)
        def timed(args, **kw):
            if args[0] == 'create':
                return b'a'*64
            if args[0] == 'start':
                raise subprocess.TimeoutExpired(args, 5, output=b'READY\n')
            if args[0] == 'inspect':
                return b'true\n'
            return b''
        with TemporaryDirectory() as directory:
            self.assertEqual(run_container(Path(directory), 'timeout', command=timed), {'timed_out': True, 'cleanup_verified': True})

    def test_timeout_not_misclassified_as_arbitrary_failure(self):
        def command(args, **kw):
            if args[0] == 'create':
                return b'a'*64
            if args[0] == 'start':
                raise CanaryError('native_command_failed')
            return b''
        with TemporaryDirectory() as directory, self.assertRaises(CanaryError):
            run_container(Path(directory), 'timeout', command=command)
