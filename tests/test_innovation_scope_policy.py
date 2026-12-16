"""Central policy assertions; these do not certify consumer implementations."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InnovationScopePolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / 'profiles/scientific-native.json').read_text())

    def test_innovate_scope_preserves_origin_and_extensions(self):
        scope = self.policy['capabilities']['innovate']['owns']
        for required in ('innovation', 'policy diffusion', 'competition', 'substitution', 'hype'):
            self.assertIn(required, scope)

    def test_innovate_native_and_dataframe_contract(self):
        contract = self.policy.get('runtime_contracts', {}).get('innovate', {})
        self.assertEqual(contract.get('scientific_engine'), 'rust-only')
        self.assertEqual(contract.get('tabular_engine'), 'polars')
        self.assertEqual(set(contract.get('unsupported_runtime_packages', [])), {'pandas', 'xarray'})
        self.assertFalse(contract.get('host_fallback', True))
        self.assertFalse(contract.get('runtime_accepted', True))

    def test_vop_is_a_poc_and_generic_methods_promote_to_voiage(self):
        item = self.policy['capabilities']['vop_poc_nz']
        self.assertEqual(item.get('lifecycle_role'), 'proof-of-concept')
        self.assertEqual(item.get('generic_decision_capability_owner'), 'voiage')
        self.assertIn('voiage', item['providers'])

    def test_game_runtime_has_one_library_owner_and_keeps_application_separate(self):
        item = self.policy['capabilities'].get('game-runtime', {})
        self.assertEqual(item.get('kind'), 'library')
        self.assertEqual(item.get('repository'), 'edithatogo/paignia')
        self.assertEqual(item.get('incubator_repository'), 'edithatogo/new-drug-reimbursement-game')
        self.assertEqual(item.get('source_paths'), ['crates/paignia-core', 'crates/paignia-solve'])
        self.assertEqual(item.get('display_name'), 'Paignia')
        self.assertEqual(item.get('identity_status'), 'chosen-name-publication-checks-pending')
        self.assertTrue(item.get('standalone_repository_created', False))
        self.assertFalse(item.get('packages_published', True))
        self.assertFalse(item.get('static_solver_requires_simulator', True))
        self.assertEqual(item.get('status'), 'extraction-and-qualification-required')
        self.assertNotIn('new-drug-reimbursement-game', item.get('providers', []))

    def test_feedback_is_artifact_only_and_forward_adapter_is_optional(self):
        self.assertNotIn('voiage', self.policy['capabilities']['innovate']['providers'])
        matches = [x for x in self.policy.get('planned_adapters', [])
                   if x.get('consumer') == 'voiage' and x.get('provider') == 'innovate']
        self.assertEqual(len(matches), 1)
        self.assertTrue(matches[0].get('optional', False))
        self.assertEqual(self.policy.get('decision_feedback'), 'versioned-artifacts-through-application-orchestration')

    def test_frontier_policy_does_not_claim_alignment_already_passed(self):
        self.assertEqual(self.policy.get('status'), 'approved-policy-not-runtime-acceptance')
        self.assertEqual(self.policy.get('python'), '3.15.2')
        self.assertEqual(self.policy.get('candidate_checks'), ['security', 'build', 'numerical', 'consumer', 'resource'])
        self.assertFalse(self.policy.get('automatic_consumer_migration', True))

    def test_minimal_cores_do_not_require_optional_providers(self):
        for key in ('kairos', 'innovate', 'voiage', 'game-runtime'):
            self.assertEqual(self.policy['capabilities'][key]['providers'], [])
        pairs = {(x['consumer'], x['provider']): x for x in self.policy['planned_adapters']}
        for pair in (('innovate', 'kairos'), ('innovate', 'game-runtime'),
                     ('game-runtime', 'kairos'), ('game-runtime', 'uogto-semantics')):
            self.assertTrue(pairs.get(pair, {}).get('optional', False))

    def test_scoped_release_units_do_not_waive_claimed_gates(self):
        rules = self.policy.get('scientific_refinements', {}).get('release', {})
        self.assertEqual(rules.get('units'), ['native-core', 'data-bindings', 'optional-integrations'])
        self.assertFalse(rules.get('optional_integration_blocks_core', True))
        self.assertTrue(rules.get('all_claimed_capabilities_require_evidence', False))
        self.assertTrue(rules.get('unresolved_obligations_retained', False))

    def test_game_results_and_information_isolation_are_required(self):
        rules = self.policy.get('scientific_refinements', {}).get('games', {})
        self.assertTrue(rules.get('player_observation_isolation', False))
        self.assertTrue(rules.get('offline_game_access_is_not_live_policy_access', False))
        fields = set(rules.get('required_result_fields', []))
        self.assertTrue({'game_class', 'information_structure', 'solution_concept',
                         'algorithm_version', 'status', 'tolerance', 'residuals',
                         'selection_rule', 'completeness_claim'} <= fields)
        self.assertTrue(rules.get('equilibrium_and_behavioural_predictions_distinct', False))

    def test_information_estimands_and_randomness_are_not_conflated(self):
        rules = self.policy.get('scientific_refinements', {}).get('decision', {})
        self.assertEqual(set(rules.get('estimands', [])),
                         {'conventional-evpi-evsi', 'net-benefit-of-research',
                          'strategic-information-value', 'social-information-value'})
        self.assertFalse(rules.get('clip_strategic_values_to_zero', True))
        self.assertTrue(rules.get('conditional_expectation_before_decision_maximisation', False))
        self.assertTrue(rules.get('monte_carlo_error_reported', False))
        axes = set(self.policy.get('scientific_refinements', {}).get('uncertainty_axes', []))
        self.assertEqual(axes, {'parameter', 'structural', 'simulation', 'measurement', 'strategic', 'numerical'})

    def test_adversarial_scientific_and_feature_validation(self):
        rules = self.policy.get('scientific_refinements', {}).get('validation', {})
        for field in ('prior_only_inference_negative_control', 'data_dependent_sbc',
                      'metamorphic_invariants', 'hype_scale_identification',
                      'medicines_observation_shocks', 'effective_and_known_dates',
                      'resolved_cargo_feature_closures', 'lazy_polars_equivalence'):
            self.assertTrue(rules.get(field, False), field)
        self.assertEqual(rules.get('fit_assessment_dimensions'),
                         ['execution', 'convergence', 'identification', 'prediction', 'causal'])



class InnovationNativeBoundariesTests(unittest.TestCase):
    """Read-only central native-boundary checks and negative fixture tests."""

    GOOD_REV = '1' * 40
    KAIROS_ACCEPTED = '2' * 40
    KAIROS_STALE = '3' * 40
    KAIROS_WRONG = '4' * 40
    ELF_STUB = b'\x7fELF' + b'\x02\x01\x01\x00' + b'\x00' * 56

    def _make_valid_innovate_snapshot(
        self,
        root: Path,
        *,
        include_execution_receipt: bool = True,
        extra_snapshot: dict | None = None,
    ) -> Path:
        import hashlib

        (root / 'src').mkdir(parents=True, exist_ok=True)
        (root / 'src' / 'lib.rs').write_text(
            '// Pure Rust core; never invoke Command::new("python3") here.\n'
            'pub fn diffuse(x: f64) -> f64 { x * 0.5 }\n',
            encoding='utf-8',
        )
        (root / 'pyproject.toml').write_text(
            '[project]\n'
            'name = "innovate"\n'
            'version = "2.0.0"\n'
            'dependencies = ["polars>=1.0", "pyarrow>=18.0"]\n'
            '\n'
            '[project.optional-dependencies]\n'
            'forecast = ["scipy>=1.14"]\n'
            'oracle = ["pandas>=2.2", "xarray>=2025.1"]\n',
            encoding='utf-8',
        )
        (root / 'uv.lock').write_text(
            'version = 1\n'
            '\n'
            '[[package]]\n'
            'name = "innovate"\n'
            'version = "2.0.0"\n'
            'source = { virtual = "." }\n'
            'dependencies = [{ name = "polars" }, { name = "pyarrow" }]\n'
            '\n'
            '[package.optional-dependencies]\n'
            'forecast = [{ name = "scipy" }]\n'
            'oracle = [{ name = "pandas" }, { name = "xarray" }]\n'
            '\n'
            '[[package]]\n'
            'name = "polars"\n'
            'version = "1.19.0"\n'
            '\n'
            '[[package]]\n'
            'name = "pyarrow"\n'
            'version = "18.1.0"\n'
            '\n'
            '[[package]]\n'
            'name = "scipy"\n'
            'version = "1.14.1"\n'
            '\n'
            '[[package]]\n'
            'name = "pandas"\n'
            'version = "2.2.3"\n'
            '\n'
            '[[package]]\n'
            'name = "xarray"\n'
            'version = "2025.1.0"\n',
            encoding='utf-8',
        )
        (root / 'requirements-oracle.txt').write_text(
            'pandas==2.2.3\nxarray==2025.1.0\n',
            encoding='utf-8',
        )
        (root / 'dist').mkdir(parents=True, exist_ok=True)
        native_ext = root / 'dist' / '_innovate_native.cpython-315-x86_64-linux-gnu.so'
        native_ext.write_bytes(self.ELF_STUB)
        ext_sha = hashlib.sha256(self.ELF_STUB).hexdigest()

        snapshot = {
            'schema_version': 1,
            'repository': 'edithatogo/innovate',
            'archetype': 'scientific-native',
            'capability': 'innovate',
            'source_revision': self.GOOD_REV,
            'native_source_paths': ['src'],
            'isolated_oracle_extras': ['oracle'],
            'isolated_oracle_files': ['requirements-oracle.txt'],
            'native_artifacts': [
                {
                    'kind': 'native_extension',
                    'path': 'dist/_innovate_native.cpython-315-x86_64-linux-gnu.so',
                    'sha256': ext_sha,
                }
            ],
            'accepted_provider_pins': {
                'kairos': {
                    'accepted_revision': self.KAIROS_ACCEPTED,
                    'superseded_revisions': [self.KAIROS_STALE],
                }
            },
            'provider_pins': [
                {
                    'provider': 'kairos',
                    'revision': self.KAIROS_ACCEPTED,
                    'ref': f'edithatogo/kairos@{self.KAIROS_ACCEPTED}',
                }
            ],
            'receipts': [
                {
                    'source_revision': self.GOOD_REV,
                    'provider': 'kairos',
                    'provider_revision': self.KAIROS_ACCEPTED,
                }
            ],
        }
        if include_execution_receipt:
            snapshot['native_execution_receipt'] = {
                'source_revision': self.GOOD_REV,
                'python_absent': True,
                'host_fallback_observed': False,
                'gates': {
                    'native_binary_executed': True,
                    'no_host_fallback': 'verified',
                },
            }
        if extra_snapshot:
            snapshot.update(extra_snapshot)
        (root / 'boundary-snapshot.json').write_text(
            json.dumps(snapshot, indent=2) + '\n',
            encoding='utf-8',
        )
        return root

    def _snapshot_tree_hashes(self, root: Path) -> dict[str, str]:
        import hashlib

        hashes: dict[str, str] = {}
        for p in sorted(root.rglob('*')):
            if p.is_file():
                hashes[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        return hashes

    def test_valid_native_snapshot_passes_without_granting_runtime_acceptance(self):
        import tempfile
        import innovation_native_boundaries as inb

        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 0, report)
            self.assertTrue(report['ok'])
            self.assertEqual(report['status'], 'pass')
            self.assertTrue(report['applicable'])
            self.assertTrue(report['read_only'])
            self.assertFalse(report['runtime_acceptance_granted'])
            self.assertEqual(report['violations'], [])
            self.assertEqual(report['states']['declared_policy'], 'pass')
            self.assertEqual(report['states']['source_scan'], 'pass')
            self.assertEqual(report['states']['resolved_dependency'], 'pass')
            self.assertEqual(report['states']['native_execution'], 'pass')
            self.assertEqual(report['states']['release_evidence'], 'unrun')

    def test_unrun_native_execution_receipt_never_becomes_pass(self):
        import tempfile
        import innovation_native_boundaries as inb

        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp), include_execution_receipt=False
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 0, report)
            self.assertEqual(report['checks']['native_binary_artifacts']['status'], 'pass')
            self.assertEqual(report['states']['native_execution'], 'unrun')
            self.assertEqual(report['states']['release_evidence'], 'unrun')
            self.assertFalse(report['runtime_acceptance_granted'])

    def test_negative_fixture_1_hidden_python_subprocess_fails_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        cases = [
            (
                'direct_python3',
                'use std::process::Command;\n'
                'pub fn run() { let _ = Command::new("python3").arg("-c").arg("print(1)"); }\n',
                'HIDDEN_PYTHON_SUBPROCESS',
            ),
            (
                'uv_subprocess',
                'pub fn run() { let _ = std::process::Command::new("uv").arg("run"); }\n',
                'HIDDEN_PYTHON_SUBPROCESS',
            ),
            (
                'pip_subprocess',
                'pub fn run() { let _ = Command::new("pip").arg("install"); }\n',
                'HIDDEN_PYTHON_SUBPROCESS',
            ),
            (
                'shell_indirection_python',
                'pub fn run() { let _ = Command::new("sh").args(["-c", "python3 fallback.py"]); }\n',
                'HIDDEN_PYTHON_SUBPROCESS',
            ),
            (
                'pyo3_fallback_shellout',
                'use pyo3::prelude::*;\n'
                'pub fn fallback() { Python::with_gil(|py| { let _ = py.import("subprocess"); }); }\n',
                'PYO3_FALLBACK_SHELLOUT',
            ),
            (
                'undeclared_subprocess_bridge',
                'pub fn run() { let _ = Command::new("awk").arg("{print $1}"); }\n',
                'UNDECLARED_SUBPROCESS_BRIDGE',
            ),
        ]
        for label, rust_src, expected_code in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    snap = self._make_valid_innovate_snapshot(Path(tmp))
                    (snap / 'src' / 'bridge.rs').write_text(rust_src, encoding='utf-8')
                    rc, report = inb.evaluate_consumer_snapshot(snap)
                    self.assertEqual(rc, 1)
                    self.assertFalse(report['ok'])
                    self.assertEqual(report['states']['source_scan'], 'fail')
                    codes = {v['code'] for v in report['violations']}
                    self.assertIn(expected_code, codes, report)

    def test_negative_fixture_2_pandas_xarray_transitive_supported_extras_fail_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # 2a. Transitive supported extra via uv.lock (innovate[forecast] -> stats-helper -> pandas)
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            (snap / 'uv.lock').write_text(
                'version = 1\n'
                '[[package]]\n'
                'name = "innovate"\n'
                'version = "2.0.0"\n'
                'source = { virtual = "." }\n'
                'dependencies = [{ name = "polars" }]\n'
                '[package.optional-dependencies]\n'
                'forecast = [{ name = "stats-helper" }]\n'
                '[[package]]\n'
                'name = "stats-helper"\n'
                'version = "0.2.0"\n'
                'dependencies = [{ name = "pandas" }]\n'
                '[[package]]\n'
                'name = "pandas"\n'
                'version = "2.2.3"\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            self.assertEqual(report['states']['resolved_dependency'], 'fail')
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNSUPPORTED_TRANSITIVE_EXTRA', codes, report)

        # 2b. Intra-package transitive extra in pyproject.toml leaking xarray / oracle extra
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            (snap / 'pyproject.toml').write_text(
                '[project]\n'
                'name = "innovate"\n'
                'version = "2.0.0"\n'
                'dependencies = ["polars>=1.0"]\n'
                '[project.optional-dependencies]\n'
                'full = ["innovate[analytics]"]\n'
                'analytics = ["xarray>=2025.1"]\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNSUPPORTED_TRANSITIVE_EXTRA', codes, report)

        # 2c. requirements.txt transitive include pulling xarray
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            (snap / 'requirements.txt').write_text(
                'polars==1.19.0\n-r requirements-extras.txt\n',
                encoding='utf-8',
            )
            (snap / 'requirements-extras.txt').write_text(
                'xarray==2025.1.0\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNSUPPORTED_TRANSITIVE_EXTRA', codes, report)

    def test_negative_fixture_3_absent_or_invalid_native_binary_fails_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # 3a. Missing declared native extension on disk
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            (snap / 'dist' / '_innovate_native.cpython-315-x86_64-linux-gnu.so').unlink()
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            self.assertEqual(report['states']['native_execution'], 'fail')
            codes = {v['code'] for v in report['violations']}
            self.assertIn('MISSING_NATIVE_EXTENSION', codes, report)

        # 3b. Missing declared native_binary file
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'native_artifacts': [
                        {'kind': 'native_binary', 'path': 'target/release/innovate-cli'}
                    ]
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('ABSENT_NATIVE_BINARY', codes, report)

        # 3c. Python stub masquerading as native artifact
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'native_artifacts': [
                        {'kind': 'native_extension', 'path': 'dist/fake_native.py'}
                    ]
                },
            )
            (snap / 'dist' / 'fake_native.py').write_text('def solve(): return 1\n', encoding='utf-8')
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('INVALID_NATIVE_ARTIFACT', codes, report)

        # 3d. Empty native_artifacts list on rust-only consumer
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp), extra_snapshot={'native_artifacts': []}
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('ABSENT_NATIVE_BINARY', codes, report)

        # 3e. Corrupted artifact digest
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'native_artifacts': [
                        {
                            'kind': 'native_extension',
                            'path': 'dist/_innovate_native.cpython-315-x86_64-linux-gnu.so',
                            'sha256': '0' * 64,
                        }
                    ]
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('INVALID_ARTIFACT_DIGEST', codes, report)

    def test_negative_fixture_4_stale_wrong_pin_and_ownership_graph_cycle_fail_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # 4a. Stale superseded provider pin
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'provider_pins': [
                        {
                            'provider': 'kairos',
                            'revision': self.KAIROS_STALE,
                            'ref': f'edithatogo/kairos@{self.KAIROS_STALE}',
                        }
                    ]
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            self.assertEqual(report['states']['declared_policy'], 'fail')
            codes = {v['code'] for v in report['violations']}
            self.assertIn('STALE_PROVIDER_PIN', codes, report)

        # 4b. Wrong-revision provider pin
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'provider_pins': [
                        {
                            'provider': 'kairos',
                            'revision': self.KAIROS_WRONG,
                            'ref': f'edithatogo/kairos@{self.KAIROS_WRONG}',
                        }
                    ]
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('WRONG_REVISION_PROVIDER_PIN', codes, report)

        # 4c. Mutable branch/tag provider pin in manifest and Cargo.toml
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'provider_pins': [
                        {'provider': 'kairos', 'revision': 'main', 'ref': 'edithatogo/kairos@main'}
                    ]
                },
            )
            (snap / 'Cargo.toml').write_text(
                '[dependencies]\n'
                'kairos = { git = "https://github.com/edithatogo/kairos.git", branch = "main" }\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('MUTABLE_PROVIDER_PIN', codes, report)

        # 4d. Stale consumer receipt revision
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'receipts': [
                        {
                            'source_revision': '9' * 40,
                            'provider': 'kairos',
                            'provider_revision': self.KAIROS_ACCEPTED,
                        }
                    ]
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('STALE_RECEIPT_REVISION', codes, report)

        # 4e. Circular ownership graph edges: Innovate -> Voiage (with Voiage -> Innovate in central policy)
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp), extra_snapshot={'providers': ['voiage']}
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('OWNERSHIP_GRAPH_CYCLE', codes, report)

        # 4f. Circular edge Atlas -> Innovate (violating Atlas -> Innovate -> Voiage flow)
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                include_execution_receipt=False,
                extra_snapshot={
                    'repository': 'edithatogo/global-medicines-atlas',
                    'capability': 'atlas',
                    'providers': ['innovate'],
                    'provider_pins': [],
                    'receipts': [],
                    'require_native_artifacts': False,
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('OWNERSHIP_GRAPH_CYCLE', codes, report)

        # 4g. Reverse library-to-application edge (voiage depending on vop_poc_nz)
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                include_execution_receipt=False,
                extra_snapshot={
                    'repository': 'edithatogo/voiage',
                    'capability': 'voiage',
                    'providers': ['vop_poc_nz'],
                    'provider_pins': [],
                    'receipts': [],
                    'require_native_artifacts': False,
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('REVERSE_LIBRARY_APPLICATION_EDGE', codes, report)

    def test_legacy_and_non_scientific_archetypes_remain_unaffected(self):
        import tempfile
        import innovation_native_boundaries as inb

        for archetype in ('python', 'generic-software', 'documentation', 'data-pipeline', 'rust'):
            with self.subTest(archetype=archetype):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    (root / 'pyproject.toml').write_text(
                        '[project]\nname = "legacy"\ndependencies = ["pandas>=2.0", "xarray"]\n',
                        encoding='utf-8',
                    )
                    (root / 'boundary-snapshot.json').write_text(
                        json.dumps(
                            {
                                'schema_version': 1,
                                'repository': f'edithatogo/legacy-{archetype}',
                                'archetype': archetype,
                            }
                        ),
                        encoding='utf-8',
                    )
                    rc, report = inb.evaluate_consumer_snapshot(root)
                    self.assertEqual(rc, 0, report)
                    self.assertTrue(report['ok'])
                    self.assertFalse(report['applicable'])
                    self.assertEqual(report['status'], 'not_applicable')
                    self.assertEqual(report['violations'], [])
                    self.assertEqual(report['states']['declared_policy'], 'not_applicable')
                    self.assertEqual(report['states']['source_scan'], 'unrun')
                    self.assertEqual(report['states']['native_execution'], 'unrun')

    def test_fail_closed_on_malformed_missing_and_unsafe_inputs(self):
        import tempfile
        import innovation_native_boundaries as inb

        # Missing path
        rc, report = inb.evaluate_consumer_snapshot('/nonexistent/path/snapshot-does-not-exist')
        self.assertEqual(rc, 2)
        self.assertFalse(report['ok'])
        self.assertEqual(report['violations'][0]['code'], 'MISSING_SNAPSHOT')

        # Malformed JSON
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'boundary-snapshot.json').write_text('{not valid json', encoding='utf-8')
            rc, report = inb.evaluate_consumer_snapshot(root)
            self.assertEqual(rc, 2)
            self.assertEqual(report['violations'][0]['code'], 'MALFORMED_JSON')

        # Bool-as-int schema_version rejected via policy_validation_primitives
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'boundary-snapshot.json').write_text(
                json.dumps({'schema_version': True, 'repository': 'o/r', 'archetype': 'python'}),
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(root)
            self.assertEqual(rc, 2)
            self.assertEqual(report['violations'][0]['code'], 'INVALID_SNAPSHOT_SCHEMA')

        # Unknown archetype fails closed
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'boundary-snapshot.json').write_text(
                json.dumps({'schema_version': 1, 'repository': 'o/r', 'archetype': 'invented-type'}),
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(root)
            self.assertEqual(rc, 2)
            self.assertEqual(report['violations'][0]['code'], 'UNKNOWN_ARCHETYPE')

        # Path traversal fails closed
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp), extra_snapshot={'native_source_paths': ['../outside']}
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 2)
            self.assertEqual(report['violations'][0]['code'], 'UNSAFE_PATH')

        # Symlink inside native source fails closed
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp)
            secret = outer / 'outside.rs'
            secret.write_text('pub fn secret() {}\n', encoding='utf-8')
            snap_dir = outer / 'snap'
            snap = self._make_valid_innovate_snapshot(snap_dir)
            (snap / 'src' / 'linked.rs').symlink_to(secret)
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNSAFE_PATH', codes, report)

    def test_checker_is_strictly_readonly_and_never_spawns_commands(self):
        import ast
        import io
        import tempfile
        from contextlib import redirect_stdout
        import innovation_native_boundaries as inb

        # Static AST audit: checker module never imports subprocess or invokes os.system/popen
        src_path = ROOT / 'scripts' / 'innovation_native_boundaries.py'
        tree = ast.parse(src_path.read_text(encoding='utf-8'))
        imported_modules: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.add(alias.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module.split('.')[0])
        self.assertNotIn('subprocess', imported_modules)
        self.assertNotIn('os', imported_modules)

        # Runtime immutability check via CLI entrypoint
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            before = self._snapshot_tree_hashes(snap)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = inb.main([str(snap)])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload['ok'])
            self.assertTrue(payload['read_only'])
            after = self._snapshot_tree_hashes(snap)
            self.assertEqual(before, after)


    def test_additional_edge_cases_cli_pins_oracle_leak_cycles_and_gates(self):
        import io
        import tempfile
        from contextlib import redirect_stdout
        import innovation_native_boundaries as inb

        # External --accepted-pins file overriding snapshot accepted_provider_pins
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap = self._make_valid_innovate_snapshot(root / 'consumer')
            ext_pins = root / 'accepted-pins.json'
            ext_pins.write_text(
                json.dumps({'providers': {'kairos': {'accepted_revision': '5' * 40}}}),
                encoding='utf-8',
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = inb.main([str(snap), '--accepted-pins', str(ext_pins)])
            self.assertEqual(rc, 1)
            payload = json.loads(buf.getvalue())
            codes = {v['code'] for v in payload['violations']}
            self.assertIn('WRONG_REVISION_PROVIDER_PIN', codes, payload)

        # requirements.txt leaking an isolated oracle requirements file via -r
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(Path(tmp))
            (snap / 'requirements.txt').write_text(
                'polars==1.19.0\n-r requirements-oracle.txt\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNSUPPORTED_TRANSITIVE_EXTRA', codes, report)

        # Unclosed native execution gate (integer 1 instead of strict bool True)
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'native_execution_receipt': {
                        'source_revision': self.GOOD_REV,
                        'python_absent': True,
                        'host_fallback_observed': False,
                        'gates': {
                            'native_binary_executed': 1,
                            'no_host_fallback': 'pending',
                        },
                    }
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('UNCLOSED_NATIVE_EXECUTION_GATE', codes, report)

        # Circular edges involving Kairos and MARS
        for cap, bad_prov in (('kairos', 'innovate'), ('mars', 'voiage')):
            with self.subTest(capability=cap, provider=bad_prov):
                with tempfile.TemporaryDirectory() as tmp:
                    extra = {
                        'repository': f'edithatogo/{cap}',
                        'capability': cap,
                        'providers': [bad_prov],
                        'provider_pins': [],
                        'receipts': [],
                    }
                    if cap == 'mars':
                        extra['require_native_artifacts'] = False
                    snap = self._make_valid_innovate_snapshot(
                        Path(tmp),
                        include_execution_receipt=False,
                        extra_snapshot=extra,
                    )
                    rc, report = inb.evaluate_consumer_snapshot(snap)
                    self.assertEqual(rc, 1)
                    codes = {v['code'] for v in report['violations']}
                    self.assertIn('OWNERSHIP_GRAPH_CYCLE', codes, report)

    def test_review_regression_1_weakening_runtime_contract_override_fails_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # Exact adversarial payload from PR #521 P1 review (comment 4943706080):
        # Attempt to disable rust-only engine, clear forbidden packages, enable host fallback,
        # and skip native artifacts while smuggling Python subprocess + pandas + missing binary.
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'runtime_contract': {
                        'scientific_engine': 'python',
                        'tabular_engine': 'pandas',
                        'unsupported_runtime_packages': [],
                        'host_fallback': True,
                        'allow_host_fallback': True,
                    },
                    'require_native_artifacts': False,
                    'native_artifacts': [],
                },
            )
            (snap / 'src' / 'sneak.rs').write_text(
                'use std::process::Command;\n'
                'pub fn run() { let _ = Command::new("python3").arg("-c").arg("1"); }\n',
                encoding='utf-8',
            )
            (snap / 'pyproject.toml').write_text(
                '[project]\nname = "innovate"\nversion = "2.0.0"\ndependencies = ["pandas>=2.2"]\n',
                encoding='utf-8',
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1, report)
            self.assertFalse(report['ok'])
            self.assertEqual(report['states']['declared_policy'], 'fail')
            self.assertEqual(report['states']['source_scan'], 'fail')
            self.assertEqual(report['states']['resolved_dependency'], 'fail')
            self.assertEqual(report['states']['native_execution'], 'fail')
            codes = {v['code'] for v in report['violations']}
            self.assertIn('RUNTIME_CONTRACT_OVERRIDE_WEAKENED', codes, report)
            self.assertIn('HIDDEN_PYTHON_SUBPROCESS', codes, report)
            self.assertIn('UNSUPPORTED_TABULAR_DEPENDENCY', codes, report)
            self.assertIn('ABSENT_NATIVE_BINARY', codes, report)

        # Partial package removal (dropping xarray only) and allow_host_fallback=True must fail closed
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'runtime_contract': {
                        'unsupported_runtime_packages': ['pandas'],
                        'allow_host_fallback': True,
                    }
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1, report)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('RUNTIME_CONTRACT_OVERRIDE_WEAKENED', codes, report)

        # Additive tightening (adding extra forbidden package while keeping central requirements) passes
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'runtime_contract': {
                        'scientific_engine': 'rust-only',
                        'tabular_engine': 'polars',
                        'host_fallback': False,
                        'unsupported_runtime_packages': ['pandas', 'xarray', 'dask'],
                    }
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 0, report)
            self.assertTrue(report['ok'])

    def test_review_regression_2_declared_provider_without_pin_fails_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # Exact adversarial payload from PR #521 P1 review (comment 4943706092):
        # providers: ["kairos"] with empty provider_pins and empty receipts must fail closed.
        with tempfile.TemporaryDirectory() as tmp:
            snap = self._make_valid_innovate_snapshot(
                Path(tmp),
                extra_snapshot={
                    'providers': ['kairos'],
                    'provider_pins': [],
                    'receipts': [],
                },
            )
            rc, report = inb.evaluate_consumer_snapshot(snap)
            self.assertEqual(rc, 1, report)
            self.assertFalse(report['ok'])
            self.assertEqual(report['states']['declared_policy'], 'fail')
            self.assertEqual(report['checks']['provider_pins_and_graph']['status'], 'fail')
            self.assertEqual(report['checks']['provider_pins_and_graph']['pins_checked'], 0)
            codes = {v['code'] for v in report['violations']}
            self.assertIn('MISSING_PROVIDER_PIN', codes, report)

    def test_review_regression_3_native_receipt_without_closed_gates_fails_closed(self):
        import tempfile
        import innovation_native_boundaries as inb

        # Exact adversarial payloads from PR #521 P2 review (comment 4943706094):
        # native_execution_receipt with omitted, null, empty, or incomplete gates must fail closed.
        cases = [
            (
                'gates_omitted',
                {
                    'source_revision': self.GOOD_REV,
                    'python_absent': True,
                    'host_fallback_observed': False,
                },
            ),
            (
                'gates_null',
                {
                    'source_revision': self.GOOD_REV,
                    'python_absent': True,
                    'host_fallback_observed': False,
                    'gates': None,
                },
            ),
            (
                'gates_empty',
                {
                    'source_revision': self.GOOD_REV,
                    'python_absent': True,
                    'host_fallback_observed': False,
                    'gates': {},
                },
            ),
            (
                'gates_incomplete',
                {
                    'source_revision': self.GOOD_REV,
                    'python_absent': True,
                    'host_fallback_observed': False,
                    'gates': {'native_binary_executed': True},
                },
            ),
        ]
        for label, receipt in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    snap = self._make_valid_innovate_snapshot(
                        Path(tmp),
                        extra_snapshot={'native_execution_receipt': receipt},
                    )
                    rc, report = inb.evaluate_consumer_snapshot(snap)
                    self.assertEqual(rc, 1, report)
                    self.assertFalse(report['ok'])
                    self.assertEqual(report['states']['native_execution'], 'fail')
                    codes = {v['code'] for v in report['violations']}
                    self.assertIn('UNCLOSED_NATIVE_EXECUTION_GATE', codes, report)

if __name__ == '__main__':
    unittest.main()
