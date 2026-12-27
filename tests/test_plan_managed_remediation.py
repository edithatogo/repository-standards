import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/plan_managed_remediation.py'


def row(name='example/private-project', violations=None, controls=None, **kw):
    if violations is None:
        violations = ['agents', 'managed:AGENTS.md']
    if controls is None:
        controls = dict.fromkeys(violations, False)
    return {'repository': name, 'violations': violations, 'controls': controls, **kw}


class ManagedPlannerTests(unittest.TestCase):
    def invoke(self, rows, *, limit=25, count=None, summary=True):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            audit, output, public = (root / name for name in ('audit.json', 'plan.json', 'summary.json'))
            audit.write_text(json.dumps({'repository_count': len(rows) if count is None else count,
                                         'repositories': rows}))
            cmd = [sys.executable, str(SCRIPT), '--audit', str(audit), '--output', str(output), '--limit', str(limit)]
            if summary:
                cmd += ['--summary-output', str(public)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            return (result, json.loads(output.read_text()) if output.exists() else None,
                    json.loads(public.read_text()) if public.exists() else None)

    def test_existing_cli_never_reports_automerge_eligibility(self):
        result, plan, _ = self.invoke([row()], summary=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(plan['bounded_operations'][0]['automerge_eligible'])
        self.assertFalse(plan['write_authorized'])
        self.assertFalse(plan['snapshot_verified'])

    def test_public_summary_omits_repository_identities_and_operations(self):
        result, plan, summary = self.invoke([row()])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(summary, json.loads(result.stdout))
        self.assertNotIn('bounded_operations', summary)
        self.assertNotIn('private-project', json.dumps(summary))
        self.assertEqual(plan['bounded_operations'][0]['controls'], ['managed:AGENTS.md'])

    def test_missing_inconsistent_or_unavailable_observation_is_held(self):
        rows = [row('example/unavailable', scan_error={'status': 403}),
                row('example/missing', controls={}),
                row('example/inconsistent', controls={'agents': False, 'managed:AGENTS.md': True}),
                row('example/partial', violations=['scan_unavailable', 'agents'])]
        result, plan, _ = self.invoke(rows)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(plan['held_repository_count'], 4)
        self.assertEqual(plan['total_candidates'], 0)
        self.assertEqual(plan['bounded_operations'], [])

    def test_sort_and_limit_are_deterministic_and_denominators_reconcile(self):
        rows = [row('example/z'), row('example/A'), row('example/no-gap', violations=['harness']),
                row('example/unavailable', scan_error={})]
        result, plan, _ = self.invoke(rows, limit=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(plan['bounded_operations'][0]['repository'], 'example/A')
        self.assertEqual(plan['total_candidates'], 2)
        self.assertEqual(plan['deferred_candidates'], 1)
        self.assertEqual(plan['held_repository_count'], 1)
        self.assertEqual(plan['no_managed_gap_count'], 1)
        self.assertEqual(plan['repository_count'], 4)
        self.assertEqual(self.invoke(list(reversed(rows)), limit=1)[1], plan)

    def test_malformed_duplicate_or_incomplete_inventory_fails_without_output(self):
        for rows, count in (([row(), row('Example/PRIVATE-PROJECT')], None),
                            ([row()], 2), ([row('https://example.com/x')], None),
                            ([row(violations=['agents', 'agents'])], None)):
            with self.subTest(rows=rows, count=count):
                result, plan, summary = self.invoke(rows, count=count)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(plan)
                self.assertIsNone(summary)
                self.assertNotIn('private-project', result.stderr)

    def test_invalid_limit_refused(self):
        for limit in (-1, 0, 101):
            with self.subTest(limit=limit):
                result, plan, summary = self.invoke([row()], limit=limit)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(plan)
                self.assertIsNone(summary)

    def test_workflow_refuses_apply_before_token_and_uploads_only_summary(self):
        import yaml
        workflow = yaml.safe_load((ROOT / '.github/workflows/managed-remediation.yml').read_text())
        job = workflow['jobs']['plan']
        steps = job['steps']
        self.assertEqual(
            job['if'],
            "github.ref == 'refs/heads/main' && inputs.mode != 'canary_apply' && inputs.mode != 'canary_rollback'",
        )
        refusal = next(i for i, s in enumerate(steps) if s.get('name') == 'Refuse unimplemented write mode')
        credential_use = next(i for i, s in enumerate(steps)
                              if 'ESTATE_AUDIT_TOKEN' in s.get('env', {}))
        self.assertLess(refusal, credential_use)
        self.assertEqual(steps[refusal]['if'], 'inputs.apply')
        self.assertIn('exit 2', steps[refusal]['run'])
        checkout = next(s for s in steps if s.get('uses', '').startswith('actions/checkout@'))
        self.assertIs(checkout['with']['persist-credentials'], False)
        upload = [s for s in steps if s.get('uses', '').startswith('actions/upload-artifact@')]
        self.assertEqual(len(upload), 1)
        self.assertEqual(upload[0]['with']['path'], '${{ runner.temp }}/managed-remediation-summary.json')
        self.assertEqual(upload[0]['with']['if-no-files-found'], 'error')
        self.assertIn('--summary-output "$RUNNER_TEMP/managed-remediation-summary.json"',
                      next(s['run'] for s in steps if s.get('name') == 'Simulate and plan'))
