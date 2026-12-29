"""Offline metadata-only candidate contract tests; no artifact execution."""

from copy import deepcopy
import unittest

from native_archive_intake import assess_intake


def fixture():
    return {
        'schema_version': 1,
        'profile': 'native_archive_intake_candidate',
        'source': {'repository': 'fixture/example', 'commit': 'a' * 40, 'tag': 'v1.0.0'},
        'run': {'id': 10, 'attempt': 1},
        'required_targets': ['aarch64-apple-darwin', 'x86_64-unknown-linux-gnu'],
        'targets': [
            {
                'target': 'aarch64-apple-darwin',
                'artifact_id': 11,
                'transport_sha256': 'b' * 64,
                'archive_sha256': 'c' * 64,
                'archive_size_bytes': 20,
                'member_sha256': 'd' * 64,
                'inventory_sha256': None,
                'target_contract_sha256': None,
            },
            {
                'target': 'x86_64-unknown-linux-gnu',
                'artifact_id': 12,
                'transport_sha256': 'e' * 64,
                'archive_sha256': 'f' * 64,
                'archive_size_bytes': 21,
                'member_sha256': '1' * 64,
                'inventory_sha256': '2' * 64,
                'target_contract_sha256': '3' * 64,
            },
        ],
        'disposition': 'held',
        'publish_authorized': False,
        'write_authorized': False,
        'hosted_attestation_verified': False,
    }


class NativeArchiveIntakeTests(unittest.TestCase):
    def test_complete_target_set_remains_held(self):
        value = fixture()
        prior = deepcopy(value)
        result = assess_intake(value)
        self.assertEqual(result['missing_targets'], [])
        self.assertEqual(result['inventory_pending'], ['aarch64-apple-darwin'])
        self.assertEqual(result['target_contract_pending'], ['aarch64-apple-darwin'])
        self.assertFalse(result['publish_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['hosted_attestation_verified'])
        self.assertEqual(value, prior)

    def test_missing_target_explicit(self):
        value = fixture()
        value['targets'].pop()
        self.assertEqual(assess_intake(value)['missing_targets'], ['x86_64-unknown-linux-gnu'])

    def test_duplicate_target_rejected(self):
        value = fixture()
        value['targets'][1]['target'] = value['targets'][0]['target']
        with self.assertRaises(ValueError):
            assess_intake(value)

    def test_duplicate_artifact_id_rejected(self):
        value = fixture()
        value['targets'][1]['artifact_id'] = value['targets'][0]['artifact_id']
        with self.assertRaises(ValueError):
            assess_intake(value)

    def test_unexpected_target_rejected(self):
        value = fixture()
        value['targets'][0]['target'] = 'aarch64-unknown-linux-gnu'
        with self.assertRaises(ValueError):
            assess_intake(value)

    def test_no_publish_or_attestation_claims(self):
        for key in ('publish_authorized', 'write_authorized', 'hosted_attestation_verified'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess_intake(dict(fixture(), **{key: True}))

    def test_invalid_metadata_rejected(self):
        for change in (
            {'archive_sha256': 'unverified'},
            {'artifact_id': 0},
            {'archive_size_bytes': 0},
            {'unrecognized_claim': 'accepted'},
        ):
            value = fixture()
            value['targets'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                assess_intake(value)

    def test_integer_identifiers_and_sizes_are_not_floats_or_booleans(self):
        for key, value in (
            ('artifact_id', 11.0),
            ('artifact_id', True),
            ('archive_size_bytes', 20.0),
            ('archive_size_bytes', True),
        ):
            data = fixture()
            data['targets'][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                assess_intake(data)
        for key in ('id', 'attempt'):
            data = fixture()
            data['run'][key] = 1.0
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess_intake(data)

    def test_held_flags_require_actual_booleans(self):
        for key in ('publish_authorized', 'write_authorized', 'hosted_attestation_verified'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess_intake(dict(fixture(), **{key: 0}))
        with self.assertRaises(ValueError):
            assess_intake(dict(fixture(), schema_version=True))

    def test_all_declared_references_are_not_verification(self):
        value = fixture()
        value['targets'][0]['inventory_sha256'] = '4' * 64
        value['targets'][0]['target_contract_sha256'] = '5' * 64
        result = assess_intake(value)
        self.assertEqual(result['inventory_pending'], [])
        self.assertEqual(result['target_contract_pending'], [])
        self.assertEqual(result['disposition'], 'held')
        self.assertEqual(result['evidence_class'], 'declared_metadata_only')

    def test_matching_expected_context_preserves_held_result_and_inputs(self):
        document = fixture()
        expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
        expected['required_targets'].reverse()
        before = deepcopy((document, expected))
        self.assertEqual(assess_intake(document, expected_context=expected), assess_intake(document))
        self.assertEqual((document, expected), before)

    def test_expected_source_mismatch_is_rejected(self):
        for key, value in (('repository', 'fixture/other'), ('commit', 'b' * 40), ('tag', 'v2.0.0')):
            document = fixture()
            expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
            expected['source'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess_intake(document, expected_context=expected)

    def test_expected_run_or_attempt_mismatch_is_rejected(self):
        for key in ('id', 'attempt'):
            document = fixture()
            expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
            expected['run'][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                assess_intake(document, expected_context=expected)

    def test_expected_required_target_set_must_match(self):
        document = fixture()
        for targets in (
            document['required_targets'][:1],
            document['required_targets'] + ['aarch64-unknown-linux-gnu'],
        ):
            expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
            expected['required_targets'] = targets
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                assess_intake(document, expected_context=expected)

    def test_expected_context_requires_all_three_fields(self):
        document = fixture()
        complete = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
        for expected in (
            {},
            {'source': document['source']},
            {**complete, 'disposition': 'held'},
            [],
            'not a context object',
        ):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                assess_intake(document, expected_context=expected)

    def test_expected_context_is_validated_without_numeric_coercion(self):
        document = fixture()
        for field, value in (
            ('source', {**document['source'], 'commit': 'invalid'}),
            ('run', {'id': 10.0, 'attempt': 1}),
            ('run', {'id': 10, 'attempt': 1.0}),
            ('run', {'id': 10, 'attempt': True}),
            ('required_targets', []),
            ('required_targets', document['required_targets'] * 2),
        ):
            expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
            expected[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                assess_intake(document, expected_context=expected)

    def test_matching_expected_context_keeps_missing_target_explicit(self):
        document = fixture()
        expected = {key: deepcopy(document[key]) for key in ('source', 'run', 'required_targets')}
        document['targets'].pop()
        result = assess_intake(document, expected_context=expected)
        self.assertEqual(result['missing_targets'], ['x86_64-unknown-linux-gnu'])
        self.assertEqual(result['disposition'], 'held')
        self.assertFalse(result['publish_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['hosted_attestation_verified'])


if __name__ == '__main__':
    unittest.main()
