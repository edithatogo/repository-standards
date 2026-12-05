import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from decision_asset_preflight import Q4, ARCHIVE
import decision_asset_snapshot as snapshot


class DecisionSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name).absolute()
        self.root = self.parent / 'snapshot'
        self.root.mkdir()
        self.data = {Q4: b'synthetic GGUF bytes', ARCHIVE: b'synthetic runtime archive bytes'}
        self.pins = {name: hashlib.sha256(raw).hexdigest() for name, raw in self.data.items()}
        self.sizes = {name: len(raw) for name, raw in self.data.items()}
        for name, raw in self.data.items():
            (self.root / name).write_bytes(raw)

    def verify(self, root=None):
        with patch.object(snapshot, 'EXPECTED_BYTES', self.sizes), patch.object(
                snapshot, 'load_pins', return_value=self.pins):
            return snapshot.verify_snapshot(self.root if root is None else root)

    def test_actual_small_file_hashes_do_not_grant_execution(self):
        result = self.verify()
        self.assertTrue(result['assets_verified'])
        self.assertEqual(result['assets'], {name: {'bytes': self.sizes[name], 'sha256': digest}
                                            for name, digest in self.pins.items()})
        for key in ('provenance_authenticated', 'licence_approved', 'runtime_qualified',
                    'model_executed', 'inference_authorized', 'promotion_authorized',
                    'download_authorized', 'write_authorized'):
            self.assertIs(result[key], False)

    def test_same_size_substitution_and_truncated_asset_refused(self):
        path = self.root / Q4
        for raw in (b'x' * self.sizes[Q4], self.data[Q4][:-1]):
            path.write_bytes(raw)
            with self.subTest(size=len(raw)), self.assertRaises(snapshot.SnapshotError):
                self.verify()

    def test_unexpected_or_missing_inventory_refused(self):
        extra = self.root / 'unreviewed.txt'
        extra.write_bytes(b'extra')
        with self.assertRaises(snapshot.SnapshotError):
            self.verify()
        extra.unlink()
        (self.root / ARCHIVE).unlink()
        with self.assertRaises(snapshot.SnapshotError):
            self.verify()

    def test_symlink_and_hardlink_refused_even_with_matching_bytes(self):
        target = self.parent / 'outside'
        target.write_bytes(self.data[Q4])
        path = self.root / Q4
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises(snapshot.SnapshotError):
            self.verify()
        path.unlink()
        os.link(target, path)
        with self.assertRaises(snapshot.SnapshotError):
            self.verify()

    def test_symlink_directory_and_parent_traversal_refused(self):
        alias = self.parent / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        for path in (alias, self.root / '..' / 'snapshot'):
            with self.subTest(path=path.name), self.assertRaises(snapshot.SnapshotError):
                self.verify(path)

    def test_post_hash_mutation_refused(self):
        real_hash = snapshot._hash_asset

        def mutate(directory_fd, name, before):
            digest = real_hash(directory_fd, name, before)
            if name == Q4:
                (self.root / Q4).write_bytes(b'x' * self.sizes[Q4])
            return digest

        with patch.object(snapshot, '_hash_asset', side_effect=mutate):
            with self.assertRaises(snapshot.SnapshotError):
                self.verify()


if __name__ == '__main__':
    unittest.main()
