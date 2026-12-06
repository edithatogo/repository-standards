import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import merge_conflict_uv_canary as uv


class UvCanaryTests(unittest.TestCase):
    def test_fixture_and_local_wheels_are_reproducible(self):
        first = uv.fixture_contents()
        self.assertEqual(first, uv.fixture_contents())
        self.assertEqual(set(first), set(uv.FILES) - {'uv'})
        self.assertIn(b'fixture-alpha==2.0.0', first['after.toml'])
        self.assertNotEqual(first[uv.wheel_name('1.0.0')], first[uv.wheel_name('2.0.0')])

    def test_wrong_wheel_archive_and_binary_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'tool.whl'
            path.write_bytes(b'not the pinned wheel')
            with self.assertRaises(uv.UvHold):
                uv.extract_tool(path)
        with self.assertRaises(uv.UvHold):
            uv.build_snapshot(b'not the pinned binary')

    def test_exact_snapshot_binding_and_changed_fixture(self):
        binary = b'fixture-only test tool'
        with patch.object(uv, 'BINARY_SIZE', len(binary)), patch.object(uv, 'BINARY_SHA256', hashlib.sha256(binary).hexdigest()):
            snapshot = uv.build_snapshot(binary)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                checker = root / 'check.py'
                checker.write_bytes(b'fixture checker')
                view = root / 'view'; view.mkdir()
                for name, raw in snapshot['contents'].items():
                    (view / name).write_bytes(raw)
                manifest = {'schema_version': 1, 'tree_sha': snapshot['tree_sha'], 'files': snapshot['files'],
                            'check_source_sha256': uv.sha(checker.read_bytes())}
                (view / 'inputs.json').write_bytes(uv.canonical(manifest))
                self.assertEqual(uv.read_snapshot(view, checker)[0], snapshot)
                (view / 'after.toml').write_bytes(b'changed')
                with self.assertRaises(uv.UvHold):
                    uv.read_snapshot(view, checker)

    def test_report_requires_exact_boolean_controls_and_toolchain(self):
        observed = {'tree_sha': 'a' * 40, 'runtime_image': uv.IMAGE,
                    'runtime_image_id': 'sha256:' + 'b' * 64, 'container_configuration_verified': True,
                    'container_removed': True, 'toolchain': {'python': '3.15.2', 'uv': '0.10.0'},
                    'lockfile_sha256': 'c' * 64, 'checks': dict.fromkeys(uv.CHECKS, True),
                    'controls': dict.fromkeys(uv.CONTROLS, True)}
        self.assertTrue(uv.qualify_outcome(observed, 'a' * 40))
        for key, change in [('container_removed', False), ('runtime_image', 'other'),
                            ('checks', {**observed['checks'], uv.CHECKS[0]: 1}),
                            ('toolchain', {'python': '3.15.2', 'uv': 'latest'})]:
            self.assertFalse(uv.qualify_outcome({**observed, key: change}, 'a' * 40))


if __name__ == '__main__':
    unittest.main()
