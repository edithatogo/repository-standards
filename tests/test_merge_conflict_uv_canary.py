import hashlib
import sys
import types
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import merge_conflict_uv_canary as uv


class UvCanaryTests(unittest.TestCase):
    def test_root_mounted_checker_imports_before_inside_dispatch(self):
        source = Path(uv.__file__).read_text()
        namespace = {'__file__': '/check.py', '__name__': 'mounted_fixture_checker'}
        exec(compile(source, '/check.py', 'exec'), namespace)
        self.assertEqual(namespace['ROOT'], Path('/'))
        self.assertTrue(callable(namespace['inside']))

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
                view = root / 'view'
                view.mkdir()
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
                    'container_removed': True, 'failure': None, 'toolchain': {'python': '3.15.2', 'uv': '0.10.0'},
                    'lockfile_sha256': 'c' * 64, 'checks': dict.fromkeys(uv.CHECKS, True),
                    'controls': dict.fromkeys(uv.CONTROLS, True)}
        self.assertTrue(uv.qualify_outcome(observed, 'a' * 40))
        for key, change in [('container_removed', False), ('runtime_image', 'other'), ('failure', 'locked_sync_failed'),
                            ('checks', {**observed['checks'], uv.CHECKS[0]: 1}),
                            ('toolchain', {'python': '3.15.2', 'uv': 'latest'})]:
            self.assertFalse(uv.qualify_outcome({**observed, key: change}, 'a' * 40))


    def test_bound_native_failure_keeps_no_success_claims(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        controls = dict.fromkeys(uv.CONTROLS, True)
        with patch.object(uv, 'controls', return_value=controls), \
                patch.object(uv, 'read_snapshot', return_value=({}, expected)), \
                patch.object(uv, 'run_fixture', side_effect=uv.UvHold('locked_sync_failed')):
            report = uv.observe_inside(Path('/candidate'), Path('/check.py'))
        self.assertEqual(report['failure'], 'locked_sync_failed')
        self.assertEqual({k: report[k] for k in expected}, expected)
        self.assertEqual(report['checks'], dict.fromkeys(uv.CHECKS, False))
        self.assertEqual(report['controls'], controls)
        self.assertIsNone(report['toolchain'])
        self.assertIsNone(report['lockfile_sha256'])
        self.assertFalse(uv.qualify_outcome(report, expected['tree_sha']))

    def test_control_failure_never_executes_tool_and_raw_errors_are_not_reported(self):
        expected = {'tree_sha': 'a' * 40, 'manifest_sha256': 'b' * 64, 'check_source_sha256': 'c' * 64}
        controls = dict.fromkeys(uv.CONTROLS, True)
        controls['network_denied'] = False
        with patch.object(uv, 'controls', return_value=controls), \
                patch.object(uv, 'read_snapshot', return_value=({}, expected)), \
                patch.object(uv, 'run_fixture') as execute:
            report = uv.observe_inside(Path('/candidate'), Path('/check.py'))
        execute.assert_not_called()
        self.assertEqual(report['failure'], 'container_controls')
        self.assertIs(report['controls']['network_denied'], False)
        self.assertEqual(uv.safe_fixture_failure(uv.UvHold('private stdout')), 'fixture_execution_failed')

    def test_host_failure_retains_stage_and_known_code_only(self):
        class ExternalError(ValueError):
            pass
        class ProcessError(ValueError):
            pass
        fake = types.SimpleNamespace(source_binding=lambda *a, **kw: {uv.CHECKER: uv.sha((uv.ROOT / uv.CHECKER).read_bytes())},
                    ExternalCheckError=ExternalError, bounded_process=types.SimpleNamespace(ProcessError=ProcessError))
        with patch.dict(sys.modules, {'merge_conflict_external_check': fake}), \
                patch.object(uv, 'extract_tool', side_effect=uv.UvHold('tool_member_identity')):
            report = uv.run('a' * 40, Path('/fixture/tool.whl'))
        self.assertFalse(report['passed'])
        self.assertEqual(report['stage'], 'tool_extraction')
        self.assertEqual(report['failure'], 'tool_member_identity')
        self.assertTrue(report['source_binding_verified_before'])
        with patch.dict(sys.modules, {'merge_conflict_external_check': fake}), \
                patch.object(uv, 'extract_tool', side_effect=ValueError('secret path or message')):
            result = uv.run('a' * 40, Path('/fixture/tool.whl'))
        self.assertEqual(result['failure'], 'uv_synthetic_qualification_failed')
        self.assertNotIn('secret path', repr(result))


if __name__ == '__main__':
    unittest.main()
