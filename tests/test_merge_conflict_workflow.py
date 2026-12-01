"""Receiving contracts for conflict reporting and the synthetic repair canary."""

import hashlib
from pathlib import Path
import unittest

import yaml

from inventory_ingestion import PRODUCER_PINS
from pr_integration_plan import MAX_INPUT_BYTES


ROOT = Path(__file__).resolve().parents[1]


def workflow(name):
    return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)


class MergeConflictWorkflowTests(unittest.TestCase):
    def test_every_main_update_can_reveal_new_conflicts(self):
        source = workflow('pr-integration-plan.yml')
        self.assertEqual(source['on']['push'], {'branches': ['main']})
        self.assertEqual(source['on']['schedule'], [{'cron': '17 */6 * * *'}])
        self.assertNotIn('pull_request_target', source['on'])

    def test_observation_has_process_deadline_and_summary_keeps_archive_contract(self):
        source = workflow('pr-integration-plan.yml')
        steps = source['jobs']['plan']['steps']
        observation = next(step for step in steps if step.get('name') == 'Observe open pull requests')
        self.assertIn('timeout --kill-after=5s 90s gh pr list', observation['run'])
        self.assertIn('--limit 101', observation['run'])
        self.assertIn('set -euo pipefail', observation['run'])
        self.assertIn(f'| head -c {MAX_INPUT_BYTES + 1}', observation['run'])
        render = next(step for step in steps if step.get('name') == 'Produce advisory plan')
        self.assertIn('--summary "$GITHUB_STEP_SUMMARY"', render['run'])
        upload = next(step for step in steps if step.get('id') == 'inventory_archive')
        self.assertEqual(upload['with']['path'], '${{ runner.temp }}/pr-integration-plan.json')

    def test_reviewed_scanner_component_pins_match_receiving_bytes(self):
        for path, expected in PRODUCER_PINS.items():
            raw = (ROOT / path).read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            allowed = (expected,) if isinstance(expected, str) else expected
            with self.subTest(path=path):
                self.assertIn(blob, allowed)

    def test_synthetic_canary_never_receives_write_or_model_capabilities(self):
        source = workflow('merge-conflict-qualification.yml')
        self.assertEqual(source['permissions'], {'contents': 'read'})
        self.assertEqual(set(source['on']), {'pull_request', 'push', 'workflow_dispatch'})
        for event in ('pull_request', 'push'):
            self.assertIn('scripts/integration_baseline.py', source['on'][event]['paths'])
        self.assertEqual(set(source['jobs']), {'synthetic-repair'})
        job = source['jobs']['synthetic-repair']
        text = (ROOT / '.github/workflows/merge-conflict-qualification.yml').read_text()
        self.assertNotIn('secrets.', text)
        self.assertNotIn('continue-on-error', job)
        for step in job['steps']:
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
            if 'actions/checkout@' in step.get('uses', ''):
                self.assertEqual(step['with']['persist-credentials'], 'false')
            self.assertNotIn('GH_TOKEN', step.get('env', {}))
        invocation = next(step for step in job['steps']
                          if 'scripts/merge_conflict_canary.py' in step.get('run', ''))
        self.assertNotIn('${{', invocation['run'])
        self.assertIn('--output "$RUNNER_TEMP/merge-conflict-canary.json"', invocation['run'])


if __name__ == '__main__':
    unittest.main()
