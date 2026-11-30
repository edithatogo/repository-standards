import unittest

from action_dependency_update import ReviewError, blob, inspect

A, B, C = 'a' * 40, 'b' * 40, 'c' * 40


def workflow(pin=A, extra=''):
    return (f'name: Fixture\non: push\npermissions: {{contents: read}}\njobs:\n  check:\n'
            f'    runs-on: ubuntu-24.04\n    steps:\n      - uses: example/action@{pin} # v1.0.0\n'
            f'        with:\n          enabled: true\n{extra}').encode()


def compare(before, after):
    return inspect(before, after, before_blob=blob(before), after_blob=blob(after))


class ActionDependencyTests(unittest.TestCase):
    def test_literal_pin_and_version_comment_only(self):
        old = workflow()
        new = workflow(B).replace(b'v1.0.0', b'v1.1.0')
        result = compare(old, new)
        self.assertEqual(result['pin_updates'], 1)
        self.assertTrue(result['pin_only_text_delta'])
        self.assertEqual(result['holds'], [])
        self.assertFalse(result['action_provenance_verified'])
        self.assertFalse(result['compatibility_verified'])
        self.assertFalse(result['automerge_eligible'])
        self.assertFalse(result['write_authorized'])

    def test_non_pin_changes_hold_even_with_pin_update(self):
        for new in (workflow(B).replace(b'enabled: true', b'enabled: false'),
                    workflow(B).replace(b'contents: read', b'contents: write'),
                    workflow(B).replace(b'# v1.0.0', b'# different comment'),
                    workflow(B).replace(b'ubuntu-24.04', b'ubuntu-latest')):
            with self.subTest(new=new):
                result = compare(workflow(), new)
                self.assertFalse(result['pin_only_text_delta'])
                self.assertIn('non_pin_text_change', result['holds'])

    def test_nested_uses_inside_run_or_inputs_not_masked(self):
        old = workflow(extra=f'      - run: |\n          uses: example/other@{A} # v1.0.0\n')
        new = old.replace(A.encode(), B.encode())
        result = compare(old, new)
        self.assertEqual(result['pin_updates'], 1)
        self.assertIn('non_pin_text_change', result['holds'])
        old = workflow(extra=f'          uses: example/other@{A}\n')
        result = compare(old, old.replace(A.encode(), B.encode()))
        self.assertEqual(result['pin_updates'], 1)
        self.assertIn('non_pin_text_change', result['holds'])

    def test_composite_and_reusable_job_slots(self):
        for old in (f'name: Fixture\nruns:\n  using: composite\n  steps:\n    - uses: owner/action/sub@{A}\n',
                    f'name: Fixture\non: workflow_call\njobs:\n  reusable:\n    uses: owner/repo/.github/workflows/a.yml@{A}\n'):
            result = compare(old.encode(), old.replace(A, B).encode())
            self.assertEqual(result['pin_updates'], 1)
            self.assertTrue(result['pin_only_text_delta'])

    def test_action_identity_and_mutable_pin_remain_held(self):
        a = compare(workflow(), workflow(B).replace(b'example/action', b'other/action'))
        self.assertEqual(a['pin_updates'], 0)
        self.assertIn('non_pin_text_change', a['holds'])
        for ref in ('v2', '${{ inputs.ref }}', 'B' * 40):
            with self.subTest(ref=ref):
                b = compare(workflow(), workflow(ref))
                self.assertIn('unsupported_action_reference', b['holds'])
                self.assertFalse(b['pin_only_text_delta'])

    def test_unchanged_pin_with_changed_comment_is_not_a_pin_update(self):
        result = compare(workflow(), workflow().replace(b'v1.0.0', b'v2.0.0'))
        self.assertEqual(result['pin_updates'], 0)
        self.assertIn('non_pin_text_change', result['holds'])

    def test_unchanged_local_reference_allowed(self):
        extra = '      - uses: ./.github/actions/local\n'
        result = compare(workflow(extra=extra), workflow(B, extra=extra))
        self.assertTrue(result['pin_only_text_delta'])
        self.assertEqual(result['holds'], [])

    def test_ambiguous_yaml_refused(self):
        for raw in (workflow() + b'permissions: write-all\n',
                    workflow().replace(b'jobs:', b'jobs: &jobs') + b'other: *jobs\n',
                    workflow().replace(b'permissions:', b'permissions: !!map'),
                    workflow() + b'---\nname: another\n',
                    workflow().replace(b'        with:', b'        uses: example/other@' + C.encode() + b'\n        with:')):
            with self.subTest(raw=raw[:40]), self.assertRaises(ReviewError):
                compare(raw, raw)

    def test_blob_binding_and_bounded_output(self):
        with self.assertRaises(ReviewError):
            inspect(workflow(), workflow(B), before_blob='0'*40, after_blob=blob(workflow(B)))
        result = compare(workflow(), workflow(B))
        self.assertNotIn('example/action', repr(result))
        self.assertNotIn(A, repr(result))
        self.assertNotIn(B, repr(result))

    def test_reserved_mask_marker_cannot_be_supplied_as_input(self):
        old = workflow(extra='          value: <changed-pin-field>\n')
        new = old.replace(A.encode(), B.encode())
        with self.assertRaises(ReviewError):
            compare(old, new)
