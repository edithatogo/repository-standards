import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import integration_model_benchmark as benchmark
from integration_model_benchmark import CASES, evaluate, verify_assets, parse_manifest


class IntegrationModelBenchmarkTests(unittest.TestCase):
    def test_always_accepting_model_records_harmful_acceptances(self):
        receipt = evaluate(lambda a, b: 1.0)
        harmful = sum(not case[3] for case in CASES)
        self.assertEqual(receipt['nli']['false_accept'], harmful)
        self.assertEqual(receipt['exact']['false_accept'], 0)
        self.assertFalse(receipt['qualified_for_automated_merge'])
        self.assertEqual(len(receipt['cases']), len(CASES))

    def test_always_abstaining_model_records_missed_safe_cases(self):
        receipt = evaluate(lambda a, b: 0.0)
        self.assertEqual(receipt['nli']['false_accept'], 0)
        self.assertEqual(receipt['nli']['false_reject'], sum(case[3] for case in CASES))
        self.assertFalse(receipt['qualified_for_automated_merge'])

    def test_bad_score_fails_closed(self):
        for value in (float('nan'), float('inf'), -0.1, 1.1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluate(lambda a, b: value)

    def test_unverified_assets_never_load(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                verify_assets(Path(directory))
            (Path(directory) / 'config.json').write_text('{}')
            with self.assertRaises(ValueError):
                verify_assets(Path(directory))

    def test_checksum_manifest_requires_exact_unique_assets(self):
        valid = '\n'.join('a' * 64 + '  ' + name for name in
                          ('config.json', 'model_quint8_avx2.onnx', 'tokenizer.json'))
        self.assertEqual(len(parse_manifest(valid)), 3)
        for bad in (valid + '\n' + 'a' * 64 + '  config.json',
                    valid.replace('tokenizer.json', '../tokenizer.json'),
                    valid.replace('a' * 64, 'invalid', 1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_manifest(bad)


class IntegrationModelAssetSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='synthetic-model-assets-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.directory = self.root / 'parent' / 'assets'
        self.directory.mkdir(parents=True)
        self.expected = {}
        for name in sorted(benchmark.ASSET_NAMES):
            data = b'synthetic asset bytes: ' + name.encode('ascii')
            (self.directory / name).write_bytes(data)
            self.expected[name] = hashlib.sha256(data).hexdigest()
        manifest = self.root / 'manifest.sha256'
        manifest.write_text(''.join(f'{digest}  {name}\n'
                                    for name, digest in self.expected.items()), encoding='ascii')
        patcher = mock.patch.object(benchmark, 'ASSET_MANIFEST', manifest)
        patcher.start()
        self.addCleanup(patcher.stop)

    def rejected(self, directory=None):
        with self.assertRaisesRegex(ValueError, '^unverified model assets$'):
            verify_assets(self.directory if directory is None else directory)

    def test_complete_snapshot_returns_only_existing_asset_digests(self):
        self.assertEqual(verify_assets(self.directory), self.expected)

    def test_unlisted_files_and_directories_are_rejected(self):
        extra = self.directory / 'synthetic-private-extra'
        for directory in (False, True):
            with self.subTest(directory=directory):
                if directory:
                    extra.mkdir()
                else:
                    extra.write_bytes(b'unlisted')
                try:
                    self.rejected()
                finally:
                    extra.rmdir() if directory else extra.unlink()

    def test_missing_and_tampered_assets_have_fixed_diagnostics(self):
        path = self.directory / 'config.json'
        path.unlink()
        self.rejected()
        path.write_bytes(b'synthetic-private-content')
        self.rejected()

    def test_symlinked_root_and_ancestor_are_rejected(self):
        root_link = self.root / 'root-link'
        root_link.symlink_to(self.directory, target_is_directory=True)
        self.rejected(root_link)
        ancestor_link = self.root / 'ancestor-link'
        ancestor_link.symlink_to(self.directory.parent, target_is_directory=True)
        self.rejected(ancestor_link / self.directory.name)

    def test_asset_symlink_and_hardlink_are_rejected(self):
        path = self.directory / 'config.json'
        outside = self.root / 'external-config'
        path.rename(outside)
        path.symlink_to(outside)
        self.rejected()
        path.unlink()
        os.link(outside, path)
        self.rejected()

    def test_nonregular_asset_is_rejected_without_opening_it(self):
        path = self.directory / 'config.json'
        path.unlink()
        path.mkdir()
        self.rejected()
        path.rmdir()
        os.mkfifo(path)
        real_open = os.open

        def forbid_fifo_open(name, flags, *args, **kwargs):
            if name == 'config.json':
                raise AssertionError('a known FIFO must not be opened')
            return real_open(name, flags, *args, **kwargs)

        with mock.patch.object(os, 'open', side_effect=forbid_fifo_open):
            self.rejected()

    def test_oversized_asset_is_rejected_without_reading_contents(self):
        with (self.directory / 'config.json').open('wb') as stream:
            stream.truncate(100_000_001)
        with mock.patch.object(Path, 'read_bytes', side_effect=AssertionError('unbounded read')):
            self.rejected()

    def test_valid_assets_are_verified_without_read_bytes(self):
        with mock.patch.object(Path, 'read_bytes', side_effect=AssertionError('unbounded read')):
            self.assertEqual(verify_assets(self.directory), self.expected)

    def test_file_replacement_between_stat_and_open_is_rejected(self):
        path = self.directory / 'config.json'
        replacement = self.root / 'replacement-config'
        replacement.write_bytes(path.read_bytes())
        real_open = os.open

        def replace_before_open(name, flags, *args, **kwargs):
            if name == 'config.json' and kwargs.get('dir_fd') is not None:
                os.replace(replacement, path)
            return real_open(name, flags, *args, **kwargs)

        with mock.patch.object(os, 'open', side_effect=replace_before_open):
            self.rejected()

    def test_growing_file_is_rejected_after_at_most_original_size_plus_one_bytes(self):
        path = self.directory / 'config.json'
        original = path.stat()
        real_read = os.read
        received = 0

        def grow_during_read(fd, count):
            nonlocal received
            data = real_read(fd, count)
            if os.fstat(fd).st_ino == original.st_ino:
                if not received and data:
                    with path.open('ab') as output:
                        output.write(b'x' * 4096)
                received += len(data)
            return data

        with mock.patch.object(os, 'read', side_effect=grow_during_read):
            self.rejected()
        self.assertGreater(received, 0)
        self.assertLessEqual(received, original.st_size + 1)

    def test_replaced_path_during_read_cannot_hide_behind_open_inode(self):
        path = self.directory / 'config.json'
        replacement = self.root / 'replacement-config'
        replacement.write_bytes(path.read_bytes())
        original = path.stat()
        real_read = os.read

        def replace_during_read(fd, count):
            data = real_read(fd, count)
            if data and os.fstat(fd).st_ino == original.st_ino:
                os.replace(replacement, path)
            return data

        with mock.patch.object(os, 'read', side_effect=replace_during_read):
            self.rejected()

    def test_previously_hashed_file_is_rechecked_before_success(self):
        last = (self.directory / 'tokenizer.json').stat()
        real_read = os.read

        def alter_previous_asset(fd, count):
            data = real_read(fd, count)
            if data and os.fstat(fd).st_ino == last.st_ino:
                (self.directory / 'config.json').write_bytes(b'changed after its hash')
            return data

        with mock.patch.object(os, 'read', side_effect=alter_previous_asset):
            self.rejected()

    def test_inventory_changes_during_read_are_rejected(self):
        real_read = os.read

        def add_during_read(fd, count):
            data = real_read(fd, count)
            if data:
                (self.directory / 'unlisted-after-inventory').touch()
            return data

        with mock.patch.object(os, 'read', side_effect=add_during_read):
            self.rejected()

    def test_rebound_root_is_rejected_despite_identical_replacement_bytes(self):
        real_read = os.read
        replaced = False

        def rebind_during_read(fd, count):
            nonlocal replaced
            data = real_read(fd, count)
            if data and not replaced:
                replaced = True
                moved = self.root / 'moved-assets'
                self.directory.rename(moved)
                self.directory.mkdir()
                for name in self.expected:
                    (self.directory / name).write_bytes((moved / name).read_bytes())
            return data

        with mock.patch.object(os, 'read', side_effect=rebind_during_read):
            self.rejected()
