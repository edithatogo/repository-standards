"""Readable CI receipts retain failures, skips and unknown result counts."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'ci_job_summary', ROOT / '.github/actions/job-summary/summary.py')
summary = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summary)


class JobSummaryTests(unittest.TestCase):
    def test_receipt_distinguishes_checks_from_test_counts_and_escapes_text(self):
        receipt = summary.receipt(
            repository='example/project', source_sha='a' * 40, run_id='42',
            run_attempt='2', job='test', outcome='failure',
            checks=json.dumps([
                {'name': 'Build <fixture>', 'outcome': 'failure'},
                {'name': 'Tests', 'outcome': 'skipped',
                 'skip_reason': 'Build did not succeed'},
            ]),
            counts='{}', caches='[]', receipts='[]')
        self.assertEqual(receipt['source_sha'], 'a' * 40)
        self.assertEqual(receipt['test_counts'], None)
        self.assertEqual(receipt['check_counts'], {'failure': 1, 'skipped': 1})
        self.assertEqual(receipt['checks'][1]['skip_reason'], 'Build did not succeed')
        text = summary.markdown(receipt)
        self.assertIn('not reported', text)
        self.assertIn('Build &lt;fixture&gt;', text)
        self.assertIn('failure', text)
        self.assertNotIn('0 tests passed', text)

    def test_actual_counts_cache_states_and_artifact_links_survive(self):
        receipt = summary.receipt(
            repository='example/project', source_sha=None, run_id='42',
            run_attempt='1', job='test', outcome='success',
            checks='[{"name":"Tests","outcome":"success"}]',
            counts='{"passed":7,"failed":0,"skipped":2}',
            caches='[{"name":"Cargo","outcome":"success","hit":"true"},'
                   '{"name":"Tools","outcome":"success","hit":""},'
                   '{"name":"Skipped","outcome":"skipped","hit":""}]',
            receipts='[{"name":"Test report","url":"https://github.com/example/project/actions/runs/42/artifacts/10"}]')
        self.assertIsNone(receipt['source_sha'])
        self.assertEqual([row['result'] for row in receipt['caches']],
                         ['provider_output_true', 'provider_output_unavailable', 'not_attempted'])
        self.assertEqual(receipt['test_counts']['passed'], 7)
        self.assertIn('/artifacts/10', summary.markdown(receipt))

    def test_cli_binds_the_actual_checkout_and_writes_the_same_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            checkout = root / 'checkout'
            checkout.mkdir()
            subprocess.run(['git', 'init', '-q', str(checkout)], check=True)
            subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=CI fixture',
                            '-c', 'user.email=fixture@example.invalid', 'commit',
                            '--allow-empty', '-qm', 'fixture'], check=True)
            actual = subprocess.check_output(
                ['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
            env = {**os.environ, 'GITHUB_WORKSPACE': str(checkout),
                   'GITHUB_REPOSITORY': 'example/project', 'GITHUB_RUN_ID': '42',
                   'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_JOB': 'test',
                   'GITHUB_SHA': 'f' * 40, 'RUNNER_TEMP': str(root),
                   'GITHUB_STEP_SUMMARY': str(root / 'summary.md'),
                   'GITHUB_OUTPUT': str(root / 'output'), 'SUMMARY_OUTCOME': 'failure',
                   'SUMMARY_CHECKS': '[{"name":"[literal](https://example.invalid)","outcome":"failure"}]',
                   'SUMMARY_COUNTS': '{}', 'SUMMARY_CACHES': '[]', 'SUMMARY_RECEIPTS': '[]'}
            subprocess.run([sys.executable, '-I', '-B', str(SPEC.origin)],
                           env=env, check=True)
            receipt_path = (root / 'output').read_text().strip().split('=', 1)[1]
            value = json.loads(Path(receipt_path).read_text())
            self.assertEqual(value['source_sha'], actual)
            self.assertNotEqual(value['source_sha'], env['GITHUB_SHA'])
            rendered = (root / 'summary.md').read_text()
            self.assertEqual(rendered, summary.markdown(value))
            self.assertNotIn('[literal](', rendered)
            self.assertIn('failure=1', rendered)

    def test_ambiguous_or_invalid_evidence_is_rejected(self):
        args = dict(repository='example/project', source_sha='a' * 40,
                    run_id='42', run_attempt='1', job='test', outcome='success',
                    checks='[{"name":"Tests","outcome":"success"}]',
                    counts='{}', caches='[]', receipts='[]')
        for field, value in (
            ('checks', '[{"name":"Tests","outcome":"skipped"}]'),
            ('checks', '[{"name":"Tests","outcome":"success","outcome":"failure"}]'),
            ('counts', '{"passed":true}'),
            ('counts', '{"passed":-1}'),
            ('receipts', '[{"name":"Report","url":"javascript:alert(1)"}]'),
            ('receipts', '[{"name":"Report","url":"https://github.com/elsewhere/repo/actions/runs/42"}]'),
            ('source_sha', 'main'),
            ('run_id', '../42'),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                summary.receipt(**{**args, field: value})


if __name__ == '__main__':
    unittest.main()
