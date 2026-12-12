"""Tracked-path coverage and actual native spelling applicability checks."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from health_spelling_inventory import validate_census


def inventory(*paths):
    return b''.join(b'100644 ' + b'a' * 40 + b' 0\t' + p.encode() + b'\0'
                    for p in paths)


def census(*items):
    return ''.join(json.dumps({'type': kind, 'path': './' + path}) + '\n'
                   for kind, path in items)


class SpellingInventoryTests(unittest.TestCase):
    def test_text_binary_and_native_configuration_are_distinct(self):
        result = validate_census(inventory('README.md', 'image.bin', '_typos.toml'),
                                 census(('file', 'README.md'), ('binary_file', 'image.bin')))
        self.assertEqual(result, {'files': ['README.md'], 'binary_files': ['image.bin'],
                                  'native_config': ['_typos.toml']})

    def test_missing_extra_duplicate_unknown_or_malformed_reports_fail(self):
        valid = census(('file', 'README.md'))
        cases = ['', valid + valid, census(('file', 'other.md')),
                 census(('error', 'README.md')), '{',
                 '{"type":"file","type":"file","path":"README.md"}\n',
                 '{"type":"file","path":"README.md","ignored":true}\n']
        for report in cases:
            with self.subTest(report=report):
                with self.assertRaises(ValueError):
                    validate_census(inventory('README.md'), report)

    def test_only_exact_native_config_basenames_are_accounted_for(self):
        names = ['typos.toml', '_typos.toml', '.typos.toml',
                 'src/Cargo.toml', 'tools/pyproject.toml']
        self.assertEqual(validate_census(inventory(*names), '')['native_config'], sorted(names))
        for path in ('typos.toml.backup', 'source.py', 'Cargo.toml/source.py'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_census(inventory(path), '')

    def test_invalid_index_metadata_fails(self):
        for raw in (b'broken\0', b'100644 ' + b'a' * 40 + b' 1\tfile\0',
                    inventory('file', 'file')):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_census(raw, census(('file', 'file')))

    def test_actual_pinned_tool_keeps_filename_and_coverage_failures(self):
        executable = os.environ.get('HEALTH_TYPOS_BINARY')
        if not executable:
            self.skipTest('Actual pinned typos required; health canary supplies it')
        version = subprocess.check_output([executable, '--version'], text=True)
        self.assertEqual(version.strip(), 'typos-cli 1.36.2')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / 'source.txt').write_text('A correctly spelled source.\n')
            (root / 'image.bin').write_bytes(b'\x00teh\x00')
            (root / '_typos.toml').write_text('')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            paths = ['./source.txt', './image.bin', './_typos.toml']
            flags = ['--force-exclude', '--no-ignore', '--hidden']
            report = subprocess.check_output([executable, *flags, '--files', '--format',
                                              'json', *paths], cwd=root, text=True)
            indexed = subprocess.check_output(['git', 'ls-files', '--stage', '-z'], cwd=root)
            self.assertEqual(validate_census(indexed, report)['binary_files'], ['image.bin'])
            checked = subprocess.run([executable, *flags, *paths], cwd=root,
                                     capture_output=True, text=True)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            (root / 'image.bin').rename(root / 'teh.bin')
            negative = subprocess.run([executable, *flags, './teh.bin'], cwd=root,
                                      capture_output=True, text=True)
            self.assertEqual(negative.returncode, 2)
            self.assertIn('teh', negative.stdout + negative.stderr)
            (root / '_typos.toml').write_text('[files]\nextend-exclude = ["source.txt"]\n')
            omitted = subprocess.check_output([executable, *flags, '--files', '--format',
                                               'json', './source.txt', './_typos.toml'],
                                              cwd=root, text=True)
            with self.assertRaises(ValueError):
                validate_census(inventory('source.txt', '_typos.toml'), omitted)


if __name__ == '__main__':
    unittest.main()
