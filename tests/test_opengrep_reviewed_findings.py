"""Exact data-only dispositions preserve all undisposed SAST failures."""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]


def fingerprint(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


class ReviewedFindingsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        (self.root / 'source.py').write_text('marker = 1\n')
        (self.root / 'other.py').write_text('value = 2\n')
        (self.root / '.github').mkdir()
        (self.root / 'temp/opengrep-sast').mkdir(parents=True)
        self.declaration = '.github/reviewed-findings.json'
        self.finding = {'check_id': 'inert-assignment-control', 'path': 'source.py',
                        'start': {'line': 1, 'col': 1}, 'end': {'line': 1, 'col': 11},
                        'extra': {'message': 'Inert marker', 'severity': 'WARNING'}}
        self.report = {'version': '1.33.1', 'results': [self.finding], 'errors': [],
                       'paths': {'scanned': ['source.py', 'other.py']}}
        self.document = self.receipt()
        self.stage()
        workflow = (ROOT / '.github/workflows/reusable-opengrep-sast.yml').read_text()
        self.code = textwrap.dedent(re.findall(
            r"SCANNER_EXIT=.*?python3 -I -B - <<'PY'\n(.*?)\n          PY", workflow, re.S)[0])

    def receipt(self):
        return {'schema_version': 1, 'engine_version': '1.33.1', 'source_path': '.',
                'files': [{'path': name, 'sha256': hashlib.sha256(
                    (self.root / name).read_bytes()).hexdigest()}
                          for name in self.report['paths']['scanned']],
                'findings': [{'path': row['path'], 'finding_sha256': fingerprint(row),
                              'reason': 'Independently reviewed inert marker',
                              'review_url': 'https://github.com/example/project/pull/1#discussion_r1'}
                             for row in self.report['results']]}

    def stage(self):
        (self.root / self.declaration).write_text(json.dumps(self.document) + '\n')
        subprocess.run(['git', 'add', 'source.py', 'other.py', self.declaration],
                       cwd=self.root, check=True)

    def run_gate(self, declaration=True, scanner_exit=1):
        (self.root / 'temp/opengrep-sast/report.json').write_text(json.dumps(self.report))
        env = {**os.environ, 'RUNNER_TEMP': str(self.root / 'temp'),
               'SCANNER_EXIT': str(scanner_exit), 'SCAN_SOURCE_PATH': '.',
               'REVIEWED_FINDINGS': self.declaration if declaration else ''}
        return subprocess.run([sys.executable, '-I', '-c', self.code], cwd=self.root,
                              env=env, text=True, capture_output=True)

    def test_exact_reviewed_source_and_finding_preserve_raw_count(self):
        self.assertNotEqual(self.run_gate(declaration=False).returncode, 0)
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('findings: 1, analysis errors: 0', result.stdout)
        self.assertIn('reviewed not applicable: 1, undisposed: 0', result.stdout)

    def test_source_bytes_and_index_must_both_match(self):
        (self.root / 'source.py').write_text('marker = 2\n')
        self.assertNotEqual(self.run_gate().returncode, 0)
        self.stage()
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_changed_or_additional_findings_and_omitted_paths_fail(self):
        original = copy.deepcopy(self.report)
        for transform in ('message', 'additional', 'missing_path', 'missing_finding', 'version'):
            with self.subTest(transform=transform):
                self.report = copy.deepcopy(original)
                if transform == 'message':
                    self.report['results'][0]['extra']['message'] = 'Different result'
                elif transform == 'additional':
                    self.report['results'].append(dict(self.finding, check_id='second-control'))
                elif transform == 'missing_path':
                    self.report['paths']['scanned'].remove('other.py')
                elif transform == 'missing_finding':
                    self.report['results'] = []
                else:
                    self.report['version'] = 'different'
                self.assertNotEqual(self.run_gate().returncode, 0)

    def test_scanner_errors_and_unexpected_exit_never_pass(self):
        for code in (0, 2, 3, 124):
            with self.subTest(code=code):
                self.assertNotEqual(self.run_gate(scanner_exit=code).returncode, 0)
        self.report['errors'] = [{'message': 'Analysis did not complete'}]
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_stale_duplicate_untracked_or_changed_declarations_fail(self):
        original = copy.deepcopy(self.document)
        for kind in ('duplicate', 'stale', 'unknown', 'untracked', 'unstaged'):
            with self.subTest(kind=kind):
                self.document = copy.deepcopy(original)
                if kind == 'duplicate':
                    self.document['findings'].append(copy.deepcopy(self.document['findings'][0]))
                elif kind == 'stale':
                    self.document['findings'][0]['finding_sha256'] = 'a' * 64
                elif kind == 'unknown':
                    self.document['ignore_all'] = True
                self.stage()
                if kind == 'untracked':
                    subprocess.run(['git', 'update-index', '--force-remove', self.declaration],
                                   cwd=self.root, check=True)
                elif kind == 'unstaged':
                    with (self.root / self.declaration).open('a') as stream:
                        stream.write('\n')
                self.assertNotEqual(self.run_gate().returncode, 0)

    def test_empty_scan_results_still_require_valid_completion(self):
        self.report['results'] = []
        self.assertEqual(self.run_gate(declaration=False, scanner_exit=0).returncode, 0)
        self.report['paths']['scanned'] = []
        self.assertNotEqual(self.run_gate(declaration=False, scanner_exit=0).returncode, 0)

    def test_actual_pinned_engine_result_uses_the_same_disposition(self):
        executable = os.environ.get('OPENGREP_SEVERITY_ENGINE')
        if not executable:
            self.skipTest('Actual pinned OpenGrep required; existing canary supplies it')
        self.assertEqual(hashlib.sha256(Path(executable).read_bytes()).hexdigest(),
                         '46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808')
        scan = subprocess.run([executable, 'scan', '--json', '--strict', '--error',
                               '--pattern', 'marker = 1', '--lang', 'python', 'source.py'],
                              cwd=self.root, text=True, capture_output=True, timeout=90)
        self.assertEqual(scan.returncode, 1)
        self.report = json.loads(scan.stdout)
        self.assertEqual(self.report['errors'], [])
        self.assertEqual(len(self.report['results']), 1)
        self.document = self.receipt()
        self.stage()
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.report['results'][0]['extra']['message'] += ' changed'
        self.assertNotEqual(self.run_gate().returncode, 0)


if __name__ == '__main__':
    unittest.main()
