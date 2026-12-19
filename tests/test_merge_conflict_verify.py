"""Independent complete-tree checks over invented native merge proposals."""

import copy
import hashlib
import json
import shlex
import unittest
from unittest.mock import patch

import merge_conflict_verify as verification
import test_merge_conflict_candidate as fixtures
from merge_conflict_repair import MAX_BYTES


class CandidateVerificationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.CandidateCliTests(methodName='runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.common = {
            'src/options.json': b'{"left":1,"right":1}\n',
            'src/head-only.txt': b'original head side\n',
            'src/base-only.txt': b'original base side\n',
            'assets/nested/unchanged.txt': b'private unchanged fixture\n',
        }
        self.ancestor = self.fixture.commit(self.common)
        self.head_files = dict(self.common, **{
            'src/options.json': b'{"left":2,"right":1}\n',
            'src/head-only.txt': b'head intent\n',
        })
        self.base_files = dict(self.common, **{
            'src/options.json': b'{"left":1,"right":3}\n',
            'src/base-only.txt': b'base intent\n',
        })
        self.head = self.fixture.commit(self.head_files, self.ancestor)
        self.base = self.fixture.commit(self.base_files, self.ancestor)
        self.fixture.git('update-ref', 'refs/heads/main', self.base)
        self.fixture.git('update-ref', 'refs/heads/feature', self.head)
        self.proposal = self.fixture.generate(self.head, self.base)
        self.assertEqual(self.proposal['disposition'], 'repair_candidate')
        self.refs = self.fixture.git('show-ref')

    def arguments(self, proposal=None, **changes):
        raw = (json.dumps(self.proposal if proposal is None else proposal,
                          sort_keys=True) + '\n').encode()
        return {
            'repo': self.fixture.repo,
            'head': self.head,
            'base': self.base,
            'allowed_paths': ['src/options.json'],
            'candidate_bytes': raw,
            'candidate_sha256': hashlib.sha256(raw).hexdigest(),
            **changes,
        }

    def behavioral_oracle(self, tree, files, read_blob):
        value = json.loads(read_blob('src/options.json'))
        return {
            'both_branch_intents': (
                type(value) is dict and set(value) == {'left', 'right'}
                and all(type(value[key]) is int for key in ('left', 'right'))
                and value == {'left': 2, 'right': 3}
            ),
            'nonconflicting_content': (
                read_blob('src/head-only.txt') == b'head intent\n'
                and read_blob('src/base-only.txt') == b'base intent\n'
                and read_blob('assets/nested/unchanged.txt') == b'private unchanged fixture\n'
            ),
        }

    def verify(self, proposal=None, **changes):
        return verification.verify_candidate(**{
            **self.arguments(proposal),
            'verifier': self.behavioral_oracle,
            'verifier_identity': 'independent-fixture-v1',
            'required_checks': ['both_branch_intents', 'nonconflicting_content'],
            **changes,
        })

    def branches_with_files(self, *, extra=None, head_changes=None, base_changes=None):
        common = {**self.common, **(extra or {})}
        ancestor = self.fixture.commit(common)
        head_files = {**common, **self.head_files, **(head_changes or {})}
        base_files = {**common, **self.base_files, **(base_changes or {})}
        head_files = {path: value for path, value in head_files.items() if value is not None}
        base_files = {path: value for path, value in base_files.items() if value is not None}
        self.ancestor = ancestor
        self.head = self.fixture.commit(head_files, ancestor)
        self.base = self.fixture.commit(base_files, ancestor)
        self.fixture.git('update-ref', 'refs/heads/main', self.base)
        self.fixture.git('update-ref', 'refs/heads/feature', self.head)
        self.proposal = self.fixture.generate(self.head, self.base,
                                              output=self.fixture.root / 'extra-candidate.json')
        self.assertEqual(self.proposal['disposition'], 'repair_candidate')
        self.refs = self.fixture.git('show-ref')

    def test_assembly_keeps_both_nonconflicting_branches_and_nested_content(self):
        result = verification.assemble_candidate(**self.arguments())
        self.assertEqual(result['disposition'], 'assembled')
        tree = result['assembled_tree_sha']
        self.assertEqual(json.loads(self.fixture.git('show', tree + ':src/options.json')),
                         {'left': 2, 'right': 3})
        for path, value in (
            ('src/head-only.txt', 'head intent'),
            ('src/base-only.txt', 'base intent'),
            ('assets/nested/unchanged.txt', 'private unchanged fixture'),
        ):
            self.assertEqual(self.fixture.git('show', tree + ':' + path), value)
        self.assertEqual((result['head_sha'], result['base_sha'], result['ancestor_sha']),
                         (self.head, self.base, self.ancestor))
        self.assertEqual(result['candidate_sha256'], self.arguments()['candidate_sha256'])
        self.assertEqual(self.fixture.git('show-ref'), self.refs)
        self.assertTrue(result['requires_independent_verification'])
        for key in ('remote_freshness_verified', 'evidence_authenticated',
                    'consumer_suite_verified', 'sandbox_qualified',
                    'write_authorized', 'merge_authorized'):
            self.assertIs(result[key], False)
        self.assertNotIn('private unchanged fixture', json.dumps(result))
        self.assertNotIn(str(self.fixture.root), json.dumps(result))

    def test_independent_behavioral_checks_are_bound_without_general_acceptance(self):
        result = self.verify()
        self.assertEqual(result['disposition'], 'checks_passed')
        self.assertIs(result['declared_checks_passed'], True)
        self.assertEqual(result['verifier_identity'], 'independent-fixture-v1')
        self.assertEqual(result['checks'], {
            'both_branch_intents': True, 'nonconflicting_content': True,
        })
        self.assertEqual(result['candidate_sha256'], self.arguments()['candidate_sha256'])
        self.assertEqual(self.fixture.git('cat-file', '-t', result['assembled_tree_sha']), 'tree')
        for key in ('remote_freshness_verified', 'evidence_authenticated',
                    'consumer_suite_verified', 'sandbox_qualified',
                    'write_authorized', 'merge_authorized'):
            self.assertIs(result[key], False)
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_assembly_requires_actual_blob_bytes_after_native_write(self):
        native = verification.candidate._Git.required
        written = {}

        def readback(git, *args, **kwargs):
            result = native(git, *args, **kwargs)
            if args[:3] == ('hash-object', '-w', '--stdin'):
                written['oid'] = result.strip().decode('ascii')
            if args == ('cat-file', 'blob', written.get('oid')):
                return b'{"left":9,"right":3}\n'
            return result

        with patch.object(verification.candidate._Git, 'required', readback):
            with self.assertRaisesRegex(verification.VerificationError, 'assembled_blob_mismatch'):
                verification.assemble_candidate(**self.arguments())
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_plausible_correctly_hashed_harmful_proposals_fail_behavioral_oracle(self):
        for value in ({'left': 2, 'right': 1}, {'left': True, 'right': 3},
                      {'left': 2.0, 'right': 3}, {'left': 2, 'right': 3, 'extra': 1}):
            with self.subTest(value=value):
                proposed = copy.deepcopy(self.proposal)
                envelope = proposed['candidate_files'][0]
                envelope['content'] = json.dumps(value) + '\n'
                envelope['content_sha256'] = hashlib.sha256(envelope['content'].encode()).hexdigest()
                result = self.verify(proposed)
                self.assertEqual(result['disposition'], 'checks_failed')
                self.assertIs(result['declared_checks_passed'], False)
                self.assertIs(result['checks']['both_branch_intents'], False)
                self.assertIs(result['checks']['nonconflicting_content'], True)
                self.assertIs(result['write_authorized'], False)
                self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_complete_native_result_retains_additions_deletions_and_file_modes(self):
        self.branches_with_files(
            extra={'assets/delete-me.txt': b'delete on base\n',
                   'bin/untouched': ('100755', b'#!/bin/sh\nexit 0\n'),
                   'assets/untouched-link': ('120000', b'../src/head-only.txt')},
            head_changes={'docs/head-added.txt': b'new head file\n'},
            base_changes={'assets/delete-me.txt': None,
                          'docs/base-added.txt': b'new base file\n'},
        )
        result = verification.assemble_candidate(**self.arguments())
        tree = result['assembled_tree_sha']
        expected_paths = set(self.common) | {
            'bin/untouched', 'assets/untouched-link', 'docs/head-added.txt', 'docs/base-added.txt',
        }
        self.assertEqual(set(self.fixture.git('ls-tree', '-r', '--name-only', tree).splitlines()),
                         expected_paths)
        for path, mode in (('bin/untouched', '100755'), ('assets/untouched-link', '120000')):
            self.assertEqual(self.fixture.git('ls-tree', tree, path).split()[0], mode)
            self.assertEqual(self.fixture.git('rev-parse', tree + ':' + path),
                             self.fixture.git('rev-parse', self.base + ':' + path))
        self.assertEqual(self.fixture.git('show', tree + ':docs/head-added.txt'), 'new head file')
        self.assertEqual(self.fixture.git('show', tree + ':docs/base-added.txt'), 'new base file')
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_unchanged_large_blob_is_preserved_opaquely_and_not_readable_without_bound(self):
        self.branches_with_files(extra={'assets/nested/large.bin': b'\x00' + b'x' * MAX_BYTES})

        def oracle(tree, files, read_blob):
            self.assertIn('assets/nested/large.bin', files)
            self.assertEqual(files['assets/nested/large.bin'],
                             ('100644', 'blob', self.fixture.git(
                                 'rev-parse', self.base + ':assets/nested/large.bin')))
            with self.assertRaises(verification.VerificationError):
                read_blob('assets/nested/large.bin')
            return self.behavioral_oracle(tree, files, read_blob)

        result = self.verify(verifier=oracle)
        self.assertEqual(result['disposition'], 'checks_passed')
        self.assertEqual(self.fixture.git('rev-parse', result['assembled_tree_sha'] + ':assets/nested/large.bin'),
                         self.fixture.git('rev-parse', self.base + ':assets/nested/large.bin'))

    def test_native_clean_candidate_remains_exact_and_advisory(self):
        head = self.fixture.commit({**self.common, 'src/head-only.txt': b'head intent\n'}, self.ancestor)
        base = self.fixture.commit({**self.common, 'src/base-only.txt': b'base intent\n'}, self.ancestor)
        proposal = self.fixture.generate(head, base, allowed_paths=[],
                                         output=self.fixture.root / 'clean-candidate.json')
        self.assertEqual(proposal['disposition'], 'native_candidate_tree')
        result = verification.assemble_candidate(**self.arguments(
            proposal, head=head, base=base, allowed_paths=[]))
        self.assertEqual(result['assembled_tree_sha'], proposal['native_tree_sha'])
        self.assertEqual(result['disposition'], 'assembled')
        self.assertTrue(result['requires_independent_verification'])
        self.assertFalse(result['consumer_suite_verified'])

    def test_callback_view_is_immutable_and_reads_only_declared_tree_paths(self):
        calls = []

        def oracle(tree, files, read_blob):
            calls.append(tree)
            self.assertEqual(set(files), set(self.common))
            with self.assertRaises(TypeError):
                files['src/options.json'] = ('100644', 'blob', '0' * 40)
            self.assertIsInstance(files['src/options.json'], tuple)
            for path in ('../outside', str(self.fixture.root / 'outside'),
                         'src/missing.json', 'HEAD:src/options.json', b'src/options.json'):
                with self.subTest(path=path), self.assertRaises(verification.VerificationError):
                    read_blob(path)
            return self.behavioral_oracle(tree, files, read_blob)

        result = self.verify(verifier=oracle)
        self.assertEqual(result['disposition'], 'checks_passed')
        self.assertEqual(calls, [result['assembled_tree_sha']])

    def test_existing_index_and_dirty_consumer_worktree_are_preserved(self):
        worktree = self.fixture.root / 'consumer'
        self.fixture.git('worktree', 'add', '--detach', str(worktree), self.base)
        changed = worktree / 'src/options.json'
        changed.write_text('uncommitted private consumer edit\n')
        index = self.fixture.repo / 'index'
        index.write_bytes(b'preexisting bare-store index sentinel')
        result = self.verify()
        self.assertEqual(result['disposition'], 'checks_passed')
        self.assertEqual(index.read_bytes(), b'preexisting bare-store index sentinel')
        self.assertEqual(changed.read_text(), 'uncommitted private consumer edit\n')
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_consumer_modules_and_post_index_change_hook_never_execute(self):
        sentinel = self.fixture.root / 'executed-sentinel'
        module = ('from pathlib import Path\nPath(' + repr(str(sentinel)) +
                  ').write_text("consumer code executed")\n').encode()
        self.branches_with_files(extra={'untrusted_consumer.py': module})
        hook = self.fixture.repo / 'hooks/post-index-change'
        hook.parent.mkdir()
        hook.write_text('#!/bin/sh\nprintf executed > ' + shlex.quote(str(sentinel)) + '\n')
        hook.chmod(0o700)
        result = self.verify()
        self.assertEqual(result['disposition'], 'checks_passed')
        self.assertFalse(sentinel.exists())
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_unsupported_index_configuration_cannot_change_assembly_or_escape_index_directory(self):
        self.fixture.git('config', 'core.splitIndex', 'true')
        self.fixture.git('config', 'core.sparseCheckout', 'true')
        before = {p.name for p in self.fixture.repo.iterdir()}
        try:
            result = verification.assemble_candidate(**self.arguments())
        except verification.VerificationError:
            pass
        else:
            self.assertEqual(result['disposition'], 'assembled')
            self.assertEqual(set(self.fixture.git('ls-tree', '-r', '--name-only',
                                                 result['assembled_tree_sha']).splitlines()), set(self.common))
        self.assertEqual({p.name for p in self.fixture.repo.iterdir()}, before)
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_missing_duplicate_extra_and_deleted_conflict_envelopes_are_refused(self):
        original = self.proposal['candidate_files'][0]
        extra = {**copy.deepcopy(original), 'path': 'src/head-only.txt'}
        deletion = {**copy.deepcopy(original), 'content': None, 'content_sha256': None}
        for envelopes in ([], [original, original], [original, extra], [deletion]):
            with self.subTest(envelope_count=len(envelopes)):
                proposal = {**self.proposal, 'candidate_files': envelopes}
                with self.assertRaises(verification.VerificationError):
                    verification.assemble_candidate(**self.arguments(proposal))
        self.assertEqual(self.fixture.git('show-ref'), self.refs)

    def test_wrong_content_and_input_bindings_are_refused(self):
        for part in ('content', 'input', 'path', 'unknown_field'):
            proposal = copy.deepcopy(self.proposal)
            envelope = proposal['candidate_files'][0]
            if part == 'content':
                envelope['content_sha256'] = '0' * 64
            elif part == 'input':
                envelope['input_sha256']['head'] = '0' * 64
            elif part == 'path':
                envelope['path'] = '../outside.json'
            else:
                envelope['command'] = 'never execute candidate commands'
            with self.subTest(part=part), self.assertRaises(verification.VerificationError):
                verification.assemble_candidate(**self.arguments(proposal))

    def test_expected_revisions_allowlist_digest_and_native_tree_must_match(self):
        for changes in ({'head': self.base}, {'base': self.head}, {'head': 'HEAD'},
                        {'base': 'f' * 40}, {'allowed_paths': []},
                        {'candidate_sha256': '0' * 64}):
            with self.subTest(changes=changes), self.assertRaises(verification.VerificationError):
                verification.assemble_candidate(**self.arguments(**changes))
        for field, value in (('ancestor_sha', self.head), ('conflicted_tree_sha', self.head),
                             ('native_tree_sha', self.head), ('repaired_tree_sha', self.head),
                             ('head_sha', self.base), ('base_sha', self.head)):
            with self.subTest(field=field), self.assertRaises(verification.VerificationError):
                verification.assemble_candidate(**self.arguments({**self.proposal, field: value}))

    def test_strict_receipt_shape_and_parsing_reject_false_authority_and_ambiguous_json(self):
        for field, value in (('write_authorized', True), ('merge_authorized', True),
                             ('remote_freshness_verified', True), ('requires_independent_verification', False),
                             ('schema_version', True), ('command', 'never execute')):
            with self.subTest(field=field), self.assertRaises(verification.VerificationError):
                verification.assemble_candidate(**self.arguments({**self.proposal, field: value}))
        encoded = json.dumps(self.proposal).encode()
        for raw in (b'', b'\xff', b'null', b'{"schema_version":1,' + encoded[1:],
                    b'{"invalid":NaN}', b'{"invalid":Infinity}'):
            with self.subTest(raw_prefix=raw[:32]), self.assertRaises(verification.VerificationError):
                verification.assemble_candidate(**self.arguments(
                    candidate_bytes=raw, candidate_sha256=hashlib.sha256(raw).hexdigest()))

    def test_structurally_invalid_proposal_never_reaches_callback(self):
        invoked = []

        def oracle(*_):
            invoked.append(True)
            return {'both_branch_intents': True, 'nonconflicting_content': True}

        with self.assertRaises(verification.VerificationError):
            self.verify({**self.proposal, 'candidate_files': []}, verifier=oracle)
        self.assertEqual(invoked, [])

    def test_declared_validator_and_required_checks_are_explicit_nonempty_and_unique(self):
        for changes in ({'verifier_identity': ''}, {'verifier_identity': 'unsafe\nlabel'},
                        {'verifier_identity': '../untrusted.py'}, {'verifier': None},
                        {'required_checks': []}, {'required_checks': ['duplicate', 'duplicate']},
                        {'required_checks': ['unsafe check']}, {'required_checks': [True]},
                        {'required_checks': 'implicit-single-name'}):
            with self.subTest(changes=changes), self.assertRaises(verification.VerificationError):
                self.verify(**changes)

    def test_missing_extra_nonboolean_and_exceptional_callback_results_hold(self):
        valid = {'both_branch_intents': True, 'nonconflicting_content': True}
        for response in ({}, {'both_branch_intents': True}, {**valid, 'extra': True},
                         {**valid, 'both_branch_intents': 1},
                         {**valid, 'nonconflicting_content': 'pass'},
                         {**valid, 'nonconflicting_content': None}, True, None):
            with self.subTest(response=response):
                result = self.verify(verifier=lambda *_: response)
                self.assertEqual(result['disposition'], 'hold')
                self.assertIs(result['declared_checks_passed'], False)
                self.assertIs(result['write_authorized'], False)

        def failing(*_):
            raise ValueError('private callback diagnostic must stay private')

        result = self.verify(verifier=failing)
        self.assertEqual(result['disposition'], 'hold')
        self.assertFalse(result['declared_checks_passed'])
        self.assertNotIn('private callback diagnostic', json.dumps(result))

    def test_ref_changes_during_callback_never_pass_or_overwrite_concurrent_state(self):
        newer = self.fixture.commit({**self.base_files, 'later.txt': b'concurrent native update\n'}, self.base)

        def moving(*_):
            self.fixture.git('update-ref', 'refs/heads/main', newer)
            return {'both_branch_intents': True, 'nonconflicting_content': True}

        try:
            result = self.verify(verifier=moving)
        except verification.VerificationError:
            pass
        else:
            self.assertEqual(result['disposition'], 'hold')
            self.assertIs(result['declared_checks_passed'], False)
        self.assertEqual(self.fixture.git('rev-parse', 'refs/heads/main'), newer)

    def test_blob_read_refusal_has_a_fixed_reason_without_skipping_ref_check(self):
        def missing(_tree, _files, read_blob):
            read_blob('missing.json')

        result = self.verify(verifier=missing)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'verifier_read_refused')
        self.assertFalse(result['declared_checks_passed'])
        newer = self.fixture.commit({**self.base_files, 'later.txt': b'concurrent update\n'}, self.base)

        def moved_then_refused(_tree, _files, read_blob):
            self.fixture.git('update-ref', 'refs/heads/main', newer)
            read_blob('missing.json')

        result = self.verify(verifier=moved_then_refused)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'local_refs_changed')
        self.assertFalse(result['declared_checks_passed'])
        self.assertEqual(self.fixture.git('rev-parse', 'refs/heads/main'), newer)

    def test_read_budget_reason_is_preserved_but_arbitrary_verification_errors_are_private(self):
        self.branches_with_files(extra={'data.bin': b'x' * MAX_BYTES})

        def over_budget(_tree, _files, read_blob):
            for _ in range(33):
                read_blob('data.bin')

        result = self.verify(verifier=over_budget)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'verifier_read_budget')
        self.assertFalse(result['declared_checks_passed'])

        def private_error(*_):
            raise verification.VerificationError('private caller diagnostic')

        result = self.verify(verifier=private_error)
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'verifier_failed')
        self.assertNotIn('private caller diagnostic', json.dumps(result))
        self.assertEqual(self.fixture.git('show-ref'), self.refs)


if __name__ == '__main__':
    unittest.main()
