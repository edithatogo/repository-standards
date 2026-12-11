"""Behavioral contract tests for the offline work-package resolver."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import work_packages as wp

SHA = '1' * 40
OTHER_SHA = '2' * 40


class WorkPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'docs').mkdir()
        (self.root / 'docs/policy.md').write_text('# Policy\n', encoding='utf-8')
        self.receipt = b'{"outcome": "unknown"}\n'
        (self.root / 'receipt.json').write_bytes(self.receipt)
        self.dag = {'milestones': [
            {'id': 'T00.1', 'status': 'complete', 'requires': []},
            {'id': 'T00.2', 'status': 'in_progress', 'requires': ['T00.1']},
            {'id': 'T00.3', 'status': 'pending', 'requires': ['T00.2']},
            {'id': 'T00.4', 'status': 'blocked_external', 'requires': []},
            {'id': 'T00.5', 'status': 'conditional', 'requires': []},
        ]}
        self.package = {
            'id': 'WP-01', 'objective': 'Receive coherent maintenance',
            'status': 'active', 'milestones': ['T00.2'], 'integrator': 'agent/root',
            'branch': 'work/package-one', 'pull_request': 12,
            'acceptance': ['Current candidate passes existing gates'],
            'context': ['docs/policy.md'],
            'writers': [{'owner': 'agent/policy', 'paths': ['docs/']},
                        {'owner': 'agent/root', 'paths': ['receipt.json']}],
            'evidence': [{'kind': 'execution', 'path': 'receipt.json',
                          'sha256': hashlib.sha256(self.receipt).hexdigest(),
                          'source_sha': SHA}],
            'exclusions': ['No scientific acceptance'],
        }
        self.manifest = {'schema_version': 1, 'repository': 'owner/repo',
                         'packages': [self.package]}
        self.snapshot = {'repository': 'owner/repo', 'base_sha': OTHER_SHA,
                         'head_sha': SHA, 'open_prs': [
                             {'number': 12, 'head_sha': SHA, 'base_sha': OTHER_SHA,
                              'files': ['docs/policy.md'], 'package_id': 'WP-01'}]}

    def errors(self, snapshot=None):
        return wp.validate_manifest(self.manifest, self.dag, self.root, snapshot)

    def test_valid_package_and_dag(self):
        self.assertEqual(self.errors(self.snapshot), [])

    def test_root_and_package_shape_are_strict(self):
        self.manifest['scheduler'] = True
        self.assertTrue(self.errors())
        del self.manifest['scheduler']
        self.package['status'] = 'green'
        self.assertTrue(self.errors())
        self.package['status'] = 'active'
        self.package['pull_request'] = True
        self.assertTrue(self.errors())
        self.package['pull_request'] = 12
        del self.package['acceptance']
        self.assertTrue(self.errors())

    def test_git_invalid_branch_components_rejected(self):
        for branch in ('work/foo.lock/bar', 'work/.hidden/name', 'work/./name'):
            with self.subTest(branch=branch):
                self.package['branch'] = branch
                self.assertTrue(any('invalid branch' in e for e in self.errors()))

    def test_bad_shapes_report_errors_without_exception(self):
        for bad in [None, [], {'packages': None}, {'schema_version': 1,
                    'repository': 'owner/repo', 'packages': [None]}]:
            with self.subTest(bad=bad):
                self.assertTrue(wp.validate_manifest(bad, self.dag, self.root))
        for bad in [None, {}, {'milestones': [None]}]:
            self.assertTrue(wp.validate_manifest(self.manifest, bad, self.root))

    def test_duplicate_ids_branches_prs_and_milestones(self):
        duplicate = copy.deepcopy(self.package)
        self.manifest['packages'].append(duplicate)
        errors = self.errors()
        self.assertTrue(any('duplicate package' in e for e in errors))
        self.assertTrue(any('branch' in e for e in errors))
        self.assertTrue(any('pull request' in e for e in errors))
        self.package['milestones'].append('T00.2')
        self.assertTrue(self.errors())

    def test_unknown_milestone_and_dag_edges_and_cycle(self):
        self.package['milestones'] = ['invented']
        self.assertTrue(any('unknown milestone' in e for e in self.errors()))
        self.package['milestones'] = ['T00.2']
        self.dag['milestones'][0]['requires'] = ['missing']
        self.assertTrue(any('unknown prerequisite' in e for e in self.errors()))
        self.dag['milestones'][0]['requires'] = ['T00.2']
        self.assertTrue(any('cycle' in e for e in self.errors()))

    def test_only_dependency_ready_nonheld_milestones(self):
        self.assertEqual(wp.ready_milestones(self.dag), ['T00.2'])
        self.dag['milestones'][1]['status'] = 'complete'
        self.assertEqual(wp.ready_milestones(self.dag), ['T00.3'])

    def test_malformed_dag_cannot_return_success(self):
        self.dag['milestones'][0]['requires'] = ['missing']
        with self.assertRaises(ValueError):
            wp.ready_milestones(self.dag)

    def test_literal_path_validation(self):
        for path in ['../outside', '/etc/passwd', 'docs/../x', './docs/policy.md',
                     'docs//policy.md', 'docs\\policy.md', 'C:/x', 'docs/*.md', '.git/config']:
            with self.subTest(path=path):
                self.package['context'] = [path]
                self.assertTrue(self.errors())

    def test_missing_context_and_directory_are_rejected(self):
        self.package['context'] = ['missing.md']
        self.assertTrue(self.errors())
        self.package['context'] = ['docs']
        self.assertTrue(self.errors())

    def test_symlink_file_and_parent_rejected(self):
        (self.root / 'alias.md').symlink_to(self.root / 'docs/policy.md')
        self.package['context'] = ['alias.md']
        self.assertTrue(self.errors())
        (self.root / 'alias-dir').symlink_to(self.root / 'docs', target_is_directory=True)
        self.package['context'] = ['alias-dir/policy.md']
        self.assertTrue(self.errors())

    def test_nonexistent_writer_path_is_supported_but_escape_is_not(self):
        self.package['writers'][0]['paths'] = ['new-file.py']
        self.assertEqual(self.errors(), [])
        self.package['writers'][0]['paths'] = ['../other/']
        self.assertTrue(self.errors())

    def test_one_writer_per_overlapping_path(self):
        self.package['writers'][1]['paths'] = ['docs/policy.md']
        self.assertTrue(any('ownership overlap' in e for e in self.errors()))

    def test_directory_prefix_has_component_boundary(self):
        self.package['writers'][1]['paths'] = ['docs-other/new.md']
        self.assertEqual(self.errors(), [])

    def test_nested_directory_and_exact_directory_name_overlap(self):
        self.package['writers'][1]['paths'] = ['docs/nested/']
        self.assertTrue(self.errors())
        self.package['writers'][1]['paths'] = ['docs']
        self.assertTrue(self.errors())

    def test_cross_package_active_ownership_conflict(self):
        second = copy.deepcopy(self.package)
        second.update(id='WP-02', branch='work/two', pull_request=13)
        self.manifest['packages'].append(second)
        self.assertTrue(any('ownership overlap' in e for e in self.errors()))
        second['status'] = 'received'
        second['evidence'] = [{**second['evidence'][0], 'kind': kind}
                              for kind in ('acceptance', 'receiving')]
        self.assertEqual(self.errors(), [])

    def test_open_pr_overlap_without_package_is_conflict(self):
        self.snapshot['open_prs'].append({'number': 13, 'head_sha': SHA,
            'base_sha': OTHER_SHA, 'files': ['docs/policy.md']})
        self.assertTrue(any('open PR 13' in e for e in self.errors(self.snapshot)))

    def test_same_pr_cannot_mask_wrong_declared_package(self):
        self.snapshot['open_prs'][0]['package_id'] = 'WP-OTHER'
        self.assertTrue(self.errors(self.snapshot))

    def test_owned_pr_changed_paths_must_be_declared(self):
        self.snapshot['open_prs'][0]['files'] = ['unowned.py']
        self.assertTrue(any('unowned' in e for e in self.errors(self.snapshot)))

    def test_explicit_changed_path_check(self):
        self.assertEqual(wp.check_conflicts(self.manifest, changed_paths=['docs/new.md'],
                                         package_id='WP-01'), [])
        self.assertTrue(wp.check_conflicts(self.manifest, changed_paths=['other.py'],
                                          package_id='WP-01'))
        self.assertTrue(wp.check_conflicts(self.manifest, changed_paths=['../outside'],
                                          package_id='WP-01'))

    def test_snapshot_shape_repository_and_shas_checked(self):
        for key, value in [('repository', 'other/repo'), ('head_sha', 'main'),
                           ('open_prs', None)]:
            snapshot = copy.deepcopy(self.snapshot)
            snapshot[key] = value
            self.assertTrue(self.errors(snapshot))
        self.snapshot['open_prs'].append(copy.deepcopy(self.snapshot['open_prs'][0]))
        self.assertTrue(self.errors(self.snapshot))

    def test_context_is_deterministic_and_bound_to_inputs(self):
        result = wp.resolve_context(self.manifest, self.dag, self.root, 'WP-01', self.snapshot)
        again = wp.resolve_context(self.manifest, self.dag, self.root, 'WP-01', self.snapshot)
        self.assertEqual(result, again)
        self.assertEqual([x['id'] for x in result['milestones']], ['T00.1', 'T00.2'])
        self.assertEqual(result['context'][0]['sha256'],
                         hashlib.sha256(b'# Policy\n').hexdigest())
        self.assertNotIn('text', result['context'][0])
        self.assertFalse(result['authority']['write_authorized'])
        self.assertEqual(result['snapshot']['freshness'], 'unknown')
        self.assertEqual(result['snapshot']['observation']['head_sha'], SHA)

    def test_snapshot_absence_and_changed_bytes_stay_explicit(self):
        result = wp.resolve_context(self.manifest, self.dag, self.root, 'WP-01')
        self.assertEqual(result['snapshot']['status'], 'not_supplied')
        original = result['context'][0]['sha256']
        (self.root / 'docs/policy.md').write_text('changed', encoding='utf-8')
        self.assertNotEqual(wp.resolve_context(self.manifest, self.dag, self.root,
                            'WP-01')['context'][0]['sha256'], original)

    def test_unknown_package_and_invalid_inputs_refused(self):
        with self.assertRaises(ValueError):
            wp.resolve_context(self.manifest, self.dag, self.root, 'missing')
        self.package['context'] = ['missing.md']
        with self.assertRaises(ValueError):
            wp.resolve_context(self.manifest, self.dag, self.root, 'WP-01')

    def test_reconciliation_reports_hash_and_declared_source_without_acceptance(self):
        report = wp.reconcile_evidence(self.manifest, self.root, 'WP-01', self.snapshot)
        row = report['evidence'][0]
        self.assertEqual(row['integrity'], 'match')
        self.assertEqual(row['source_binding'], 'matches_snapshot_declaration')
        self.assertEqual(report['proposed_status_transitions'], [])
        self.assertFalse(report['authority']['scientific_acceptance'])
        self.assertFalse(report['authority']['write_authorized'])

    def test_reconciliation_missing_mismatched_and_unbound_evidence(self):
        (self.root / 'receipt.json').write_text('changed', encoding='utf-8')
        report = wp.reconcile_evidence(self.manifest, self.root, 'WP-01', self.snapshot)
        self.assertEqual(report['evidence'][0]['integrity'], 'mismatch')
        (self.root / 'receipt.json').unlink()
        report = wp.reconcile_evidence(self.manifest, self.root, 'WP-01')
        self.assertEqual(report['evidence'][0]['integrity'], 'missing')
        self.assertEqual(report['evidence'][0]['source_binding'], 'unknown')

    def test_reconciliation_source_mismatch_or_omission_is_not_bound(self):
        self.package['evidence'][0]['source_sha'] = OTHER_SHA
        row = wp.reconcile_evidence(self.manifest, self.root, snapshot=self.snapshot)['evidence'][0]
        self.assertEqual(row['source_binding'], 'different_source')
        del self.package['evidence'][0]['source_sha']
        row = wp.reconcile_evidence(self.manifest, self.root, snapshot=self.snapshot)['evidence'][0]
        self.assertEqual(row['source_binding'], 'unknown')

    def test_reconciliation_rejects_unsafe_or_invalid_input(self):
        self.package['evidence'][0]['path'] = '../outside'
        with self.assertRaises(ValueError):
            wp.reconcile_evidence(self.manifest, self.root)
        self.package['evidence'][0]['path'] = 'receipt.json'
        self.package['evidence'][0]['sha256'] = 'no'
        with self.assertRaises(ValueError):
            wp.reconcile_evidence(self.manifest, self.root)

    def test_evidence_digest_mismatch_is_validation_error(self):
        self.package['evidence'][0]['sha256'] = '0' * 64
        self.assertTrue(any('evidence digest mismatch' in e for e in self.errors()))

    def test_file_budget_prevents_unbounded_reads(self):
        (self.root / 'docs/policy.md').write_bytes(b'a' * (wp.MAX_FILE_BYTES + 1))
        self.assertTrue(self.errors())

    def test_cli_prints_json_without_changing_inputs(self):
        for name, value in [('manifest.json', self.manifest), ('dag.json', self.dag)]:
            (self.root / name).write_text(json.dumps(value), encoding='utf-8')
        before = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        script = Path(wp.__file__)
        result = subprocess.run([sys.executable, str(script), '--root', str(self.root),
            '--manifest', 'manifest.json', '--dag', 'dag.json', 'context', 'WP-01'],
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['package']['id'], 'WP-01')
        after = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_received_status_requires_distinct_source_bound_receipts(self):
        self.package['status'] = 'received'
        self.assertTrue(self.errors())
        self.package['evidence'] = [{**self.package['evidence'][0], 'kind': kind}
                                    for kind in ('acceptance', 'receiving')]
        self.assertEqual(self.errors(), [])
        del self.package['evidence'][1]['source_sha']
        self.assertTrue(self.errors())

    def test_arbitrary_field_shapes_do_not_escape_validation(self):
        for key in self.package:
            for value in (None, False, {}, [None], 1):
                manifest = copy.deepcopy(self.manifest)
                manifest['packages'][0][key] = value
                with self.subTest(key=key, value=value):
                    errors = wp.validate_manifest(manifest, self.dag, self.root)
                    self.assertIsInstance(errors, list)

    def test_cli_non_utf8_json_reports_failure(self):
        (self.root / 'manifest.json').write_bytes(b'\xff\xff\x00')
        result = subprocess.run([sys.executable, str(Path(wp.__file__)), 'validate',
            '--root', str(self.root), '--manifest', 'manifest.json', '--dag', 'dag.json'],
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('errors', json.loads(result.stdout))
        self.assertNotIn('Traceback', result.stderr)

    def test_cli_reconcile_keeps_observations_but_fails_invalid_dag(self):
        self.dag['milestones'][0]['requires'] = ['unknown']
        for name, value in [('manifest.json', self.manifest), ('dag.json', self.dag)]:
            (self.root / name).write_text(json.dumps(value), encoding='utf-8')
        result = subprocess.run([sys.executable, str(Path(wp.__file__)), 'reconcile',
            '--root', str(self.root), '--manifest', 'manifest.json', '--dag', 'dag.json'],
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report['evidence'][0]['integrity'], 'match')
        self.assertTrue(any('unknown prerequisite' in error for error in report['errors']))

    def test_cli_failure_is_json_and_nonzero(self):
        result = subprocess.run([sys.executable, str(Path(wp.__file__)), 'validate',
            '--root', str(self.root), '--manifest', '../escape.json', '--dag', 'dag.json'],
            capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('errors', json.loads(result.stdout))


if __name__ == '__main__':
    unittest.main()
