import hashlib
from importlib.machinery import ModuleSpec, PathFinder
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from colab_runtime_probe import (LOCK_SHA256, FLAGS, lock_pins, make_receipt,
                                 validate_cli, verify_receipt, failure_receipt, verified_failure,
                                 check_package_origin)
from nli_runtime_import_probe import ProbeError

ROOT = Path(__file__).resolve().parents[1]
PINS_PATH = ROOT / 'tooling/colab-cli-0.8.1-linux-amd64-py312-candidate.lock'
RAW = PINS_PATH.read_bytes()
TREE = {'files': 12, 'bytes': 100, 'sha256': 'a' * 64}


class RuntimeProbeTests(unittest.TestCase):
    def test_origin_accepts_only_single_owned_regular_or_namespace_package(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            package = root / 'colab_cli'
            package.mkdir()
            (package / 'cli.py').write_text('pass\n')
            spec = PathFinder.find_spec('colab_cli', [str(root)])
            self.assertIsNone(spec.origin)
            self.assertTrue(check_package_origin(spec, root, 'colab_cli'))
            (package / '__init__.py').write_text('pass\n')
            spec = PathFinder.find_spec('colab_cli', [str(root)])
            self.assertTrue(check_package_origin(spec, root, 'colab_cli'))
            bad = ModuleSpec('colab_cli', None, is_package=True)
            bad.submodule_search_locations = [str(package), str(root / 'unowned')]
            with self.assertRaises(ProbeError):
                check_package_origin(bad, root, 'colab_cli')
            bad.submodule_search_locations = [str(package)]
            bad.origin = str(root / 'unowned.py')
            with self.assertRaises(ProbeError):
                check_package_origin(bad, root, 'colab_cli')
            with self.assertRaises(ProbeError):
                check_package_origin(None, root, 'colab_cli')

    def test_only_exact_observed_lock_is_accepted(self):
        pins = lock_pins(RAW)
        self.assertEqual(len(pins), 59)
        self.assertEqual(pins['google-colab-cli'], '0.8.1')
        self.assertEqual(pins['jupyter-kernel-client'], '0.9.0')
        self.assertEqual(hashlib.sha256(RAW).hexdigest(), LOCK_SHA256)
        with self.assertRaises(ProbeError):
            lock_pins(RAW.replace(b'0.9.0', b'0.8.0'))

    def test_cli_help_and_version_are_bounded(self):
        self.assertTrue(validate_cli(b'Version: 0.8.1\n', b'Colab CLI --auth sessions stop new\n'))
        for version, help_text in ((b'Version: 0.9.0\n', b'Colab CLI --auth sessions stop new'),
                                   (b'Version: 0.8.1\n', b'--auth sessions new'),
                                   (b'Version: 0.8.1\n', b'x' * 65537)):
            with self.subTest(version=version, help_size=len(help_text)), self.assertRaises(ProbeError):
                validate_cli(version, help_text)

    def test_receipt_cannot_promote_authority_or_hide_tree_change(self):
        report = make_receipt(RAW, TREE, dict.fromkeys(FLAGS, True))
        self.assertTrue(verify_receipt(report, RAW, TREE))
        for key, value in (('provider_allocation_authorized', True), ('runtime_qualified', True),
                           ('distribution_count', 58), ('flags', dict.fromkeys(FLAGS, False))):
            with self.subTest(key=key), self.assertRaises(ProbeError):
                verify_receipt({**report, key: value}, RAW, TREE)
        with self.assertRaises(ProbeError):
            verify_receipt(report, RAW, {**TREE, 'sha256': 'b' * 64})


    def test_failure_diagnostics_are_bounded_and_never_grant_authority(self):
        held = failure_receipt(ProbeError('cli_version_import_failed'))
        self.assertEqual(held['reason'], 'cli_version_import_failed')
        self.assertEqual(verified_failure(held), held)
        self.assertFalse(held['runtime_qualified'])
        self.assertFalse(held['provider_allocation_authorized'])
        self.assertEqual(failure_receipt(ProbeError('untrusted package diagnostic'))['reason'],
                         'probe_exception')
        for change in ({'reason': 'untrusted package diagnostic'}, {'write_authorized': True},
                       {'extra': 'untrusted package output'}):
            with self.subTest(change=change), self.assertRaises(ProbeError):
                verified_failure({**held, **change})


    def test_hosted_runtime_and_audit_boundaries(self):
        path = ROOT / '.github/workflows/colab-wheel-lock-canary.yml'
        text = path.read_text()
        doc = yaml.load(text, Loader=yaml.BaseLoader)
        self.assertEqual(set(doc['on']), {'pull_request'})
        self.assertEqual(doc['permissions'], {'contents': 'read'})
        job = doc['jobs']['candidate']
        self.assertEqual(job['runs-on'], 'ubuntu-24.04')
        self.assertEqual(job['timeout-minutes'], '25')
        self.assertNotIn('environment', job)
        self.assertNotIn('permissions', job)
        steps = job['steps']
        acquire = next(s['run'] for s in steps if s.get('name', '').startswith('Acquire exact'))
        self.assertIn('--require-hashes --no-deps', acquire)
        self.assertIn(LOCK_SHA256, acquire)
        install = next(s['run'] for s in steps if s.get('name', '').startswith('Install the exact'))
        probe = next(s['run'] for s in steps if s.get('name', '').startswith('Verify only version'))
        for command in (install, probe):
            self.assertIn('--network=none --read-only --cap-drop=ALL', command)
            self.assertIn('--security-opt=no-new-privileges', command)
        self.assertIn('-I -S -B /probe/colab_runtime_probe.py', probe)
        self.assertIn('colab-tree-before.json', probe)
        self.assertIn('colab-tree-after.json', probe)
        audit = next(s for s in steps if s.get('id') == 'audit')
        self.assertEqual(audit['uses'], 'pypa/gh-action-pip-audit@1220774d901786e6f652ae159f7b6bc8fea6d266')
        self.assertEqual(audit['with'], {'inputs': str(PINS_PATH.relative_to(ROOT)),
                                        'no-deps': 'true', 'require-hashes': 'true',
                                        'internal-be-careful-extra-flags': '--strict --disable-pip'})
        self.assertIn("steps.closure.outcome == 'success'", audit['if'])
        self.assertNotIn('secrets.', text)
        self.assertNotIn('actions: write', text)
        self.assertNotIn('continue-on-error', text)


if __name__ == '__main__':
    unittest.main()
