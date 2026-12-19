"""Automatic checks cannot request a remote ref transaction."""
import fnmatch
from pathlib import Path
import unittest

import yaml
from merge_conflict_remote_transaction import SOURCE_PATHS

ROOT = Path(__file__).resolve().parents[1]


class RemoteWorkflowScopeTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.load((ROOT / '.github/workflows/conflict-transaction-qualification.yml').read_text(),
                                  Loader=yaml.BaseLoader)

    def test_receiving_push_paths_match_exact_receipt_source_closure(self):
        push = self.workflow['on']['push']
        self.assertEqual(push['branches'], ['main'])
        self.assertEqual(sorted(push['paths']), sorted(SOURCE_PATHS))
        for path in ('scripts/merge_conflict_npm_canary.py', 'scripts/merge_conflict_uv_canary.py',
                     'scripts/merge_conflict_external_check.py', 'tests/test_merge_conflict_uv_profile.py'):
            self.assertFalse(any(fnmatch.fnmatchcase(path, pattern) for pattern in push['paths']))

    def test_manual_and_read_only_pr_qualification_remain(self):
        self.assertIn('workflow_dispatch', self.workflow['on'])
        self.assertIn('scripts/merge_conflict_*.py', self.workflow['on']['pull_request']['paths'])
        self.assertEqual(self.workflow['permissions'], {'contents': 'read'})
        jobs = self.workflow['jobs']
        self.assertEqual(set(jobs), {'boundaries', 'read-token-denial', 'synthetic-transaction'})
        self.assertNotIn('permissions', jobs['boundaries'])
        self.assertNotIn('permissions', jobs['read-token-denial'])
        self.assertEqual(jobs['synthetic-transaction']['permissions'], {'contents': 'write'})
        self.assertEqual(jobs['synthetic-transaction']['needs'], ['boundaries', 'read-token-denial'])
        for job in ('read-token-denial', 'synthetic-transaction'):
            with self.subTest(job=job):
                self.assertEqual(jobs[job]['if'], (
                    "github.repository == 'edithatogo/repository-standards' && "
                    "github.repository_id == '1318044577' && github.ref == 'refs/heads/main' && "
                    "github.event_name == 'workflow_dispatch' && github.run_attempt == 1 && "
                    "vars.F03_TRANSACTION_PIN == format('{0}:{1}', github.sha, github.run_number)"))
                self.assertEqual(jobs[job]['steps'][2]['env']['F03_TRANSACTION_PIN'],
                                 '${{ vars.F03_TRANSACTION_PIN }}')


if __name__ == '__main__':
    unittest.main()
