import copy
import hashlib
import json
from pathlib import Path
import re
import unittest

import lineage_manifest as lineage

ROOT = Path(__file__).resolve().parents[1]


def digest(value):
    return hashlib.sha256(value).hexdigest()


def fixture():
    objects = {'runner/parser.py': b'parser', 'raw/a.csv': b'raw a', 'extract/a.csv': b'extract a',
               'raw/b.csv': b'raw b', 'extract/b.csv': b'extract b'}
    closure = [{'path': 'runner/parser.py', 'sha256': digest(objects['runner/parser.py'])}]
    rows = [{'artifact_id': item, 'raw_path': f'raw/{item}.csv', 'extract_path': f'extract/{item}.csv',
             'raw_bytes_sha256': digest(objects[f'raw/{item}.csv']),
             'extract_sha256': digest(objects[f'extract/{item}.csv']),
             'depends_on': ['a'] if item == 'b' else []} for item in ('a', 'b')]
    document = dict(schema_version=1, algorithm='sha256-merkle-candidate-v1',
                    runner_files=closure, artifacts=rows,
                    runner_closure_sha256=lineage.closure_digest(closure),
                    evidence_registry_merkle_root=lineage.registry_root(rows))
    return document, objects


def three_node_fixture():
    objects = {
        'runner/parser.py': b'parser',
        'raw/a.csv': b'raw a', 'extract/a.csv': b'extract a',
        'raw/b.csv': b'raw b', 'extract/b.csv': b'extract b',
        'raw/c.csv': b'raw c', 'extract/c.csv': b'extract c',
    }
    closure = [{'path': 'runner/parser.py', 'sha256': digest(objects['runner/parser.py'])}]
    deps = {'a': [], 'b': ['a'], 'c': ['b']}
    rows = [{'artifact_id': item, 'raw_path': f'raw/{item}.csv', 'extract_path': f'extract/{item}.csv',
             'raw_bytes_sha256': digest(objects[f'raw/{item}.csv']),
             'extract_sha256': digest(objects[f'extract/{item}.csv']),
             'depends_on': list(deps[item])} for item in ('a', 'b', 'c')]
    document = dict(schema_version=1, algorithm='sha256-merkle-candidate-v1',
                    runner_files=closure, artifacts=rows,
                    runner_closure_sha256=lineage.closure_digest(closure),
                    evidence_registry_merkle_root=lineage.registry_root(rows))
    return document, objects


def flip_last_hex(value):
    return value[:-1] + ('0' if value[-1] != '0' else '1')


class LineageTests(unittest.TestCase):
    def check(self, doc, objects, expected=None):
        raw = json.dumps(doc, separators=(',', ':')).encode()
        return lineage.inspect_manifest(raw, objects, expected_digest=expected or digest(raw))

    def test_reordered_registry_reproduces_root_but_not_manifest_digest(self):
        doc, objects = fixture()
        original = self.check(doc, objects)
        doc['artifacts'].reverse()
        result = self.check(doc, objects)
        self.assertEqual(result['evidence_registry_merkle_root'], original['evidence_registry_merkle_root'])
        self.assertFalse(result['provenance_verified'])
        self.assertFalse(result['scientific_qualification'])

    def test_raw_extract_or_runner_tampering_and_missing_objects_fail(self):
        doc, objects = fixture()
        for path in ('raw/a.csv', 'extract/a.csv', 'runner/parser.py'):
            with self.subTest(path=path), self.assertRaises(lineage.LineageError):
                self.check(doc, dict(objects, **{path: b'tampered'}))
        del objects['raw/a.csv']
        with self.assertRaises(lineage.LineageError):
            self.check(doc, objects)

    def test_self_reference_dependency_cycle_and_unknown_dependency_fail(self):
        for dep in ('b', 'a', 'missing'):
            doc, objects = fixture()
            doc['artifacts'][0]['depends_on'] = [dep]
            with self.subTest(dep=dep), self.assertRaises(lineage.LineageError):
                self.check(doc, objects)

    def test_manifest_substitution_requires_independent_digest(self):
        doc, objects = fixture()
        expected = digest(json.dumps(doc, separators=(',', ':')).encode())
        doc['artifacts'][1]['depends_on'] = []
        with self.assertRaises(lineage.LineageError):
            self.check(doc, objects, expected)

    def test_cross_tier_alias_and_unlisted_object_fail(self):
        doc, objects = fixture()
        with self.assertRaises(lineage.LineageError):
            self.check(doc, dict(objects, **{'extra.txt': b'unknown'}))
        doc['artifacts'][0]['raw_path'] = 'runner/parser.py'
        with self.assertRaises(lineage.LineageError):
            self.check(doc, objects)


class TwoTierSchemaAndTamperTests(unittest.TestCase):
    def check(self, doc, objects, expected=None):
        raw = json.dumps(doc, separators=(',', ':')).encode()
        return lineage.inspect_manifest(raw, objects, expected_digest=expected or digest(raw))

    def test_schema_file_has_no_remote_refs_and_accepts_valid_manifest(self):
        schema_path = ROOT / 'schemas/two-tier-merkle-lineage-v1.schema.json'
        self.assertEqual(lineage.SCHEMA_PATH, schema_path)
        schema_text = schema_path.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'"\$ref"\s*:\s*"(?!#)', schema_text))
        schema = json.loads(schema_text)
        self.assertEqual(schema['properties']['schema_version']['const'], 1)
        self.assertEqual(schema['properties']['algorithm']['const'], lineage.ALGORITHM)

        doc, objects = fixture()
        lineage.validate_manifest_schema(doc)
        result = self.check(doc, objects)
        self.assertEqual(result['objects_verified'], 5)
        self.assertFalse(result['provenance_verified'])
        self.assertFalse(result['scientific_qualification'])
        self.assertFalse(result['write_authorized'])

    def test_schema_rejects_malformed_and_overclaimed_manifests(self):
        base, _ = fixture()
        bad_cases = (
            ('wrong_schema_version', {**base, 'schema_version': 2}),
            ('overclaimed_consumer_algorithm', {**base, 'algorithm': 'tobac-merkle-v1'}),
            ('extra_top_level_field', {**base, 'consumer_certified': True}),
            ('missing_merkle_root', {k: v for k, v in base.items() if k != 'evidence_registry_merkle_root'}),
            ('uppercase_sha256', {**base, 'runner_closure_sha256': base['runner_closure_sha256'].upper()}),
            ('empty_runner_tier', {**base, 'runner_files': []}),
            ('empty_artifact_tier', {**base, 'artifacts': []}),
            ('duplicate_depends_on', {
                **base,
                'artifacts': [
                    base['artifacts'][0],
                    {**base['artifacts'][1], 'depends_on': ['a', 'a']},
                ],
            }),
            ('extra_runner_field', {
                **base,
                'runner_files': [{**base['runner_files'][0], 'mode': '0755'}],
            }),
            ('extra_artifact_field', {
                **base,
                'artifacts': [{**base['artifacts'][0], 'signed': True}, base['artifacts'][1]],
            }),
        )
        for label, candidate in bad_cases:
            with self.subTest(case=label):
                with self.assertRaisesRegex(lineage.LineageError, '^schema_validation_failed$'):
                    lineage.validate_manifest_schema(candidate)

    def test_cycle_detection_rejects_self_mutual_and_transitive_cycles(self):
        # Self-referential cycle: a -> a
        doc, objects = fixture()
        doc['artifacts'][0]['depends_on'] = ['a']
        with self.assertRaisesRegex(lineage.LineageError, '^cyclic_dependency$'):
            self.check(doc, objects)

        # 2-node mutual cycle: a -> b -> a
        doc, objects = fixture()
        doc['artifacts'][0]['depends_on'] = ['b']
        with self.assertRaisesRegex(lineage.LineageError, '^cyclic_dependency$'):
            self.check(doc, objects)

        # 3-node transitive cycle: a -> c -> b -> a
        doc3, objects3 = three_node_fixture()
        self.assertEqual(self.check(doc3, objects3)['objects_verified'], 7)
        doc3['artifacts'][0]['depends_on'] = ['c']
        with self.assertRaisesRegex(lineage.LineageError, '^cyclic_dependency$'):
            self.check(doc3, objects3)

    def test_overlapping_tiers_and_case_folded_collisions_fail(self):
        overlap_cases = (
            ('raw_overlaps_runner', lambda d, o: (
                d['artifacts'][0].__setitem__('raw_path', 'runner/parser.py'),
                o.__setitem__('runner/parser.py', o['raw/a.csv']),
            )),
            ('extract_overlaps_runner', lambda d, o: (
                d['artifacts'][0].__setitem__('extract_path', 'runner/parser.py'),
            )),
            ('case_folded_cross_tier_overlap', lambda d, o: (
                d['artifacts'][0].__setitem__('raw_path', 'RUNNER/parser.py'),
            )),
            ('raw_equals_extract', lambda d, o: (
                d['artifacts'][0].__setitem__('extract_path', d['artifacts'][0]['raw_path']),
            )),
        )
        for label, mutate in overlap_cases:
            with self.subTest(case=label):
                doc, objects = fixture()
                mutate(doc, objects)
                with self.assertRaisesRegex(lineage.LineageError, '^path_collision_or_invalid$'):
                    self.check(doc, objects)

    def test_mutated_digests_and_tampered_roots_fail_closed(self):
        # Mutated raw_bytes_sha256 without updating staged bytes
        doc, objects = fixture()
        doc['artifacts'][0]['raw_bytes_sha256'] = flip_last_hex(doc['artifacts'][0]['raw_bytes_sha256'])
        doc['evidence_registry_merkle_root'] = lineage.registry_root(doc['artifacts'])
        with self.assertRaisesRegex(lineage.LineageError, '^object_identity$'):
            self.check(doc, objects)

        # Mutated extract_sha256 without updating staged bytes
        doc, objects = fixture()
        doc['artifacts'][0]['extract_sha256'] = flip_last_hex(doc['artifacts'][0]['extract_sha256'])
        doc['evidence_registry_merkle_root'] = lineage.registry_root(doc['artifacts'])
        with self.assertRaisesRegex(lineage.LineageError, '^object_identity$'):
            self.check(doc, objects)

        # Mutated raw bytes + matching raw_bytes_sha256 pin, but stale Merkle root
        doc, objects = fixture()
        objects['raw/a.csv'] = b'raw a mutated'
        doc['artifacts'][0]['raw_bytes_sha256'] = digest(objects['raw/a.csv'])
        with self.assertRaisesRegex(lineage.LineageError, '^root_mismatch$'):
            self.check(doc, objects)

        # Tampered runner_closure_sha256
        doc, objects = fixture()
        doc['runner_closure_sha256'] = flip_last_hex(doc['runner_closure_sha256'])
        with self.assertRaisesRegex(lineage.LineageError, '^root_mismatch$'):
            self.check(doc, objects)

        # Tampered evidence_registry_merkle_root
        doc, objects = fixture()
        doc['evidence_registry_merkle_root'] = flip_last_hex(doc['evidence_registry_merkle_root'])
        with self.assertRaisesRegex(lineage.LineageError, '^root_mismatch$'):
            self.check(doc, objects)

    def test_self_referential_manifest_bytes_in_staged_objects_fail(self):
        doc, objects = fixture()
        raw = json.dumps(doc, separators=(',', ':')).encode()
        # Even if a caller replaces staged object bytes with raw manifest bytes, reject
        objects_with_raw = copy.deepcopy(objects)
        objects_with_raw['raw/a.csv'] = raw
        with self.assertRaisesRegex(lineage.LineageError, '^object_identity$'):
            lineage.inspect_manifest(raw, objects_with_raw, expected_digest=digest(raw))


if __name__ == '__main__':
    unittest.main()
