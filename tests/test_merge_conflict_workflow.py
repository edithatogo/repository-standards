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
    def test_ci_preflight_does_not_share_the_estate_queue_or_trigger_other_jobs(self):
        source = workflow("estate-merge-conflicts.yml")
        modes = source["on"]["workflow_dispatch"]["inputs"]["mode"]
        self.assertIn("ci_diagnosis", modes["options"])
        self.assertEqual(modes["default"], "reconcile")
        # A shared group could cancel pending reconciliation even with every other job skipped.
        self.assertEqual(source["concurrency"]["group"],
                         "${{ inputs.mode == 'ci_diagnosis' && 'ci-diagnosis-preflight' || 'estate-merge-conflict-reconciliation' }}")
        jobs = source["jobs"]
        job = jobs["ci-diagnosis"]
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
        self.assertNotIn("secrets.", str(job))
        self.assertNotIn("upload-artifact", str(job))
        self.assertEqual(len(job["steps"]), 3)
        self.assertEqual(job["steps"][0]["with"]["persist-credentials"], "false")
        self.assertEqual(job["steps"][1]["with"]["python-version"], "3.15.3")
        self.assertEqual(job["steps"][-1]["run"], "python -I -S -B scripts/maintenance_benchmark.py --ci-preflight")
        self.assertEqual(set(job["steps"][-1]["env"]), {"CI_TASK", "GH_TOKEN", "F06_CI_PACKET", "F06_CI_EVIDENCE"})
        self.assertNotIn("F03_BENCHMARK", str(job))
        self.assertIn("inputs.mode == 'maintenance_benchmark'", jobs["coding-comparison"]["if"])
        public = "github.event.repository.visibility == 'public' && github.event.repository.fork == false && "
        self.assertEqual(" ".join(job["if"].split()), public +
                         "github.repository == 'edithatogo/repository-standards' && github.repository_id == '1318044577' && "
                         "github.ref == 'refs/heads/main' && github.run_attempt == 1 && "
                         "github.event_name == 'workflow_dispatch' && inputs.mode == 'ci_diagnosis'")
        for name, other in jobs.items():
            if name != "ci-diagnosis":
                self.assertTrue(other["if"].startswith(public + "inputs.mode != 'ci_diagnosis' && (")
                                and other["if"].strip().endswith(")"), name)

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
