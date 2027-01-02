"""Generated-project qualification must never satisfy live consumer rollout gates."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

import fastjsonschema

from _schema_validation import compile_schema

from build_blast_radius import build_graph

ROOT = Path(__file__).resolve().parents[1]


class CanaryRegistryTests(unittest.TestCase):
    def setUp(self):
        self.qualifications = json.loads((ROOT / 'registry/canaries.json').read_text())
        self.registry = {'repositories': [{'profile': 'python', 'repository': 'example/consumer'}]}

    def test_generated_component_does_not_grant_consumer_acceptance(self):
        graph = build_graph(self.registry, self.qualifications)
        profile = graph['profiles']['python']
        self.assertEqual(graph['evidence_scope'], 'configuration_only')
        self.assertIsNone(profile['canary'])
        self.assertEqual(profile['component_qualification']['path'], 'templates/python')
        self.assertEqual(profile['rollout_gate'], 'consumer_canary_required')

    def test_legacy_live_canary_remains_a_distinct_required_gate(self):
        legacy = {'schema_version': 1, 'canaries': [{'profile': 'python', 'repository': 'example/pilot'}]}
        profile = build_graph(self.registry, legacy)['profiles']['python']
        self.assertEqual(profile['canary'], 'example/pilot')
        self.assertIsNone(profile['component_qualification'])
        self.assertEqual(profile['rollout_gate'], 'canary_success')

    def test_retired_and_archived_repositories_are_not_rollout_targets(self):
        for field, value in [('canonical_status', 'superseded'), ('maintenance_tier', 'historical'),
                             ('support_status', 'unsupported'), ('archived', True), ('disabled', True)]:
            with self.subTest(field=field):
                registry = deepcopy(self.registry)
                registry['repositories'].append({'profile': 'python', 'repository': 'example/retired', field: value})
                row = build_graph(registry, self.qualifications)['profiles']['python']
                self.assertEqual(row['repositories'], ['example/consumer'])
                self.assertEqual(row['blast_radius'], 1)

    def test_ambiguous_profile_configuration_is_rejected(self):
        duplicate = deepcopy(self.qualifications)
        duplicate['component_qualifications'].append(duplicate['component_qualifications'][0])
        with self.assertRaisesRegex(ValueError, 'duplicate component'):
            build_graph(self.registry, duplicate)

    def test_schema_does_not_allow_component_rollout_acceptance(self):
        validate = compile_schema(json.loads((ROOT / 'schemas/canary-registry.schema.json').read_text()))
        validate(self.qualifications)
        forged = deepcopy(self.qualifications)
        forged['component_qualifications'][0]['acceptance'] = 'estate_deployed'
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(forged)
        with self.assertRaisesRegex(ValueError, 'cannot grant'):
            build_graph(self.registry, forged)

    def test_unknown_registry_version_fails_closed(self):
        unknown = deepcopy(self.qualifications)
        unknown['schema_version'] = 99
        with self.assertRaisesRegex(ValueError, 'unsupported'):
            build_graph(self.registry, unknown)


if __name__ == '__main__':
    unittest.main()
