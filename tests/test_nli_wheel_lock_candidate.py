import hashlib
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from nli_wheel_lock_candidate import LockError, build_lock, parse_pins, verify_resolution


class WheelLockTests(unittest.TestCase):
    def test_committed_candidate_lock_matches_historical_pins(self):
        tooling = Path(__file__).resolve().parents[1] / 'tooling'
        pins = parse_pins((tooling / 'nli-runtime-pins.txt').read_text(encoding='ascii'))
        lock = (tooling / 'nli-runtime-candidate.lock').read_text(encoding='ascii')
        lines = lock.splitlines()
        self.assertEqual(len(lines), 24)
        observed = {}
        for line in lines:
            match = re.fullmatch(r'([a-z0-9-]+)==([0-9][A-Za-z0-9.+!_-]*) --hash=sha256:([0-9a-f]{64})', line)
            self.assertIsNotNone(match)
            self.assertNotIn(match[1], observed)
            observed[match[1]] = match[2]
        self.assertEqual(observed, pins)
        self.assertEqual(list(observed), sorted(observed))

    def fixture(self, root):
        wheel = root / 'fixture_alpha-1.0-py3-none-any.whl'
        wheel.write_bytes(b'fixture')
        sha = hashlib.sha256(b'fixture').hexdigest()
        metadata = {'urls': [{'filename': wheel.name, 'packagetype': 'bdist_wheel', 'yanked': False,
                              'size': 7, 'digests': {'sha256': sha}}]}
        return {'fixture-alpha': '1.0'}, metadata, sha

    def test_pins_are_canonical_unique_and_exact(self):
        self.assertEqual(parse_pins('Fixture_Alpha==1.0\n'), {'fixture-alpha': '1.0'})
        for bad in ('', 'foo>=1.0\n', 'foo==1.0\nFoo==1.0\n', 'foo @ https://example.com\n'):
            with self.subTest(bad=bad), self.assertRaises(LockError):
                parse_pins(bad)

    def test_wheel_bytes_and_published_digest_match(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pins, metadata, sha = self.fixture(root)
            lock, manifest = build_lock(pins, root, lambda *_: metadata)
            self.assertEqual(lock, 'fixture-alpha==1.0 --hash=sha256:' + sha + '\n')
            self.assertEqual(manifest['fixture-alpha']['sha256'], sha)
            self.assertEqual(manifest['fixture-alpha']['bytes'], 7)

    def test_substitution_and_yanked_file_refused(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pins, metadata, _ = self.fixture(root)
            for change in ({'yanked': True}, {'size': 6}, {'digests': {'sha256': '0'*64}}, {'packagetype': 'sdist'}):
                with self.subTest(change=change), self.assertRaises(LockError):
                    build_lock(pins, root, lambda *_: {'urls': [dict(metadata['urls'][0], **change)]})

    def test_extra_missing_and_duplicate_files_refused(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pins, metadata, _ = self.fixture(root)
            (root / 'extra.txt').write_text('extra')
            with self.assertRaises(LockError):
                build_lock(pins, root, lambda *_: metadata)
            (root / 'extra.txt').unlink()
            (root / 'fixture_alpha-1.0-1-py3-none-any.whl').write_bytes(b'fixture')
            with self.assertRaises(LockError):
                build_lock(pins, root, lambda *_: metadata)
        with TemporaryDirectory() as directory, self.assertRaises(LockError):
            build_lock({'foo': '1.0'}, Path(directory), lambda *_: {})

    def test_offline_report_binds_exact_wheel_hash_and_version(self):
        with TemporaryDirectory() as directory:
            pins, metadata, sha = self.fixture(Path(directory))
            _, manifest = build_lock(pins, Path(directory), lambda *_: metadata)
            report = {'install': [{'metadata': {'name': 'fixture-alpha', 'version': '1.0'},
                        'download_info': {'url': 'file:///input/wheels/fixture_alpha-1.0-py3-none-any.whl',
                                          'archive_info': {'hashes': {'sha256': sha}}}}]}
            self.assertTrue(verify_resolution(report, manifest))
            report['install'][0]['metadata']['version'] = '2.0'
            with self.assertRaises(LockError):
                verify_resolution(report, manifest)
            report['install'][0]['metadata']['version'] = '1.0'
            report['install'][0]['download_info']['url'] = 'https://pypi.org/fixture.whl'
            with self.assertRaises(LockError):
                verify_resolution(report, manifest)

    def test_empty_or_duplicate_offline_report_refused(self):
        with TemporaryDirectory() as directory:
            pins, metadata, sha = self.fixture(Path(directory))
            _, manifest = build_lock(pins, Path(directory), lambda *_: metadata)
            with self.assertRaises(LockError):
                verify_resolution({'install': []}, manifest)
            row = {'metadata': {'name': 'fixture-alpha', 'version': '1.0'},
                   'download_info': {'url': 'file:///input/wheels/fixture_alpha-1.0-py3-none-any.whl',
                                     'archive_info': {'hashes': {'sha256': sha}}}}
            with self.assertRaises(LockError):
                verify_resolution({'install': [row, row]}, manifest)
