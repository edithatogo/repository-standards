"""Invented merge conflicts; proposals never authorize execution or Git writes."""

import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from merge_conflict_repair import MAX_BYTES, propose_repair, validate_candidate


PATH = 'src/options.json'
ALLOW = [PATH]


def raw(value):
    return json.dumps(value, separators=(',', ':')).encode() + b'\n'


def inputs(ancestor=None, head=None, base=None):
    return {'path': PATH, 'allowed_paths': ALLOW,
            'ancestor': raw({'left': 1, 'right': 1}) if ancestor is None else ancestor,
            'head': raw({'left': 2, 'right': 1}) if head is None else head,
            'base': raw({'left': 1, 'right': 3}) if base is None else base}


class DeterministicRepairTests(unittest.TestCase):
    def assert_hold(self, result, reason=None):
        self.assertEqual(result['disposition'], 'hold')
        self.assertIsNone(result['candidate'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])
        if reason is not None:
            self.assertEqual(result['reason'], reason)

    def test_json_key_merge_resolves_real_textual_conflict_and_preserves_both_changes(self):
        source = inputs()
        with tempfile.TemporaryDirectory() as directory:
            files = [Path(directory) / name for name in ('head', 'ancestor', 'base')]
            for path, name in zip(files, ('head', 'ancestor', 'base')):
                path.write_bytes(source[name])
            native = subprocess.run(['git', 'merge-file', '-p', *map(str, files)],
                                    capture_output=True, timeout=10, check=False)
        self.assertEqual(native.returncode, 1)
        self.assertIn(b'<<<<<<<', native.stdout)
        result = propose_repair(**source)
        self.assertEqual(result['disposition'], 'candidate')
        self.assertEqual(result['method'], 'json_independent_keys')
        self.assertEqual(json.loads(result['candidate']['content']), {'left': 2, 'right': 3})
        self.assertTrue(result['requires_independent_verification'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])

    def test_nested_additions_and_uncontested_deletion_preserve_branch_intent(self):
        source = inputs(raw({'config': {'keep': 1, 'remove': 2}, 'stable': []}),
                        raw({'config': {'keep': 1, 'added': 'head'}, 'stable': []}),
                        raw({'config': {'keep': 3, 'remove': 2}, 'stable': [], 'new': 'base'}))
        result = propose_repair(**source)
        self.assertEqual(json.loads(result['candidate']['content']),
                         {'config': {'keep': 3, 'added': 'head'}, 'stable': [], 'new': 'base'})

    def test_identical_change_is_not_applied_twice(self):
        head = raw({'left': 2, 'right': 1})
        result = propose_repair(**inputs(head=head, base=head))
        self.assertEqual(result['method'], 'identical')
        self.assertEqual(result['candidate']['content'].encode(), head)

    def test_unchanged_side_keeps_exact_other_bytes(self):
        ancestor = b'original\n'
        changed = b'new  spacing\r\n'
        for head, base, method in ((ancestor, changed, 'base_only'),
                                   (changed, ancestor, 'head_only')):
            with self.subTest(method=method):
                result = propose_repair(path='src/example.txt', allowed_paths=['src/example.txt'],
                                        ancestor=ancestor, head=head, base=base)
                self.assertEqual(result['method'], method)
                self.assertEqual(result['candidate']['content'].encode(), changed)

    def test_uncontested_file_addition_and_deletion(self):
        for ancestor, head, base, content in ((None, b'new\n', None, 'new\n'),
                                             (b'old\n', None, b'old\n', None)):
            with self.subTest(content=content):
                result = propose_repair(path='src/file.txt', allowed_paths=['src/file.txt'],
                                        ancestor=ancestor, head=head, base=base)
                self.assertEqual(result['disposition'], 'candidate')
                self.assertEqual(result['candidate']['content'], content)

    def test_same_key_and_array_conflicts_abstain(self):
        cases = (({'value': 1}, {'value': 2}, {'value': 3}),
                 ({'items': [1]}, {'items': [1, 2]}, {'items': [1, 3]}),
                 ({}, {'same': {'left': 1}}, {'same': {'right': 2}}),
                 ({'same': {'value': 1}}, {'same': 0}, {'same': {'value': 2}}))
        for ancestor, head, base in cases:
            with self.subTest(head=head, base=base):
                self.assert_hold(propose_repair(**inputs(raw(ancestor), raw(head), raw(base))))

    def test_delete_modify_conflicts_abstain(self):
        for ancestor, head, base in ((raw({'item': 1}), raw({}), raw({'item': 2})),
                                     (b'old\n', None, b'changed\n'),
                                     (b'old\n', b'changed\n', None)):
            with self.subTest(head=head, base=base):
                self.assert_hold(propose_repair(path=PATH, allowed_paths=ALLOW,
                                                ancestor=ancestor, head=head, base=base))

    def test_two_new_files_are_not_assigned_an_invented_common_ancestor(self):
        self.assert_hold(propose_repair(path=PATH, allowed_paths=ALLOW, ancestor=None,
                                        head=raw({'head': 1}), base=raw({'base': 1})))

    def test_code_conflicts_are_not_resolved_by_whitespace_or_ours_theirs(self):
        result = propose_repair(path='src/example.py', allowed_paths=['src/example.py'],
                                ancestor=b'if enabled:\n    act()\n',
                                head=b'if enabled:\n    audit()\n    act()\n',
                                base=b'if enabled:\n    act()\nelse:\n    stop()\n')
        self.assert_hold(result, 'semantic_conflict')

    def test_numeric_precision_and_type_distinctions_are_preserved(self):
        source = inputs(b'{"number":0.123456789012345678901,"other":0,"flag":false}',
                        b'{"number":0.123456789012345678902,"other":0,"flag":false}',
                        b'{"number":0.123456789012345678901,"other":9007199254740993,"flag":false}')
        result = propose_repair(**source)
        self.assertEqual(result['disposition'], 'candidate')
        self.assertIn('0.123456789012345678902', result['candidate']['content'])
        self.assertIn('9007199254740993', result['candidate']['content'])
        self.assert_hold(propose_repair(**inputs(b'{"flag":0}', b'{"flag":false}', b'{"flag":1}')))

    def test_duplicate_keys_nonfinite_and_deep_json_are_held_even_on_identical_sides(self):
        bad_inputs = [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}',
                      b'{"a":-Infinity}', b'{"a":' + b'[' * 40 + b'0' + b']' * 40 + b'}',
                      b'{"a": "\\ud800"}']
        for bad in bad_inputs:
            with self.subTest(bad=bad[:50]):
                self.assert_hold(propose_repair(**inputs(ancestor=bad, head=bad, base=bad)))

    def test_binary_oversize_and_existing_conflict_markers_are_held(self):
        for bad in (b'\x00binary', b'\x01binary', b'\xff', b'x' * (MAX_BYTES + 1),
                    b'<<<<<<< branch\ntext\n=======\nother\n>>>>>>> base\n'):
            with self.subTest(bad=bad[:30]):
                self.assert_hold(propose_repair(path='src/example.txt', allowed_paths=['src/example.txt'],
                                                ancestor=bad, head=bad, base=bad))

    def test_modes_cannot_hide_symlinks_or_executable_content(self):
        for mode in ('120000', '160000', '100755', '040000', 100644):
            with self.subTest(mode=mode):
                self.assert_hold(propose_repair(**inputs(), modes=('100644', mode, '100644')),
                                 'unsupported_mode')

    def test_protected_paths_remain_held_even_when_explicitly_allowlisted(self):
        for path in ('.github/workflows/build.yml', 'security/options.json', 'privacy/rules.json',
                     'tests/cases.json', 'src/test_merge.py', 'src/widget.test.js',
                     'reports/evidence/output.json', 'schemas/rules.json', 'contracts/api.json',
                     'package-lock.json', 'Cargo.lock', 'pyproject.toml', 'AGENTS.md',
                     '.gitattributes', 'registry/model-roles.json', 'profiles/options.json',
                     'contract/options.json', 'src/verification_policy.py', 'src/evidence.json'):
            with self.subTest(path=path):
                self.assert_hold(propose_repair(**{**inputs(), 'path': path, 'allowed_paths': [path]}),
                                 'protected_path')

    def test_path_escape_alias_and_case_collision_are_rejected(self):
        for path in ('../outside.json', '/absolute.json', 'src/../options.json',
                     'src\\options.json', 'C:/options.json', 'src//options.json',
                     'src/options.json.', 'src/CON.json', 'src/é.json'):
            with self.subTest(path=path):
                self.assert_hold(propose_repair(**{**inputs(), 'path': path, 'allowed_paths': [path]}))
        for allow in ([], ['src/else.json'], [PATH, PATH], [PATH, PATH.upper()],
                      [PATH, 'src'], [PATH] * 65):
            with self.subTest(allow=allow[:3]):
                self.assert_hold(propose_repair(**{**inputs(), 'allowed_paths': allow}))

    def test_input_objects_are_not_mutated(self):
        source = inputs()
        before = copy.deepcopy(source)
        propose_repair(**source)
        self.assertEqual(source, before)

    def test_json_validation_cannot_be_bypassed_by_extension_case(self):
        bad = b'{"a":1,"a":2}'
        self.assert_hold(propose_repair(path='src/options.JSON', allowed_paths=['src/options.JSON'],
                                        ancestor=bad, head=bad, base=bad))


class CandidateBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.source = inputs()
        self.candidate = {
            'path': PATH,
            'input_sha256': {name: hashlib.sha256(self.source[name]).hexdigest()
                             for name in ('ancestor', 'head', 'base')},
            'content': '{"left":2,"right":3}\n',
            'content_sha256': hashlib.sha256(b'{"left":2,"right":3}\n').hexdigest(),
        }

    def test_valid_untrusted_proposal_is_only_ready_for_independent_verification(self):
        result = validate_candidate(self.candidate, **self.source)
        self.assertEqual(result['disposition'], 'candidate')
        self.assertEqual(result['method'], 'untrusted_proposal')
        self.assertTrue(result['requires_independent_verification'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])

    def test_changed_input_or_candidate_bytes_invalidate_the_binding(self):
        for change in ({'content': '{"left":2,"right":999}\n'},
                       {'content_sha256': '0' * 64}, {'path': 'src/else.json'},
                       {'input_sha256': {**self.candidate['input_sha256'], 'head': '0' * 64}}):
            with self.subTest(change=change):
                result = validate_candidate({**self.candidate, **change}, **self.source)
                self.assertEqual(result['disposition'], 'hold')
        result = validate_candidate(self.candidate, **{**self.source, 'base': raw({'right': 4})})
        self.assertEqual(result['disposition'], 'hold')

    def test_proposals_cannot_claim_authority_or_supply_extra_operations(self):
        for key, value in (('write_authorized', True), ('test_passed', True), ('command', 'anything'),
                           ('files', []), ('model', {'confidence': 1.0})):
            with self.subTest(key=key):
                result = validate_candidate({**self.candidate, key: value}, **self.source)
                self.assertEqual(result['disposition'], 'hold')
                self.assertIsNone(result['candidate'])

    def test_invalid_model_json_is_rejected_despite_matching_digest(self):
        for content in ('{"a":1,"a":2}', '{"a":NaN}', '{"a": "\\ud800"}',
                        '<<<<<<< branch\n=======\n>>>>>>> base\n', '\x00', 'x' * (MAX_BYTES + 1)):
            with self.subTest(content=content[:40]):
                candidate = {**self.candidate, 'content': content,
                             'content_sha256': hashlib.sha256(content.encode()).hexdigest()}
                self.assertEqual(validate_candidate(candidate, **self.source)['disposition'], 'hold')

    def test_variable_width_markers_are_rejected_in_text_inputs_and_proposals(self):
        source = {**self.source, 'path': 'src/notes.txt', 'allowed_paths': ['src/notes.txt'],
                  'ancestor': b'old\n', 'head': b'head\n', 'base': b'base\n'}
        for width in (7, 8, 10):
            for marker in '<=>|':
                with self.subTest(width=width, marker=marker):
                    content = marker * width + ' branch\n'
                    candidate = {**self.candidate, 'path': source['path'], 'content': content,
                                 'input_sha256': {name: hashlib.sha256(source[name]).hexdigest()
                                                  for name in ('ancestor', 'head', 'base')},
                                 'content_sha256': hashlib.sha256(content.encode()).hexdigest()}
                    result = validate_candidate(candidate, **source)
                    self.assertEqual((result['disposition'], result['reason']),
                                     ('hold', 'conflict_markers'))
                    marked = {**source, **{name: content.encode() for name in ('ancestor', 'head', 'base')}}
                    result = propose_repair(**marked)
                    self.assertEqual((result['disposition'], result['reason']),
                                     ('hold', 'conflict_markers'))

    def test_model_cannot_resolve_held_delete_modify_or_protected_input(self):
        for changes in ({'ancestor': b'old', 'head': None, 'base': b'changed'},
                        {'path': 'tests/test_merge.py', 'allowed_paths': ['tests/test_merge.py']},
                        {'modes': ('100644', '120000', '100644')}):
            with self.subTest(changes=changes):
                source = {**self.source, **changes}
                candidate = {**self.candidate, 'path': source['path'],
                             'input_sha256': {name: hashlib.sha256(source[name]).hexdigest()
                                              if source[name] is not None else None
                                              for name in ('ancestor', 'head', 'base')}}
                self.assertEqual(validate_candidate(candidate, **source)['disposition'], 'hold')

    def test_valid_envelope_is_not_a_claim_that_the_proposal_preserves_behavior(self):
        # This deliberate incorrect answer must still require an independent
        # semantic oracle. Envelope validation cannot prove code correctness.
        bad_behavior = '{"left":999,"right":999}\n'
        candidate = {**self.candidate, 'content': bad_behavior,
                     'content_sha256': hashlib.sha256(bad_behavior.encode()).hexdigest()}
        result = validate_candidate(candidate, **self.source)
        self.assertEqual(result['disposition'], 'candidate')
        self.assertTrue(result['requires_independent_verification'])
        self.assertFalse(result['merge_authorized'])


if __name__ == '__main__':
    unittest.main()
