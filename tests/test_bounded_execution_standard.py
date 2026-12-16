"""Central policy tests for B01-B03 bounded execution, two-tier Merkle lineage,
and deterministic metamorphic property gates.

These assertions verify central policy definitions and structural schemas only;
they do not certify downstream consumer runtime execution or empirical results.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import unittest

import bounded_execution_conformance as conformance
import bounded_process
import lineage_manifest
import scientific_ecosystem as science

ROOT = Path(__file__).resolve().parents[1]
TRACK_DIR = ROOT / 'conductor/tracks/bounded_execution_merkle_lineage_20261110'


class BoundedExecutionStandardPolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / 'profiles/scientific-native.json').read_text(encoding='utf-8'))
        self.binding = self.policy.get('bounded_execution_and_lineage', {})
        self.doc_text = (ROOT / 'docs/bounded-execution-merkle-lineage.md').read_text(encoding='utf-8')

    def test_scientific_native_policy_remains_valid_and_preserves_claim_boundary(self):
        self.assertEqual(science.validate_policy(self.policy), [])
        self.assertEqual(self.policy.get('status'), 'approved-policy-not-runtime-acceptance')
        self.assertEqual(self.binding.get('track_id'), 'bounded_execution_merkle_lineage_20261110')
        self.assertEqual(self.binding.get('document'), 'docs/bounded-execution-merkle-lineage.md')
        self.assertTrue((ROOT / self.binding['document']).is_file())
        self.assertFalse(self.binding.get('consumer_runtime_accepted', True))
        self.assertFalse(self.binding.get('automatic_rollout', True))

    def test_b01_bounded_execution_profile_and_doc_bindings(self):
        b01 = self.binding.get('bounded_execution', {})
        self.assertEqual(b01.get('standard_id'), 'B01')
        self.assertEqual(b01.get('canonical_runner_contract'), 'run_bounded.py')
        self.assertEqual(b01.get('central_helper'), 'scripts/bounded_process.py')
        self.assertTrue((ROOT / b01['central_helper']).is_file())
        self.assertEqual(b01.get('conformance_helper'), 'scripts/bounded_execution_conformance.py')
        self.assertTrue((ROOT / b01['conformance_helper']).is_file())
        self.assertTrue(b01.get('isolated_session_required', False))
        self.assertEqual(b01.get('session_parameter'), 'start_new_session=True')
        self.assertEqual(b01.get('rss_sampling_scope'), 'pgid-group')
        self.assertEqual(b01.get('rss_sampling_command'), ['ps', '-o', 'pid=,rss=', '-g', '<pgid>'])
        self.assertFalse(b01.get('single_pid_polling_allowed', True))
        self.assertTrue(b01.get('serial_heavy_runner_discipline', False))
        self.assertTrue(b01.get('stream_logs_to_disk', False))
        self.assertTrue(b01.get('fail_closed_budget_breach', False))
        self.assertTrue(b01.get('process_group_cleanup_required', False))
        self.assertFalse(b01.get('automatic_retries_allowed', True))

        defaults = b01.get('workstation_defaults', {})
        self.assertEqual(defaults.get('rss_limit_gib'), conformance.DEFAULT_WORKSTATION_RSS_LIMIT_GIB)
        self.assertEqual(defaults.get('rss_limit_bytes'), conformance.DEFAULT_WORKSTATION_RSS_LIMIT_BYTES)
        self.assertEqual(defaults.get('wall_clock_limit_minutes'), conformance.DEFAULT_WORKSTATION_TIMEOUT_MINUTES)
        self.assertEqual(defaults.get('wall_clock_limit_seconds'), conformance.DEFAULT_WORKSTATION_TIMEOUT_SECONDS)

        for token in (
            'start_new_session=True',
            'ps -o pid=,rss= -g <pgid>',
            '4 GiB',
            '40 minutes',
            'run_bounded.py',
            'scripts/bounded_process.py',
            'scripts/bounded_execution_conformance.py',
            'os.killpg',
            'Zero automatic retries',
        ):
            self.assertIn(token, self.doc_text)

    def test_b02_two_tier_merkle_lineage_profile_schema_and_doc_bindings(self):
        b02 = self.binding.get('two_tier_merkle_lineage', {})
        self.assertEqual(b02.get('standard_id'), 'B02')
        self.assertEqual(b02.get('schema'), 'schemas/two-tier-merkle-lineage-v1.schema.json')
        self.assertEqual(b02.get('central_verifier'), 'scripts/lineage_manifest.py')
        self.assertTrue((ROOT / b02['schema']).is_file())
        self.assertTrue((ROOT / b02['central_verifier']).is_file())
        self.assertEqual(b02.get('candidate_algorithm'), lineage_manifest.ALGORITHM)
        self.assertFalse(b02.get('consumer_encoding_parity_qualified', True))
        self.assertEqual(b02.get('tier_1_digest_field'), 'runner_closure_sha256')
        self.assertEqual(b02.get('tier_2_root_field'), 'evidence_registry_merkle_root')
        self.assertTrue(b02.get('disjoint_tiers_required', False))
        self.assertTrue(b02.get('acyclic_declared_dependencies_required', False))
        self.assertFalse(b02.get('self_referential_hash_cycles_allowed', True))

        alignment = b02.get('reference_alignment', {})
        self.assertEqual(alignment.get('tobac', {}).get('repository'), 'edithatogo/tobac')
        self.assertEqual(alignment.get('tobac', {}).get('reference_path'), 'scripts/hosted_lineage.py')
        self.assertEqual(alignment.get('archive_govt_nz', {}).get('repository'), 'edithatogo/archive-govt-nz')
        self.assertEqual(
            alignment.get('archive_govt_nz', {}).get('reference_track'),
            'tobac_merkle_lineage_provenance_20261110',
        )

        for token in (
            'runner_closure_sha256',
            'evidence_registry_merkle_root',
            'sha256-merkle-candidate-v1',
            'schemas/two-tier-merkle-lineage-v1.schema.json',
            'scripts/hosted_lineage.py',
            'tobac_merkle_lineage_provenance_20261110',
        ):
            self.assertIn(token, self.doc_text)

    def test_b03_deterministic_metamorphic_property_gate_bindings(self):
        b03 = self.binding.get('metamorphic_property_gate', {})
        self.assertEqual(b03.get('standard_id'), 'B03')
        self.assertTrue(b03.get('deterministic_execution_required', False))
        self.assertEqual(b03.get('hypothesis_settings'), {'derandomize': True, 'deadline': None})
        self.assertTrue(b03.get('proptest_deterministic_seed_required', False))
        self.assertTrue(b03.get('analytical_reference_oracles_required', False))
        self.assertEqual(
            set(b03.get('required_invariant_families', [])),
            {
                'semigroup-subdivision',
                'mass-cohort-conservation',
                'dominance-partial-identification-interval-monotonicity',
                'blackwell-garbling-non-negativity',
            },
        )
        consumers = b03.get('reference_consumers', {})
        self.assertEqual(consumers.get('tobac', {}).get('repository'), 'edithatogo/tobac')
        self.assertEqual(consumers.get('tobac', {}).get('reference_path'), 'tests/engineering/test_properties.py')
        for key, repo in (('voiage', 'edithatogo/voiage'), ('innovate', 'edithatogo/innovate'), ('kairos', 'edithatogo/kairos')):
            self.assertEqual(consumers.get(key, {}).get('repository'), repo)

        for token in (
            '@settings(derandomize=True, deadline=None)',
            'proptest',
            'semigroup-subdivision',
            'mass-cohort-conservation',
            'dominance-partial-identification-interval-monotonicity',
            'blackwell-garbling-non-negativity',
            'tests/engineering/test_properties.py',
            'edithatogo/voiage',
            'edithatogo/innovate',
            'edithatogo/kairos',
        ):
            self.assertIn(token, self.doc_text)

    def test_conductor_track_remains_in_progress_with_five_central_tasks_checked(self):
        metadata = json.loads((TRACK_DIR / 'metadata.json').read_text(encoding='utf-8'))
        self.assertEqual(metadata.get('track_id'), 'bounded_execution_merkle_lineage_20261110')
        self.assertEqual(metadata.get('status'), 'in_progress')
        self.assertTrue(metadata.get('central_policy_implemented', False))
        self.assertFalse(metadata.get('consumer_runtime_accepted', True))
        self.assertFalse(metadata.get('automatic_rollout', True))
        self.assertEqual(metadata.get('plan_tasks_completed'), 5)
        self.assertEqual(metadata.get('plan_tasks_total'), 5)

        plan_text = (TRACK_DIR / 'plan.md').read_text(encoding='utf-8')
        checked = re.findall(r'^- \[x\] ', plan_text, flags=re.MULTILINE)
        unchecked = re.findall(r'^- \[ \] ', plan_text, flags=re.MULTILINE)
        self.assertEqual(len(checked), 5)
        self.assertEqual(len(unchecked), 0)

        index_text = (TRACK_DIR / 'index.md').read_text(encoding='utf-8')
        self.assertIn('docs/bounded-execution-merkle-lineage.md', index_text)
        self.assertIn('schemas/two-tier-merkle-lineage-v1.schema.json', index_text)


if __name__ == '__main__':
    unittest.main()
