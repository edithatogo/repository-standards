"""Only the remote transaction source closure may trigger a live ref canary."""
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
            guard = jobs[job]['if']
            self.assertIn("github.repository == 'edithatogo/repository-standards'", guard)
            self.assertIn("github.ref == 'refs/heads/main'", guard)
            self.assertIn("(github.event_name == 'push' || github.event_name == 'workflow_dispatch')", guard)


if __name__ == '__main__':
    unittest.main()
