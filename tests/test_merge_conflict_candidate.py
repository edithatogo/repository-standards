"""Native offline candidate generation in invented, disposable bare repositories."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import merge_conflict_candidate as candidate
from merge_conflict_candidate import CandidateError, run
from merge_conflict_repair import MAX_BYTES


class CandidateCliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='merge-candidate-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / 'objects.git'
        self.repo.mkdir()
        self.output = self.root / 'candidate.json'
        self.env = {'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1',
                    'GIT_CONFIG_GLOBAL': os.devnull,
                    'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
                    'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
                    'GIT_AUTHOR_DATE': '2026-01-01T00:00:00Z',
                    'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}
        self.git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')

    def git(self, *args, data=b''):
        return subprocess.check_output(['git', '-C', str(self.repo), *args],
                                       input=data, env=self.env, stderr=subprocess.DEVNULL,
                                       timeout=10).decode().strip()

    def commit(self, files, *parents):
        directories = {}
        for path, entry in files.items():
            mode, content = entry if isinstance(entry, tuple) else ('100644', entry)
            folder = directories
            parts = path.split('/')
            for part in parts[:-1]:
                folder = folder.setdefault(part, {})
            folder[parts[-1]] = (mode, self.git('hash-object', '-w', '--stdin', data=content))

        def tree(items):
            entries = []
            for path, entry in sorted(items.items()):
                mode, kind, oid = ('040000', 'tree', tree(entry)) if isinstance(entry, dict) else (entry[0], 'blob', entry[1])
                entries.append(f'{mode} {kind} {oid}\t{path}\0'.encode())
            return self.git('mktree', '-z', data=b''.join(entries))

        args = [item for parent in parents for item in ('-p', parent)]
        return self.git('commit-tree', tree(directories), *args, data=b'invented fixture\n')

    def branches(self, *, path='src/options.json', extra=False):
        ancestor_files = {path: b'{"left":1,"right":1}\n'}
        head_files = {path: b'{"left":2,"right":1}\n'}
        base_files = {path: b'{"left":1,"right":3}\n'}
        if extra:
            ancestor_files['src/other.json'] = b'{"a":1,"b":1}\n'
            head_files['src/other.json'] = b'{"a":2,"b":1}\n'
            base_files['src/other.json'] = b'{"a":1,"b":2}\n'
        ancestor = self.commit(ancestor_files)
        head = self.commit(head_files, ancestor)
        base = self.commit(base_files, ancestor)
        self.git('update-ref', 'refs/heads/main', base)
        self.git('update-ref', 'refs/heads/feature', head)
        return ancestor, head, base

    def generate(self, head, base, **changes):
        return run(**{'repo': self.repo, 'head': head, 'base': base,
                      'allowed_paths': ['src/options.json'], 'output': self.output, **changes})

    def test_json_conflict_produces_exact_bound_proposal_without_changing_refs(self):
        ancestor, head, base = self.branches()
        before = self.git('show-ref')
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'repair_candidate')
        self.assertEqual((result['ancestor_sha'], result['head_sha'], result['base_sha']),
                         (ancestor, head, base))
        self.assertEqual(len(result['candidate_files']), 1)
        self.assertIsNone(result['native_tree_sha'])
        self.assertIsNone(result['repaired_tree_sha'])
        self.assertEqual(self.git('cat-file', '-t', result['conflicted_tree_sha']), 'tree')
        self.assertEqual(json.loads(result['candidate_files'][0]['content']), {'left': 2, 'right': 3})
        self.assertEqual(json.loads(self.output.read_text()), result)
        self.assertEqual(self.git('show-ref'), before)
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])
        self.assertFalse(result['remote_freshness_verified'])
        self.assertTrue(result['requires_independent_verification'])

    def test_native_clean_merge_returns_only_advisory_tree(self):
        ancestor = self.commit({'src/left.txt': b'left\n', 'src/right.txt': b'right\n'})
        head = self.commit({'src/left.txt': b'head\n', 'src/right.txt': b'right\n'}, ancestor)
        base = self.commit({'src/left.txt': b'left\n', 'src/right.txt': b'base\n'}, ancestor)
        result = self.generate(head, base, allowed_paths=[])
        self.assertEqual(result['disposition'], 'native_candidate_tree')
        self.assertEqual(result['candidate_files'], [])
        self.assertEqual(self.git('show', result['native_tree_sha'] + ':src/left.txt'), 'head')
        self.assertEqual(self.git('show', result['native_tree_sha'] + ':src/right.txt'), 'base')
        self.assertFalse(result['merge_authorized'])

    def test_protected_conflict_is_held_despite_allowlist(self):
        _, head, base = self.branches(path='tests/options.json')
        result = self.generate(head, base, allowed_paths=['tests/options.json'])
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['candidate_files'], [])
        self.assertEqual(result['reason'], 'protected_path')

    def test_undeclared_second_conflict_prevents_partial_candidate_artifact(self):
        _, head, base = self.branches(extra=True)
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['candidate_files'], [])
        self.assertIsNone(result['native_tree_sha'])
        self.assertNotIn('content', self.output.read_text())

    def test_missing_or_symbolic_identity_is_held_without_substituting_head(self):
        _, head, base = self.branches()
        for index, bad in enumerate(('HEAD', 'f' * 40)):
            with self.subTest(bad=bad):
                result = self.generate(bad, base, output=self.root / f'held-{index}.json')
                self.assertEqual(result['disposition'], 'hold')
                self.assertEqual(result['candidate_files'], [])
        self.assertNotEqual(head, base)

    def test_inside_repo_output_and_existing_output_are_rejected_before_writes(self):
        _, head, base = self.branches()
        with self.assertRaises(CandidateError):
            self.generate(head, base, output=self.repo / 'candidate.json')
        self.assertFalse((self.repo / 'candidate.json').exists())
        self.output.write_text('existing data')
        with self.assertRaises(CandidateError):
            self.generate(head, base)
        self.assertEqual(self.output.read_text(), 'existing data')

    def test_symlink_store_and_alternate_objects_are_rejected(self):
        _, head, base = self.branches()
        alias = self.root / 'alias'
        alias.symlink_to(self.repo, target_is_directory=True)
        first = self.generate(head, base, repo=alias)
        self.assertEqual(first['disposition'], 'hold')
        alternate = self.repo / 'objects/info/alternates'
        alternate.write_text('/nonexistent/objects\n')
        second = self.generate(head, base, output=self.root / 'alternate.json')
        self.assertEqual(second['disposition'], 'hold')

    def test_git_root_redirects_are_held_without_writing_shared_objects_or_refs(self):
        _, head, base = self.branches()
        for kind in ('commondir', 'parent_discovery', 'gitfile'):
            with self.subTest(kind=kind):
                alias = self.repo / 'nested' if kind == 'parent_discovery' else self.root / (kind + '.git')
                alias.mkdir()
                if kind == 'commondir':
                    subprocess.check_output(['git', '-C', str(alias), 'init', '--bare',
                                             '--initial-branch=main', '--template=', '--object-format=sha1'],
                                            env=self.env, stderr=subprocess.DEVNULL, timeout=10)
                    (alias / 'commondir').write_text(str(self.repo) + '\n')
                elif kind == 'gitfile':
                    (alias / '.git').write_text('gitdir: ' + str(self.repo) + '\n')
                common = subprocess.check_output(
                    ['git', '-C', str(alias), 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                    env=self.env, stderr=subprocess.DEVNULL, timeout=10).decode().strip()
                self.assertEqual(common, str(self.repo))
                before = {str(path.relative_to(self.repo)): path.read_bytes()
                          for folder in ('objects', 'refs') for path in (self.repo / folder).rglob('*')
                          if path.is_file()}
                result = self.generate(head, base, repo=alias, output=self.root / (kind + '.json'))
                self.assertEqual(result['disposition'], 'hold')
                self.assertEqual(result['reason'], 'repository_layout_required' if kind == 'parent_discovery'
                                 else 'unsupported_repository_metadata')
                self.assertEqual(result['candidate_files'], [])
                self.assertEqual(before, {str(path.relative_to(self.repo)): path.read_bytes()
                                         for folder in ('objects', 'refs') for path in (self.repo / folder).rglob('*')
                                         if path.is_file()})

    def test_layout_entries_must_be_owned_regular_file_and_directories(self):
        for name in ('HEAD', 'objects', 'refs'):
            with self.subTest(name=name):
                entry = self.repo / name
                saved = self.root / ('saved-' + name)
                entry.rename(saved)
                try:
                    for linked in (False, True):
                        with self.subTest(linked=linked):
                            if linked:
                                entry.symlink_to(saved, target_is_directory=name != 'HEAD')
                            with self.assertRaisesRegex(CandidateError, '^repository_layout_required$'):
                                candidate._store(self.repo)
                            if linked:
                                entry.unlink()
                finally:
                    if entry.is_symlink():
                        entry.unlink()
                    saved.rename(entry)
        self.assertEqual(candidate._store(self.repo), self.repo)

    def test_merge_driver_cannot_run(self):
        _, head, base = self.branches()
        marker = self.root / 'must-not-exist'
        self.git('config', 'merge.untrusted.driver', f'touch {marker}')
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'hold')
        self.assertFalse(marker.exists())

    def test_mode_and_binary_conflicts_are_held(self):
        for i, mode in enumerate(('120000', '100755', '100644')):
            with self.subTest(mode=mode):
                root = self.commit({'src/options.json': (mode, b'a\x00b' if i == 2 else b'old')})
                head = self.commit({'src/options.json': (mode, b'c\x00d' if i == 2 else b'head')}, root)
                base = self.commit({'src/options.json': (mode, b'e\x00f' if i == 2 else b'base')}, root)
                result = self.generate(head, base, output=self.root / f'mode-{i}.json')
                self.assertEqual(result['disposition'], 'hold')
                self.assertEqual(result['candidate_files'], [])

    def test_rename_conflict_is_not_reconstructed_from_unrelated_paths(self):
        ancestor = self.commit({'src/options.json': b'{"value":1}\n'})
        head = self.commit({'src/head-name.json': b'{"value":1}\n'}, ancestor)
        base = self.commit({'src/base-name.json': b'{"value":1}\n'}, ancestor)
        result = self.generate(head, base, allowed_paths=['src/options.json', 'src/head-name.json', 'src/base-name.json'])
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['candidate_files'], [])

    def test_multiple_merge_bases_are_held_even_if_git_can_construct_virtual_base(self):
        root = self.commit({'src/options.json': b'{"value":0}\n'})
        a = self.commit({'src/options.json': b'{"value":1}\n'}, root)
        b = self.commit({'src/options.json': b'{"value":2}\n'}, root)
        head = self.commit({'src/options.json': b'{"value":3}\n'}, a, b)
        base = self.commit({'src/options.json': b'{"value":4}\n'}, b, a)
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'ambiguous_merge_base')

    def test_oversized_clean_tree_is_held_before_any_candidate_is_emitted(self):
        blob = self.git('hash-object', '-w', '--stdin', data=b'shared tiny content\n')
        tree = self.git('mktree', '-z', data=b''.join(
            f'100644 blob {blob}\tfile-{number:05}.txt\0'.encode() for number in range(4097)))
        commit = self.git('commit-tree', tree, data=b'oversized invented tree\n')
        result = self.generate(commit, commit)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'tree_budget')
        self.assertIsNone(result['native_tree_sha'])
        self.assertEqual(result['candidate_files'], [])

    def test_unchanged_large_blobs_are_preserved_without_extracting_contents(self):
        large = b'\x00' * (MAX_BYTES + 1)
        files = {'registry/large.json': large, 'bin/unchanged': ('100755', large),
                 'src/left.txt': b'left\n', 'src/right.txt': b'right\n'}
        ancestor = self.commit(files)
        head = self.commit({**files, 'src/left.txt': b'head\n'}, ancestor)
        base = self.commit({**files, 'src/right.txt': b'base\n'}, ancestor)
        calls, original = [], candidate._Git.call

        def record(git, *args, **kwargs):
            calls.append(args)
            return original(git, *args, **kwargs)

        with mock.patch.object(candidate._Git, 'call', record):
            result = self.generate(head, base, allowed_paths=[])
        self.assertEqual(result['disposition'], 'native_candidate_tree')
        for path in ('registry/large.json', 'bin/unchanged'):
            self.assertEqual(self.git('ls-tree', result['native_tree_sha'], '--', path),
                             self.git('ls-tree', ancestor, '--', path))
        self.assertFalse(any(args[:2] == ('cat-file', 'blob') for args in calls))
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])

    def test_small_json_conflict_is_repaired_beside_an_unchanged_large_blob(self):
        large = b'x' * (MAX_BYTES + 1)
        files = {'package-lock.json': large, 'src/options.json': b'{"left":1,"right":1}\n'}
        ancestor = self.commit(files)
        head = self.commit({**files, 'src/options.json': b'{"left":2,"right":1}\n'}, ancestor)
        base = self.commit({**files, 'src/options.json': b'{"left":1,"right":3}\n'}, ancestor)
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'repair_candidate')
        self.assertEqual([item['path'] for item in result['candidate_files']], ['src/options.json'])
        self.assertEqual(json.loads(result['candidate_files'][0]['content']), {'left': 2, 'right': 3})
        self.assertFalse(result['merge_authorized'])

    def test_native_conflict_marker_blob_must_fit_even_when_all_inputs_fit(self):
        payload = 'x' * (MAX_BYTES // 2 + 1024)
        stages = [json.dumps({'payload': payload, 'left': left, 'right': right},
                             separators=(',', ':')).encode() + b'\n'
                  for left, right in ((1, 1), (2, 1), (1, 3))]
        self.assertLessEqual(max(map(len, stages)), MAX_BYTES)
        ancestor = self.commit({'src/options.json': stages[0]})
        head = self.commit({'src/options.json': stages[1]}, ancestor)
        base = self.commit({'src/options.json': stages[2]}, ancestor)
        native = subprocess.run(['git', '-C', str(self.repo), 'merge-tree', '--write-tree', head, base],
                                env=self.env, capture_output=True, timeout=10, check=False)
        self.assertEqual(native.returncode, 1)
        tree = native.stdout.splitlines()[0].decode('ascii')
        self.assertGreater(int(self.git('cat-file', '-s', tree + ':src/options.json')), MAX_BYTES)
        result = self.generate(head, base)
        self.assertEqual((result['disposition'], result['reason']), ('hold', 'content_budget'))
        self.assertEqual(result['candidate_files'], [])

    def test_changed_large_paths_modes_and_aliases_keep_the_content_limit(self):
        large = b'x' * (MAX_BYTES + 1)
        files = {'src/large.txt': large}
        ancestor = self.commit(files)
        cases = [
            {'src/large.txt': large + b'changed'},
            {'src/large.txt': ('100755', large)},
            {},
            {**files, 'src/alias.txt': large},
            {'src/Large.txt': large},
        ]
        for index, changed in enumerate(cases):
            with self.subTest(index=index):
                head = self.commit(changed, ancestor)
                result = self.generate(head, ancestor, output=self.root / f'changed-{index}.json')
                self.assertEqual((result['disposition'], result['reason']), ('hold', 'content_budget'))
                self.assertEqual(result['candidate_files'], [])
        empty = self.commit({})
        added = self.commit(files, empty)
        result = self.generate(added, empty, output=self.root / 'added.json')
        self.assertEqual((result['disposition'], result['reason']), ('hold', 'content_budget'))
        symlink = self.commit({'src/link': ('120000', large)})
        result = self.generate(symlink, symlink, output=self.root / 'symlink.json')
        self.assertEqual((result['disposition'], result['reason']), ('hold', 'content_budget'))

    def test_output_inventory_must_preserve_every_unchanged_large_path(self):
        large = b'x' * (MAX_BYTES + 1)
        files = {'src/large.txt': large, 'src/small.txt': b'old\n'}
        ancestor = self.commit(files)
        git = candidate._Git(self.repo)
        _, sources, _ = candidate._preflight(git, ancestor, ancestor)
        ordinary = candidate._tree(git, self.commit({**files, 'src/small.txt': b'new\n'}, ancestor))
        candidate._blob_limits(git, (ordinary,), source_inventories=sources)
        for index, changed in enumerate((
                {'src/small.txt': b'old\n'},
                {**files, 'src/large.txt': b'short replacement'},
                {**files, 'src/large.txt': ('100755', large)},
                {**files, 'src/alias.txt': large})):
            with self.subTest(index=index):
                result = candidate._tree(git, self.commit(changed, ancestor))
                with self.assertRaisesRegex(CandidateError, '^content_budget$'):
                    candidate._blob_limits(git, (result,), source_inventories=sources)

    def test_attributes_removed_by_both_branches_remain_a_hold(self):
        ancestor = self.commit({'.gitattributes': b'*.json merge=union\n',
                                'src/options.json': b'{"left":1,"right":1}\n'})
        head = self.commit({'src/options.json': b'{"left":2,"right":1}\n'}, ancestor)
        base = self.commit({'src/options.json': b'{"left":1,"right":3}\n'}, ancestor)
        result = self.generate(head, base)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'hold_attributes')

    def test_cli_exits_zero_for_proposal_and_two_for_hold(self):
        _, head, base = self.branches()
        script = Path(__file__).resolve().parents[1] / 'scripts/merge_conflict_candidate.py'
        for index, allow, expected in ((0, 'src/options.json', 0), (1, 'src/other.json', 2)):
            result = subprocess.run([sys.executable,
                                     str(script), '--repo', str(self.repo), '--head', head, '--base', base,
                                     '--allow-path', allow, '--output', str(self.root / f'cli-{index}.json')],
                                    capture_output=True, timeout=20, check=False)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(result.stdout, b'')


if __name__ == '__main__':
    unittest.main()
