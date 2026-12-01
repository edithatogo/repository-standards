"""Offline batch behavior over invented, separately owned bare object stores."""

import copy
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import merge_conflict_batch as batch


class BareFixture:
    def __init__(self, path):
        self.path = path
        path.mkdir(parents=True)
        self.env = {'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1',
                    'GIT_CONFIG_GLOBAL': os.devnull,
                    'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
                    'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
                    'GIT_AUTHOR_DATE': '2026-01-01T00:00:00Z',
                    'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}
        self.git('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')

    def git(self, *args, data=b''):
        return subprocess.check_output(['git', '-C', str(self.path), *args], input=data,
                                       env=self.env, stderr=subprocess.DEVNULL, timeout=10).decode().strip()

    def commit(self, content, parent=None):
        return self.commit_files({'options.json': content}, parent)

    def commit_files(self, files, parent=None):
        entries = []
        for name, content in sorted(files.items()):
            blob = self.git('hash-object', '-w', '--stdin', data=content)
            entries.append(f'100644 blob {blob}\t{name}\n'.encode())
        subtree = self.git('mktree', data=b''.join(entries))
        tree = self.git('mktree', data=f'040000 tree {subtree}\tsrc\n'.encode())
        return self.git('commit-tree', tree, *(['-p', parent] if parent else []), data=b'invented batch fixture\n')

    def target(self, identifier, *, overlap=False):
        ancestor = self.commit(b'{"left":1,"right":1,"private":"source-only-sentinel"}\n')
        head = self.commit(b'{"left":2,"right":1,"private":"source-only-sentinel"}\n', ancestor)
        base = self.commit(b'{"left":3,"right":1,"private":"source-only-sentinel"}\n' if overlap else
                           b'{"left":1,"right":3,"private":"source-only-sentinel"}\n', ancestor)
        self.git('update-ref', 'refs/heads/main', base)
        self.git('update-ref', 'refs/heads/feature', head)
        return {'id': identifier, 'repo': str(self.path), 'head': head, 'base': base,
                'allowed_paths': ['src/options.json']}


class MergeConflictBatchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='merge-batch-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stores = [BareFixture(self.root / 'alpha.git'), BareFixture(self.root / 'beta.git')]
        self.targets = [store.target(identifier) for store, identifier in zip(self.stores, ('alpha', 'beta'))]
        self.manifest_path = self.root / 'targets.json'
        self.output = self.root / 'reports'
        self.write_manifest()

    def write_manifest(self, targets=None, **changes):
        value = {'schema_version': 1, 'targets': self.targets if targets is None else targets, **changes}
        self.manifest_path.write_text(json.dumps(value))
        return value

    def run_batch(self, **changes):
        return batch.run(**{'manifest_path': self.manifest_path, 'output_dir': self.output, **changes})

    def test_two_real_conflicts_have_complete_private_bound_receipts_and_unchanged_refs(self):
        worktree = self.root / 'consumer-worktree'
        self.stores[0].git('worktree', 'add', '--detach', str(worktree), self.targets[0]['base'])
        local_file = worktree / 'src/options.json'
        local_file.write_text('independent uncommitted consumer data\n')
        before = [store.git('show-ref') for store in self.stores]
        result = self.run_batch()
        self.assertEqual(result['disposition'], 'candidates_produced')
        self.assertEqual(result['counts'], {'candidate': 2, 'hold': 0, 'error': 0, 'not_run': 0})
        self.assertEqual(result['manifest_sha256'], hashlib.sha256(self.manifest_path.read_bytes()).hexdigest())
        self.assertEqual(json.loads((self.output / 'summary.json').read_bytes()), result)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)
        for target, item in zip(self.targets, result['targets']):
            receipt_path = self.output / f"{target['id']}.candidate.json"
            raw = receipt_path.read_bytes()
            receipt = json.loads(raw)
            self.assertEqual(receipt_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(item['disposition'], 'candidate')
            self.assertEqual(item['receipt_sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(item['receipt_bytes'], len(raw))
            self.assertEqual((item['head_sha'], item['base_sha']), (target['head'], target['base']))
            canonical = json.dumps(target, sort_keys=True, separators=(',', ':')).encode()
            self.assertEqual(item['target_sha256'], hashlib.sha256(canonical).hexdigest())
            self.assertEqual(json.loads(receipt['candidate_files'][0]['content']),
                             {'left': 2, 'right': 3, 'private': 'source-only-sentinel'})
        self.assertEqual([store.git('show-ref') for store in self.stores], before)
        self.assertEqual(local_file.read_text(), 'independent uncommitted consumer data\n')
        self.assertTrue(result['requires_independent_verification'])
        self.assertFalse(result['remote_freshness_verified'])
        self.assertFalse(result['evidence_authenticated'])
        self.assertTrue(all(value is False for value in result['authority'].values()))
        summary = json.dumps(result)
        for private in (str(self.root), 'src/options.json', 'source-only-sentinel'):
            self.assertNotIn(private, summary)

    def test_mixed_hold_is_accounted_and_never_reports_success(self):
        self.targets[1] = self.stores[1].target('beta', overlap=True)
        self.write_manifest()
        result = self.run_batch()
        self.assertEqual(result['disposition'], 'incomplete')
        self.assertEqual(result['counts'], {'candidate': 1, 'hold': 1, 'error': 0, 'not_run': 0})
        held = json.loads((self.output / 'beta.candidate.json').read_bytes())
        self.assertEqual(held['disposition'], 'hold')
        self.assertEqual(held['candidate_files'], [])

    def test_native_clean_merge_keeps_empty_fallback_allowlist_and_advisory_tree(self):
        store = self.stores[0]
        ancestor = store.commit_files({'left.txt': b'left\n', 'right.txt': b'right\n'})
        head = store.commit_files({'left.txt': b'head\n', 'right.txt': b'right\n'}, ancestor)
        base = store.commit_files({'left.txt': b'left\n', 'right.txt': b'base\n'}, ancestor)
        store.git('update-ref', 'refs/heads/main', base)
        store.git('update-ref', 'refs/heads/feature', head)
        self.targets[0].update(head=head, base=base, allowed_paths=[])
        self.write_manifest()
        before = store.git('show-ref')
        result = self.run_batch()
        self.assertEqual(result['counts'], {'candidate': 2, 'hold': 0, 'error': 0, 'not_run': 0})
        receipt = json.loads((self.output / 'alpha.candidate.json').read_bytes())
        self.assertEqual(receipt['disposition'], 'native_candidate_tree')
        self.assertEqual(receipt['candidate_files'], [])
        self.assertIsNone(receipt['conflicted_tree_sha'])
        tree = receipt['native_tree_sha']
        self.assertEqual(store.git('show', tree + ':src/left.txt'), 'head')
        self.assertEqual(store.git('show', tree + ':src/right.txt'), 'base')
        self.assertEqual(store.git('show-ref'), before)
        self.assertTrue(receipt['requires_independent_verification'])
        self.assertFalse(receipt['write_authorized'])
        self.assertFalse(receipt['merge_authorized'])

    def test_all_manifest_targets_are_validated_before_any_target_runs_or_output_exists(self):
        invalid = [({'head': 'main'}, 'targets'), ({'head': True}, 'targets'),
                   ({'id': 'alpha'}, 'targets'), ({'allowed_paths': ['../outside.json']}, 'targets'),
                   ({'allowed_paths': ['src/options.json', 'SRC/options.json']}, 'targets'),
                   ({'allowed_paths': ['src', 'src/options.json']}, 'targets'),
                   ({'repo': str(self.root / 'absent.git')}, 'targets'),
                   ({'unknown': 'do not run'}, 'targets'), ({'scope': 'live'}, 'root')]
        for change, location in invalid:
            with self.subTest(change=change):
                targets = copy.deepcopy(self.targets)
                if location == 'targets':
                    targets[1].update(change)
                    self.write_manifest(targets)
                else:
                    self.write_manifest(**change)
                with patch.object(batch.candidate, 'run') as runner:
                    with self.assertRaises(batch.BatchError):
                        self.run_batch()
                    runner.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_duplicate_nested_and_symlink_stores_are_preflight_refusals(self):
        alias = self.root / 'alias.git'
        alias.symlink_to(self.stores[0].path, target_is_directory=True)
        nested = BareFixture(self.stores[0].path / 'nested.git')
        for path in (self.stores[0].path, alias, nested.path):
            with self.subTest(path=str(path)):
                targets = copy.deepcopy(self.targets)
                targets[1]['repo'] = str(path)
                self.write_manifest(targets)
                with patch.object(batch.candidate, 'run') as runner:
                    with self.assertRaises(batch.BatchError):
                        self.run_batch()
                    runner.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_symlink_in_later_store_blocks_entire_manifest_before_processing(self):
        (self.stores[1].path / 'leak').symlink_to(self.root / 'outside')
        with patch.object(batch.candidate, 'run') as runner:
            with self.assertRaises(batch.BatchError):
                self.run_batch()
            runner.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_native_git_common_root_aliases_refuse_entire_batch_before_any_output(self):
        for kind in ('commondir', 'external_common', 'parent_discovery', 'gitfile'):
            with self.subTest(kind=kind):
                folder = self.root / kind
                shared = BareFixture(folder / 'shared.git')
                shared_target = shared.target('shared')
                if kind in ('commondir', 'external_common'):
                    first = shared if kind == 'commondir' else BareFixture(folder / 'first.git')
                    second = BareFixture(folder / 'second.git')
                    targets = [first.target('alpha'), second.target('beta')]
                    (second.path / 'commondir').write_text(str(shared.path) + '\n')
                else:
                    parent = shared.path if kind == 'parent_discovery' else folder
                    targets = []
                    for identifier in ('alpha', 'beta'):
                        path = parent / identifier
                        path.mkdir()
                        if kind == 'gitfile':
                            (path / '.git').write_text('gitdir: ' + str(shared.path) + '\n')
                        targets.append({**shared_target, 'id': identifier, 'repo': str(path)})
                for target in targets[-1:] if kind in ('commondir', 'external_common') else targets:
                    common = subprocess.check_output(
                        ['git', '-C', target['repo'], 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                        env=shared.env, stderr=subprocess.DEVNULL, timeout=10).decode().strip()
                    self.assertEqual(common, str(shared.path))
                self.write_manifest(targets)
                output = folder / 'reports'
                with patch.object(batch.candidate, 'run', wraps=batch.candidate.run) as runner:
                    with self.assertRaises(batch.BatchError):
                        self.run_batch(output_dir=output)
                    runner.assert_not_called()
                self.assertFalse(output.exists())

    def test_output_must_be_new_private_and_outside_every_store_and_source_checkout(self):
        source_root = Path(batch.__file__).resolve().parents[1]
        linked_parent = self.root / 'parent-alias'
        linked_parent.symlink_to(self.root, target_is_directory=True)
        public_parent = self.root / 'public'
        public_parent.mkdir(mode=0o777)
        public_parent.chmod(0o777)
        paths = [self.stores[1].path / 'reports', source_root / 'batch-test-must-not-create',
                 linked_parent / 'reports', public_parent / 'reports', self.manifest_path]
        for path in paths:
            with self.subTest(path=str(path)):
                with self.assertRaises(batch.BatchError):
                    self.run_batch(output_dir=path)
                self.assertFalse(self.output.exists())
        self.output.mkdir()
        marker = self.output / 'keep.txt'
        marker.write_text('keep original')
        with self.assertRaises(batch.BatchError):
            self.run_batch()
        self.assertEqual(marker.read_text(), 'keep original')

    def test_repeat_cannot_overwrite_private_receipts(self):
        self.run_batch()
        before = {path.name: path.read_bytes() for path in self.output.iterdir()}
        with self.assertRaises(batch.BatchError):
            self.run_batch()
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.output.iterdir()})

    def test_strict_json_input_and_absolute_caps_fail_before_output(self):
        originals = self.manifest_path.read_bytes()
        values = [b'{"schema_version":1,"schema_version":1,"targets":[]}',
                  b'{"schema_version":NaN,"targets":[]}', b'{"schema_version":1e999,"targets":[]}',
                  b'{"schema_version":true,"targets":[]}', b' ' * (64 * 1024 + 1)]
        for raw in values:
            with self.subTest(raw=raw[:100]):
                self.manifest_path.write_bytes(raw)
                with self.assertRaises(batch.BatchError):
                    self.run_batch()
                self.assertFalse(self.output.exists())
        self.manifest_path.write_bytes(originals)
        for targets in ([], self.targets * 3):
            self.write_manifest(targets)
            with self.assertRaises(batch.BatchError):
                self.run_batch()
            self.assertFalse(self.output.exists())
        self.write_manifest()
        alias = self.root / 'manifest-alias.json'
        alias.symlink_to(self.manifest_path)
        with self.assertRaises(batch.BatchError):
            self.run_batch(manifest_path=alias)

    def test_missing_objects_are_target_holds_without_ref_substitution(self):
        self.targets[1]['head'] = 'f' * 40
        self.write_manifest()
        result = self.run_batch()
        self.assertEqual(result['counts'], {'candidate': 1, 'hold': 1, 'error': 0, 'not_run': 0})
        self.assertEqual(result['targets'][1]['head_sha'], 'f' * 40)

    def test_manifest_is_utf8_and_surrogate_paths_fail_with_fixed_errors(self):
        value = self.write_manifest()
        for encoding in ('utf-16', 'utf-32'):
            with self.subTest(encoding=encoding):
                self.manifest_path.write_bytes(json.dumps(value).encode(encoding))
                output = self.root / encoding
                with self.assertRaises(batch.BatchError):
                    self.run_batch(output_dir=output)
                self.assertFalse(output.exists())
        targets = copy.deepcopy(self.targets)
        targets[1]['repo'] = str(self.root) + '/\ud800'
        self.write_manifest(targets)
        with self.assertRaisesRegex(batch.BatchError, '^invalid_absolute_path$'):
            self.run_batch()
        self.assertFalse(self.output.exists())

    def test_unknown_exception_is_fixed_error_and_other_targets_are_still_accounted(self):
        original = batch.candidate.run
        for exception in (RuntimeError, batch.BatchError):
            with self.subTest(exception=exception.__name__):
                def injected(**arguments):
                    if arguments['repo'] == Path(self.targets[0]['repo']):
                        raise exception('source-only-sentinel /private/do-not-echo')
                    return original(**arguments)

                with patch.object(batch.candidate, 'run', side_effect=injected):
                    result = self.run_batch(output_dir=self.root / exception.__name__.lower())
                self.assertEqual(result['counts'], {'candidate': 1, 'hold': 0, 'error': 1, 'not_run': 0})
                self.assertEqual(result['disposition'], 'incomplete')
                self.assertNotIn('source-only-sentinel', json.dumps(result))
                self.assertNotIn('/private', json.dumps(result))

    def test_returned_and_on_disk_receipts_require_strict_identity_and_type_agreement(self):
        original = batch.candidate.run
        for mutation in ('returned_head', 'disk_authority_type', 'both_wrong_head'):
            with self.subTest(mutation=mutation):
                def injected(**arguments):
                    result = original(**arguments)
                    if mutation != 'disk_authority_type':
                        result['head_sha'] = 'f' * 40
                    if mutation == 'disk_authority_type':
                        disk = copy.deepcopy(result)
                        disk['write_authorized'] = 0
                        Path(arguments['output']).write_text(json.dumps(disk))
                    elif mutation == 'both_wrong_head':
                        Path(arguments['output']).write_text(json.dumps(result))
                    return result

                with patch.object(batch.candidate, 'run', side_effect=injected):
                    result = self.run_batch(output_dir=self.root / mutation)
                self.assertEqual(result['counts'], {'candidate': 0, 'hold': 0, 'error': 2, 'not_run': 0})
                self.assertEqual(result['disposition'], 'incomplete')

    def test_receipt_readback_refuses_symlinks_and_fifos_without_following_or_blocking(self):
        original = batch.candidate.run
        outside = self.root / 'outside-private'
        outside.write_text('source-only-sentinel')
        for kind in ('symlink', 'fifo'):
            with self.subTest(kind=kind):
                def injected(**arguments):
                    result = original(**arguments)
                    path = Path(arguments['output'])
                    path.unlink()
                    path.symlink_to(outside) if kind == 'symlink' else os.mkfifo(path)
                    return result

                with patch.object(batch.candidate, 'run', side_effect=injected):
                    result = self.run_batch(output_dir=self.root / kind)
                self.assertEqual(result['counts']['error'], 2)
                self.assertEqual(outside.read_text(), 'source-only-sentinel')

    def test_serialized_result_budgets_and_launch_cutoff_account_unstarted_targets(self):
        for constant in ('MAX_RESULT_BYTES', 'MAX_TOTAL_RESULT_BYTES'):
            with self.subTest(constant=constant):
                with patch.object(batch, constant, 100):
                    result = self.run_batch(output_dir=self.root / constant.lower())
                self.assertEqual(result['counts'], {'candidate': 0, 'hold': 0, 'error': 1, 'not_run': 1})
                self.assertFalse((self.root / constant.lower() / 'beta.candidate.json').exists())
        with patch.object(batch, '_clock', side_effect=[0, 0, 241]):
            result = self.run_batch(output_dir=self.root / 'expired')
        self.assertEqual(result['counts'], {'candidate': 1, 'hold': 0, 'error': 0, 'not_run': 1})

    def test_source_binding_covers_actual_imported_files_and_exact_manifest_bytes(self):
        result = self.run_batch()
        modules = (batch, batch.candidate, batch.repair, batch.baseline)
        expected = {Path(module.__file__).name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                    for module in modules}
        self.assertEqual(result['implementation_files_sha256'], expected)
        canonical = json.dumps(expected, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(result['implementation_sha256'], hashlib.sha256(canonical).hexdigest())
        self.manifest_path.write_bytes(self.manifest_path.read_bytes() + b'\n')
        second = self.run_batch(output_dir=self.root / 'reformatted')
        self.assertNotEqual(second['manifest_sha256'], result['manifest_sha256'])
        self.assertEqual(second['targets'][0]['target_sha256'], result['targets'][0]['target_sha256'])

    def test_cli_exit_is_zero_only_when_every_target_is_candidate_and_stdout_is_sanitized(self):
        output = StringIO()
        arguments = ['--manifest', str(self.manifest_path), '--output-dir', str(self.output)]
        with redirect_stdout(output):
            self.assertEqual(batch.main(arguments), 0)
        self.assertEqual(json.loads(output.getvalue())['counts']['candidate'], 2)
        self.targets[1]['allowed_paths'] = []
        self.write_manifest()
        arguments[-1] = str(self.root / 'held-cli')
        with redirect_stdout(output):
            self.assertEqual(batch.main(arguments), 2)
        self.manifest_path.write_text('{"source-only-sentinel":true}')
        error_output = StringIO()
        with redirect_stdout(error_output):
            self.assertEqual(batch.main(arguments), 2)
        self.assertNotIn('source-only-sentinel', error_output.getvalue())
        self.assertNotIn(str(self.root), error_output.getvalue())


if __name__ == '__main__':
    unittest.main()
