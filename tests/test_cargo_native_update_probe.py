import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from cargo_native_update_probe import ProbeError, make_fixture, select_version, validate_delta, check_negative


class NativeCargoFixtureTests(unittest.TestCase):
    def test_fixture_has_only_fixed_synthetic_vendor_files_with_matching_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project, vendor = make_fixture(root)
            self.assertEqual({p.name for p in vendor.iterdir()},
                             {'fixture-widget-1.2.3', 'fixture-widget-1.2.4', 'fixture-widget-1.2.5'})
            for version in ('1.2.3', '1.2.4', '1.2.5'):
                package = vendor / ('fixture-widget-' + version)
                receipt = json.loads((package / '.cargo-checksum.json').read_text())
                self.assertEqual(set(receipt['files']), {'Cargo.toml', 'src/lib.rs'})
                for name, digest in receipt['files'].items():
                    self.assertEqual(hashlib.sha256((package / name).read_bytes()).hexdigest(), digest)
                self.assertEqual(len(receipt['package']), 64)
            self.assertIn('=1.2.3', (project / 'Cargo.toml').read_text())
            self.assertIn('replace-with = "fixture-vendor"', (project / '.cargo/config.toml').read_text())
            self.assertIn('assert_eq!(fixture_widget::answer(), 42)', (project / 'src/lib.rs').read_text())
            self.assertFalse((project / 'Cargo.lock').exists())

    def test_version_selection_only_writes_fixed_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project, _ = make_fixture(root)
            old = (project / 'src/lib.rs').read_bytes()
            select_version(project, '1.2.4')
            self.assertIn('=1.2.4', (project / 'Cargo.toml').read_text())
            self.assertEqual(old, (project / 'src/lib.rs').read_bytes())
            for invalid in ('2.0.0', '1.2.4\n', '../bad'):
                with self.assertRaises(ProbeError):
                    select_version(project, invalid)

    def test_delta_requires_expected_complete_patch_observations(self):
        expected = {'version_changes': {'patch': 1, 'minor': 0, 'major': 0, 'zero_major': 0,
                                       'downgrade': 0, 'constraint_change': 0, 'other': 0},
                    'before_package_count': 2, 'after_package_count': 2,
                    'removed_package_identities': 1, 'added_package_identities': 1,
                    'same_identity_checksum_changes': 0, 'removed_resolution_edges': 1,
                    'added_resolution_edges': 1, 'holds': [], 'disposition': 'inspect_dependency_delta',
                    'resolution_verified': False, 'compatibility_verified': False,
                    'automerge_eligible': False, 'write_authorized': False}
        self.assertTrue(validate_delta(expected))
        for change in ({'same_identity_checksum_changes': 1}, {'holds': ['source_change']},
                       {'added_resolution_edges': 2}, {'write_authorized': True},
                       {'version_changes': dict(expected['version_changes'], patch=True)}):
            with self.subTest(change=change), self.assertRaises(ProbeError):
                validate_delta(dict(expected, **change))

    def test_negative_controls_require_failure_and_expected_reason(self):
        self.assertTrue(check_negative(101, 'test result: FAILED. 0 passed; 1 failed;', 'semantic'))
        self.assertTrue(check_negative(101, 'the listed checksum of `src/lib.rs` has changed', 'checksum'))
        self.assertTrue(check_negative(101, 'the lock file Cargo.lock needs to be updated but --locked was passed', 'stale_lock'))
        self.assertTrue(check_negative(101, 'cannot update the lock file Cargo.lock because --locked was passed', 'stale_lock'))
        for code, output, kind in ((0, 'test result: FAILED. 0 passed; 1 failed;', 'semantic'),
                                   (101, 'network unavailable', 'checksum'),
                                   (101, 'network unavailable', 'semantic'),
                                   (101, 'checksum', 'checksum'), (101, 'network unavailable', 'stale_lock')):
            with self.subTest(code=code, output=output), self.assertRaises(ProbeError):
                check_negative(code, output, kind)
