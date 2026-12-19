"""Whole-tree proposals in real disposable Git stores, with independent oracles."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import merge_conflict_candidate as offline
from merge_conflict_repair import MAX_BYTES
from merge_conflict_tree import TreeError, run


class TreeAdapterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='merge-tree-adapter-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / 'objects.git'
        self.repo.mkdir()
        self.output = self.root / 'tree.json'
        self.env = {'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1',
                    'GIT_CONFIG_GLOBAL': os.devnull,
                    'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
                    'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
                    'GIT_AUTHOR_DATE': '2026-01-01T00:00:00Z',
                    'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}
        self.git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')

    def git(self, *args, data=b''):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], input=data,
                                       env=self.env, stderr=subprocess.DEVNULL, timeout=10).decode().strip()

    def commit(self, files, *parents, empty_directory=False):
        folders = {}
        for path, entry in files.items():
            mode, content = entry if isinstance(entry, tuple) else ('100644', entry)
            folder = folders
            parts = path.split('/')
            for part in parts[:-1]:
                folder = folder.setdefault(part, {})
            folder[parts[-1]] = (mode, self.git('hash-object', '-w', '--stdin', data=content))
        if empty_directory:
            folders['empty'] = {}

        def tree(items):
            records = []
            for name, entry in sorted(items.items()):
                mode, kind, oid = ('040000', 'tree', tree(entry)) if isinstance(entry, dict) else (entry[0], 'blob', entry[1])
                records.append(f'{mode} {kind} {oid}\t{name}\0'.encode())
            return self.git('mktree', '-z', data=b''.join(records))

        args = [item for parent in parents for item in ('-p', parent)]
        return self.git('commit-tree', tree(folders), *args, data=b'invented fixture\n')

    def branches(self, path='src/options.json', *, extras=None):
        values = [b'{"left":1,"right":1}\n', b'{"left":2,"right":1}\n', b'{"left":1,"right":3}\n']
        trees = [{path: value, **(extras or {})} for value in values]
        ancestor = self.commit(trees[0])
        head, base = self.commit(trees[1], ancestor), self.commit(trees[2], ancestor)
        self.refs(head, base)
        return ancestor, head, base

    def refs(self, head, base):
        self.git('update-ref', 'refs/heads/main', base)
        self.git('update-ref', 'refs/heads/feature', head)

    def generate(self, head, base, **changes):
        before = self.git('show-ref')
        result = run(**{'repo': self.repo, 'head': head, 'base': base,
                        'allowed_paths': ['src/options.json'], 'output': self.output, **changes})
        self.assertEqual(self.git('show-ref'), before)
        self.assertIs(result['write_authorized'], False)
        self.assertIs(result['merge_authorized'], False)
        self.assertIs(result['model_inference_executed'], False)
        self.assertIs(result['requires_independent_verification'], True)
        self.assertIs(result['consumer_verification_passed'], False)
        return result

    def test_mixed_clean_and_conflicted_paths_and_empty_subtrees_are_preserved(self):
        original = {'src/options.json': b'{"left":1,"right":1}\n', 'left.txt': b'old left\n',
                    'right.txt': b'old right\n', 'remove.txt': b'remove\n'}
        ancestor = self.commit(original, empty_directory=True)
        head_files = {**original, 'src/options.json': b'{"left":2,"right":1}\n',
                      'left.txt': b'new left\n', 'nested/new.txt': b'head addition\n'}
        base_files = {**original, 'src/options.json': b'{"left":1,"right":3}\n',
                      'right.txt': b'new right\n'}
        del base_files['remove.txt']
        head = self.commit(head_files, ancestor, empty_directory=True)
        base = self.commit(base_files, ancestor, empty_directory=True)
        self.refs(head, base)
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'candidate_tree')
        self.assertEqual(result['method'], 'structured_repair')
        tree = result['candidate_tree_sha']
        expected = {**head_files, 'src/options.json': b'{"left":2,"right":3}\n', 'right.txt': b'new right\n'}
        del expected['remove.txt']
        oracle = self.commit(expected, empty_directory=True)
        self.assertEqual(tree, self.git('rev-parse', oracle + '^{tree}'))
        self.assertEqual((result['ancestor_sha'], result['head_sha'], result['base_sha']), (ancestor, head, base))
        self.assertNotEqual(tree, result['conflicted_tree_sha'])
        self.assertEqual(result['candidate_files'][0]['content'], '{"left":2,"right":3}\n')
        envelope = result['candidate_files'][0]
        self.assertEqual(envelope['input_sha256'], {
            name: hashlib.sha256(contents['src/options.json']).hexdigest()
            for name, contents in (('ancestor', original), ('head', head_files), ('base', base_files))})
        self.assertEqual(json.loads(self.output.read_text()), result)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)

    def test_native_clean_tree_keeps_modes_and_reports_protected_clean_edits(self):
        ancestor_files = {'src/a.txt': b'old\n', 'tests/oracle.json': b'{"version":1}\n',
                          'run.sh': ('100755', b'echo old\n'), 'link': ('120000', b'src/a.txt')}
        ancestor = self.commit(ancestor_files)
        head_files = {**ancestor_files, 'src/a.txt': b'head\n'}
        base_files = {**ancestor_files, 'tests/oracle.json': b'{"version":2}\n',
                      'run.sh': ('100755', b'echo new\n')}
        head, base = self.commit(head_files, ancestor), self.commit(base_files, ancestor)
        self.refs(head, base)
        result = self.generate(head, base, allowed_paths=[])
        oracle = self.commit({**base_files, 'src/a.txt': b'head\n'})
        self.assertEqual(result['method'], 'native_git')
        self.assertEqual(result['candidate_tree_sha'], self.git('rev-parse', oracle + '^{tree}'))
        self.assertEqual(result['candidate_files'], [])
        self.assertIn('tests/oracle.json', result['protected_changed_paths'])
        self.assertIs(result['requires_protected_path_review'], True)
        self.assertEqual({row['path'] for row in result['diff_against_base']}, {'src', 'src/a.txt'})
        self.assertIn('tests/oracle.json', {row['path'] for row in result['diff_against_head']})

    def test_verified_unchanged_large_blob_survives_complete_tree_assembly(self):
        large = b'x' * (MAX_BYTES + 1)
        _, head, base = self.branches(extras={'assets/unchanged.bin': large})
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'candidate_tree')
        self.assertEqual(self.git('rev-parse', result['candidate_tree_sha'] + ':assets/unchanged.bin'),
                         self.git('rev-parse', head + ':assets/unchanged.bin'))

    def test_replacement_requires_actual_blob_bytes_after_native_write(self):
        _, head, base = self.branches()
        native = offline._Git.required
        written = {}

        def readback(git, *args, **kwargs):
            result = native(git, *args, **kwargs)
            if args[:3] == ('hash-object', '-w', '--stdin'):
                written['oid'] = result.strip().decode('ascii')
            if args == ('cat-file', 'blob', written.get('oid')):
                return b'{"left":9,"right":3}\n'
            return result

        with patch.object(offline._Git, 'required', readback):
            result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'replacement_blob_mismatch')

    def test_changed_large_blob_still_holds_before_tree_publication(self):
        large = b'x' * (MAX_BYTES + 1)
        ancestor = self.commit({'src/options.json': b'{"left":1,"right":1}\n', 'assets/file.bin': large})
        head = self.commit({'src/options.json': b'{"left":2,"right":1}\n', 'assets/file.bin': large + b'y'}, ancestor)
        base = self.commit({'src/options.json': b'{"left":1,"right":3}\n', 'assets/file.bin': large}, ancestor)
        self.refs(head, base)
        result = self.generate(head, base)
        self.assertEqual((result['disposition'], result['reason']), ('hold', 'content_budget'))
        self.assertIsNone(result['candidate_tree_sha'])

    def test_protected_conflict_is_hard_hold_even_with_allowlist(self):
        _, head, base = self.branches('tests/options.json')
        result = self.generate(head, base, allowed_paths=['tests/options.json'])
        self.assertEqual((result['disposition'], result['hold_category'], result['reason']),
                         ('hold', 'hard', 'protected_path'))
        self.assertIsNone(result['candidate_tree_sha'])

    def test_safe_text_and_json_value_conflicts_have_explicit_semantic_category(self):
        for index, (path, contents) in enumerate((
                ('src/code.txt', (b'old\n', b'head\n', b'base\n')),
                ('src/options.json', (b'{"a":0}\n', b'{"a":1}\n', b'{"a":2}\n')),
                ('src/options.json', (b'{"a":[0]}\n', b'{"a":[1]}\n', b'{"a":[2]}\n')))):
            with self.subTest(path=path, index=index):
                ancestor = self.commit({path: contents[0]})
                head, base = self.commit({path: contents[1]}, ancestor), self.commit({path: contents[2]}, ancestor)
                self.refs(head, base)
                result = self.generate(head, base, allowed_paths=[path], output=self.root / f'semantic-{index}.json')
                self.assertEqual((result['disposition'], result['hold_category']), ('hold', 'semantic'))
                self.assertIsNone(result['candidate_tree_sha'])

    def test_later_protected_conflict_overrides_earlier_semantic_refusal(self):
        ancestor = self.commit({'a.txt': b'old\n', 'tests/z.json': b'{"v":0}\n'})
        head = self.commit({'a.txt': b'head\n', 'tests/z.json': b'{"v":1}\n'}, ancestor)
        base = self.commit({'a.txt': b'base\n', 'tests/z.json': b'{"v":2}\n'}, ancestor)
        self.refs(head, base)
        result = self.generate(head, base, allowed_paths=['a.txt', 'tests/z.json'])
        self.assertEqual((result['hold_category'], result['reason']), ('hard', 'protected_path'))

    def test_malformed_json_does_not_become_agentic_fallback(self):
        ancestor = self.commit({'src/options.json': b'{"a":0}\n'})
        head = self.commit({'src/options.json': b'{"a":1,"a":2}\n'}, ancestor)
        base = self.commit({'src/options.json': b'{"a":3}\n'}, ancestor)
        self.refs(head, base)
        result = self.generate(head, base)
        self.assertEqual((result['hold_category'], result['reason']), ('hard', 'duplicate_json_key'))

    def test_complete_path_budget_cannot_be_bypassed_by_semantic_fallback(self):
        path = 'src/code.txt'
        ancestor = self.commit({path: b'old\n'})
        head = self.commit({path: b'head\n'}, ancestor)
        base = self.commit({path: b'base\n'}, ancestor)
        self.refs(head, base)
        with patch('merge_conflict_tree.MAX_PATH_DEPTH', 1):
            result = self.generate(head, base, allowed_paths=[path])
        self.assertEqual((result['hold_category'], result['reason']), ('hard', 'invalid_complete_tree_path'))

    def test_returned_candidate_revision_or_tree_substitution_is_refused(self):
        ancestor, head, base = self.branches()
        original = offline.run
        for index, key in enumerate(('head_sha', 'base_sha', 'ancestor_sha', 'conflicted_tree_sha')):
            with self.subTest(key=key):
                def forged(**kwargs):
                    result = original(**kwargs)
                    result[key] = 'f' * 40
                    return result
                with patch('merge_conflict_tree.offline.run', side_effect=forged):
                    result = self.generate(head, base, output=self.root / f'identity-{index}.json')
                self.assertEqual((result['disposition'], result['hold_category']), ('hold', 'hard'))
                self.assertIsNone(result['candidate_tree_sha'])

    def test_malicious_envelopes_are_refused_even_when_content_hash_matches(self):
        _, head, base = self.branches()
        original = offline.run
        for index, mutation in enumerate(('input', 'content_hash', 'lost_intent', 'duplicate', 'missing', 'extra_path')):
            with self.subTest(mutation=mutation):
                def forged(**kwargs):
                    result = original(**kwargs)
                    row = result['candidate_files'][0]
                    if mutation == 'input':
                        row['input_sha256']['head'] = '0' * 64
                    elif mutation == 'content_hash':
                        row['content_sha256'] = '0' * 64
                    elif mutation == 'lost_intent':
                        row['content'] = '{"left":2,"right":1}\n'
                        row['content_sha256'] = hashlib.sha256(row['content'].encode()).hexdigest()
                    elif mutation == 'duplicate':
                        result['candidate_files'].append(dict(row))
                    elif mutation == 'missing':
                        result['candidate_files'] = []
                    else:
                        row['path'] = 'src/other.json'
                    return result
                with patch('merge_conflict_tree.offline.run', side_effect=forged):
                    result = self.generate(head, base, output=self.root / f'envelope-{index}.json')
                self.assertEqual((result['disposition'], result['hold_category']), ('hold', 'hard'))
                self.assertIsNone(result['candidate_tree_sha'])

    def test_unexpected_authority_or_schema_in_candidate_receipt_is_refused(self):
        _, head, base = self.branches()
        original = offline.run
        for index, (key, value) in enumerate((('write_authorized', True), ('schema_version', True),
                                             ('surprise', 'untrusted'))):
            def forged(**kwargs):
                result = original(**kwargs)
                result[key] = value
                return result
            with patch('merge_conflict_tree.offline.run', side_effect=forged):
                result = self.generate(head, base, output=self.root / f'shape-{index}.json')
            self.assertEqual(result['disposition'], 'hold')

    def test_existing_inside_repo_and_symlink_outputs_are_preserved(self):
        _, head, base = self.branches()
        self.output.write_text('existing')
        for destination in (self.output, self.repo / 'new.json'):
            with self.subTest(destination=destination), self.assertRaises(TreeError):
                self.generate(head, base, output=destination)
        self.assertEqual(self.output.read_text(), 'existing')
        self.assertFalse((self.repo / 'new.json').exists())
        link = self.root / 'link.json'
        link.symlink_to(self.output)
        with self.assertRaises(TreeError):
            self.generate(head, base, output=link)
        self.assertEqual(self.output.read_text(), 'existing')

    def test_noop_native_tree_is_advisory_with_empty_diff(self):
        commit = self.commit({'src/options.json': b'{"a":0}\n'})
        self.refs(commit, commit)
        result = self.generate(commit, commit, allowed_paths=[])
        self.assertEqual(result['candidate_tree_sha'], self.git('rev-parse', commit + '^{tree}'))
        self.assertEqual(result['diff_against_head'], [])
        self.assertEqual(result['diff_against_base'], [])

    def test_complete_inventory_and_report_budgets_hold_without_partial_proposals(self):
        _, head, base = self.branches(extras={'a.txt': b'left\n', 'b.txt': b'right\n'})
        with patch('merge_conflict_tree.MAX_INVENTORY_ENTRIES', 2):
            first = self.generate(head, base)
        self.assertEqual((first['disposition'], first['reason']), ('hold', 'complete_inventory_budget'))
        with patch('merge_conflict_tree.MAX_REPORT_BYTES', 1024):
            second = self.generate(head, base, output=self.root / 'report-budget.json')
        self.assertEqual((second['disposition'], second['reason']), ('hold', 'report_budget'))
        self.assertEqual(second['candidate_files'], [])
        self.assertLessEqual((self.root / 'report-budget.json').stat().st_size, 1024)

    def test_multiple_conflict_envelopes_are_applied_to_one_complete_tree(self):
        before = {'one/a.json': b'{"x":0,"y":0}\n', 'two/b.json': b'{"x":0,"y":0}\n'}
        ancestor = self.commit(before)
        head = self.commit({path: b'{"x":1,"y":0}\n' for path in before}, ancestor)
        base = self.commit({path: b'{"x":0,"y":2}\n' for path in before}, ancestor)
        self.refs(head, base)
        result = self.generate(head, base, allowed_paths=sorted(before))
        expected = self.commit({path: b'{"x":1,"y":2}\n' for path in before})
        self.assertEqual(result['candidate_tree_sha'], self.git('rev-parse', expected + '^{tree}'))
        self.assertEqual([row['path'] for row in result['candidate_files']], sorted(before))

    def test_cli_returns_zero_only_for_complete_tree_and_two_for_hold(self):
        _, head, base = self.branches()
        script = Path(__file__).resolve().parents[1] / 'scripts/merge_conflict_tree.py'
        for index, allow, expected in ((0, 'src/options.json', 0), (1, 'src/other.json', 2)):
            result = subprocess.run([sys.executable, str(script), '--repo', str(self.repo),
                                     '--head', head, '--base', base, '--allow-path', allow,
                                     '--output', str(self.root / f'cli-{index}.json')],
                                    capture_output=True, timeout=20, check=False)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(result.stdout, b'')


if __name__ == '__main__':
    unittest.main()
