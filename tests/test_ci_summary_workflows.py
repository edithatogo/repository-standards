"""Summary wiring must report real steps and preserve authority boundaries."""

import importlib.util
from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'ci_summary_renderer', ROOT / '.github/actions/job-summary/summary.py')
renderer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(renderer)
LANGUAGES = ('python', 'data', 'node', 'docs', 'latex', 'typst', 'rust')


class SummaryWorkflowTests(unittest.TestCase):
    def documents(self):
        for name in (*[language + '-ci' for language in LANGUAGES],
                     'template-catalog', 'policy-gate', 'npm-tooling-security'):
            yield name, yaml.load((ROOT / f'.github/workflows/{name}.yml').read_text(),
                                  Loader=yaml.BaseLoader)

    def test_outcomes_reference_real_prior_steps_and_preserve_failures(self):
        summaries = 0
        for name, document in self.documents():
            for job_name, job in document['jobs'].items():
                seen = set()
                for step in job.get('steps', []):
                    if '/.github/actions/job-summary@' in step.get('uses', ''):
                        summaries += 1
                        with self.subTest(workflow=name, job=job_name):
                            self.assertRegex(step['uses'], r'@[a-f0-9]{40}$')
                            self.assertEqual(step['if'], '${{ always() }}')
                            self.assertEqual(step['with']['outcome'], '${{ job.status }}')
                            self.assertNotIn('continue-on-error', step)
                            self.assertNotEqual(job.get('permissions', {}).get('id-token'), 'write')
                            checks = step['with']['checks']
                            references = re.findall(r'steps\.([A-Za-z0-9_-]+)\.outcome', checks)
                            self.assertTrue(references)
                            self.assertTrue(set(references) <= seen)
                            for state in ('failure', 'skipped', 'not_run'):
                                rendered = re.sub(r'\$\{\{.*?\}\}', state, checks)
                                value = renderer.receipt(
                                    repository='example/project', source_sha='a' * 40,
                                    run_id='42', run_attempt='1', job=job_name,
                                    outcome='failure', checks=rendered)
                                self.assertTrue(all(row['outcome'] == state for row in value['checks']))
                                self.assertIsNone(value['test_counts'])
                    if 'id' in step:
                        self.assertNotIn(step['id'], seen)
                        seen.add(step['id'])
        self.assertEqual(summaries, 12)

    def test_starter_summaries_distinguish_not_applicable_checks(self):
        document = dict(self.documents())['template-catalog']
        step = document['jobs']['native']['steps'][-1]
        self.assertIn('matrix.profile', step['with']['name'])
        self.assertIn('Not applicable to this starter profile.', step['with']['checks'])
        self.assertIn('steps.npm-audit.outcome', step['with']['checks'])
        self.assertIn('steps.upstream-monitor.outcome', step['with']['checks'])
        self.assertIn('steps.advisories.outputs.artifact-url', step['with']['receipts'])


if __name__ == '__main__':
    unittest.main()
