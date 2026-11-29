"""Native Git controls on disposable synthetic refs, not a production writer."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from integration_baseline import merge_preview


class DisposableGitTransactionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='f03-git-canary-')
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name) / 'fixture.git'
        self.repo.mkdir()
        self.env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'WINDIR') if key in os.environ}
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
                        GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                        GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid',
                        GIT_AUTHOR_DATE='2026-01-01T00:00:00Z', GIT_COMMITTER_DATE='2026-01-01T00:00:00Z',
                        LC_ALL='C')
        self.git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
        self.root_files = {'base.txt': 'original base\n', 'feature.txt': 'original feature\n'}
        self.root = self.commit(self.root_files, 'root')
        self.head = self.commit({**self.root_files, 'feature.txt': 'feature change\n'}, 'feature', self.root)
        self.base = self.commit({**self.root_files, 'base.txt': 'base change\n'}, 'base', self.root)
        self.git('update-ref', 'refs/heads/main', self.base)
        self.git('update-ref', 'refs/heads/feature', self.head)

    def git(self, *args, data='', check=True):
        result = subprocess.run(['git', '-C', str(self.repo), *args], input=data, text=True,
                                capture_output=True, timeout=15, env=self.env, check=check)
        return result.stdout.strip() if check else result

    def commit(self, files, message, *parents):
        entries = []
        for path, content in sorted(files.items()):
            blob = self.git('hash-object', '-w', '--stdin', data=content)
            entries.append(f'100644 blob {blob}\t{path}\n')
        tree = self.git('mktree', data=''.join(entries))
        return self.commit_tree(tree, message, *parents)

    def commit_tree(self, tree, message, *parents):
        args = [arg for parent in parents for arg in ('-p', parent)]
        return self.git('commit-tree', tree, *args, '-m', message)

    def refs(self):
        return self.git('show-ref')

    def ref(self, branch):
        return self.git('rev-parse', f'refs/heads/{branch}')

    def tree(self, commit):
        return self.git('rev-parse', f'{commit}^{{tree}}')

    def candidate(self):
        preview = merge_preview(self.repo, self.head, self.base)
        self.assertEqual(preview['disposition'], 'candidate_tree')
        return self.commit_tree(preview['tree_sha'], 'synthetic base update', self.head, self.base)

    def compare_and_swap(self, *, expected_base, expected_head, candidate):
        # Test fixture only: the sole update target is the temporary feature ref.
        # An atomic verify locks the observed base as well as comparing the head.
        # Native Git CAS does not establish GitHub permission or branch policy.
        return self.git('update-ref', '--stdin', check=False, data=(
            'start\n'
            f'verify refs/heads/main {expected_base}\n'
            f'update refs/heads/feature {candidate} {expected_head}\n'
            'prepare\ncommit\n'))

    def apply(self, candidate):
        return self.compare_and_swap(expected_base=self.base, expected_head=self.head, candidate=candidate)

    def test_base_update_is_forward_only_preserves_both_changes_and_main(self):
        candidate = self.candidate()
        self.assertEqual(self.ref('feature'), self.head)
        result = self.apply(candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ref('main'), self.base)
        self.assertEqual(self.ref('feature'), candidate)
        self.assertEqual(self.git('rev-list', '--parents', '-n', '1', candidate).split()[1:],
                         [self.head, self.base])
        self.assertEqual(self.git('show', f'{candidate}:base.txt'), 'base change')
        self.assertEqual(self.git('show', f'{candidate}:feature.txt'), 'feature change')

    def test_changed_base_aborts_entire_transaction(self):
        candidate = self.candidate()
        later = self.commit_tree(self.tree(self.base), 'new base', self.base)
        self.git('update-ref', 'refs/heads/main', later, self.base)
        before = self.refs()
        self.assertNotEqual(self.apply(candidate).returncode, 0)
        self.assertEqual(self.refs(), before)

    def test_changed_feature_aborts_entire_transaction(self):
        candidate = self.candidate()
        later = self.commit_tree(self.tree(self.head), 'new feature', self.head)
        self.git('update-ref', 'refs/heads/feature', later, self.head)
        before = self.refs()
        self.assertNotEqual(self.apply(candidate).returncode, 0)
        self.assertEqual(self.refs(), before)

    def test_locked_base_aborts_without_updating_feature(self):
        candidate = self.candidate()
        before = self.refs()
        lock = self.repo / 'refs/heads/main.lock'
        with lock.open('xb'):
            self.assertNotEqual(self.apply(candidate).returncode, 0)
        lock.unlink()
        self.assertEqual(self.refs(), before)

    def test_repeated_stale_apply_cannot_publish_again(self):
        candidate = self.candidate()
        self.assertEqual(self.apply(candidate).returncode, 0)
        before = self.refs()
        self.assertNotEqual(self.apply(candidate).returncode, 0)
        self.assertEqual(self.refs(), before)

    def test_conflict_is_held_without_ref_mutation(self):
        conflict = self.commit({'base.txt': 'base change\n', 'feature.txt': 'conflicting base edit\n'},
                               'conflict', self.base)
        self.git('update-ref', 'refs/heads/main', conflict, self.base)
        before = self.refs()
        receipt = merge_preview(self.repo, self.head, conflict)
        self.assertEqual(receipt, {'disposition': 'unresolved_conflict', 'head_sha': self.head,
                                   'base_sha': conflict})
        self.assertEqual(self.refs(), before)

    def additive_candidate(self):
        updated = self.candidate()
        self.assertEqual(self.apply(updated).returncode, 0)
        addition = self.commit({'base.txt': 'base change\n', 'feature.txt': 'feature change\n',
                                'managed.txt': 'synthetic additive control\n'}, 'add control', updated)
        self.assertEqual(self.compare_and_swap(expected_base=self.base, expected_head=updated,
                                                candidate=addition).returncode, 0)
        self.assertEqual(self.git('diff-tree', '--no-commit-id', '--name-status', '-r', updated, addition),
                         'A\tmanaged.txt')
        return updated, addition

    def test_compensating_commit_restores_only_addition_without_rewriting_history(self):
        updated, addition = self.additive_candidate()
        compensation = self.commit_tree(self.tree(updated), 'undo synthetic addition', addition)
        result = self.compare_and_swap(expected_base=self.base, expected_head=addition, candidate=compensation)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ref('main'), self.base)
        self.assertEqual(self.ref('feature'), compensation)
        self.assertEqual(self.tree(compensation), self.tree(updated))
        self.assertEqual(self.git('rev-parse', f'{compensation}^'), addition)
        self.assertEqual(self.git('diff-tree', '--no-commit-id', '--name-status', '-r', addition, compensation),
                         'D\tmanaged.txt')
        self.assertEqual(self.git('show', f'{compensation}:base.txt'), 'base change')
        self.assertEqual(self.git('show', f'{compensation}:feature.txt'), 'feature change')

    def test_stale_compensation_cannot_erase_later_feature_change(self):
        updated, addition = self.additive_candidate()
        compensation = self.commit_tree(self.tree(updated), 'undo synthetic addition', addition)
        later = self.commit({'base.txt': 'base change\n', 'feature.txt': 'later feature change\n',
                             'managed.txt': 'synthetic additive control\n'}, 'later change', addition)
        self.git('update-ref', 'refs/heads/feature', later, addition)
        before = self.refs()
        result = self.compare_and_swap(expected_base=self.base, expected_head=addition, candidate=compensation)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.git('show', f'{later}:feature.txt'), 'later feature change')
