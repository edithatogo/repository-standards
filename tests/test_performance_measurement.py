"""Failure-oriented checks and one bounded native synthetic CLI exercise."""

import base64
import copy
import hashlib
import json
import os
import sys
import unittest
from unittest.mock import patch

import performance_measurement as measurement
from bounded_process import ProcessError, ProcessTimeout

OUTPUT = b'performance-synthetic-v1\n'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def plan(block='block-1', attempt='attempt-1', first='baseline'):
    command = [sys.executable, '-I', '-S', '-B', '-c',
               'import sys;sys.stdout.buffer.write(b"performance-synthetic-v1\\n")']
    arm = {'source_revision': 'a' * 40, 'runtime_closure_sha256': digest(b'runtime'),
           'argv': command, 'env': {}, 'cwd': os.path.abspath(os.getcwd())}
    return {'schema_version': 1, 'run_id': 'sha256:' + digest(b'definition'),
            'attempt_id': attempt, 'block_id': digest(block.encode()),
            'context_sha256': digest(b'context'), 'workload_sha256': digest(b'workload'),
            'protocol_sha256': digest(b'protocol'), 'expected_stdout_sha256': digest(OUTPUT),
            'repetitions': 3, 'warmups': 1, 'timeout_seconds': 1, 'output_limit_bytes': 64,
            'max_spread_basis_points': 2000, 'first_arm': first,
            'arms': {'baseline': arm, 'candidate': copy.deepcopy(arm)}}


def synthetic(spec, *, baseline=100, candidate=110, outputs=None):
    schedule = measurement._schedule(spec)
    ticks = []
    moment = 1000
    for arm, _iteration in schedule:
        elapsed = baseline if arm == 'baseline' else candidate
        ticks.extend((moment, moment + elapsed))
        moment += elapsed + 1000
    returned = outputs if outputs is not None else [OUTPUT] * len(schedule)
    with patch.object(measurement, '_python_instrumentation_active', return_value=False), patch.object(
            measurement, 'run_bounded', side_effect=returned), patch.object(
            measurement.time, 'perf_counter_ns', side_effect=ticks), patch.object(measurement.os, 'name', 'posix'):
        return measurement.measure_block(spec)


class MeasurementTests(unittest.TestCase):
    def test_raw_schedule_bindings_and_artifact_retention(self):
        spec = plan()
        receipt = synthetic(spec)
        rows = receipt['observations']
        self.assertEqual([(row['arm'], row['iteration']) for row in rows], [
            ('baseline', -1), ('candidate', -1), ('candidate', 0), ('baseline', 0),
            ('baseline', 1), ('candidate', 1), ('candidate', 2), ('baseline', 2)])
        self.assertEqual(len({row['observation_id'] for row in rows}), 8)
        self.assertEqual(base64.b64decode(receipt['stdout_artifacts'][digest(OUTPUT)]), OUTPUT)
        self.assertIsNone(receipt['peak_rss_bytes'])
        self.assertIsNone(receipt['cpu_ns'])
        self.assertEqual(receipt['memory_scope'], 'not_measured')
        self.assertFalse(receipt['provenance_verified'])
        self.assertNotIn('argv', json.dumps(receipt))
        summary = measurement.summarize_block(spec, receipt)
        self.assertEqual(summary['pair']['baseline_ns'], 100)
        self.assertEqual(summary['pair']['candidate_ns'], 110)
        self.assertTrue(summary['pair']['stable'])
        self.assertTrue(summary['pair']['oracle_match'])
        self.assertFalse(summary['acceptance_authorized'])

    def test_each_observation_uses_explicit_argv_environment_and_budget(self):
        spec = plan()
        with patch.object(measurement.os, 'name', 'posix'), patch.object(
                measurement, 'run_bounded', return_value=OUTPUT) as run:
            receipt = measurement.measure_block(spec)
        self.assertEqual(run.call_count, 8)
        for call in run.call_args_list:
            self.assertEqual(call.args, (spec['arms']['baseline']['argv'],))
            self.assertEqual(call.kwargs, {'env': {}, 'cwd': spec['arms']['baseline']['cwd'],
                                          'limit': 64, 'timeout': 1})
        self.assertEqual(len(receipt['observations']), 8)

    def test_detected_collector_instrumentation_cannot_supply_usable_timings(self):
        spec = plan()
        receipt = synthetic(spec)
        receipt['collector_instrumentation_detected'] = True
        summary = measurement.summarize_block(spec, receipt)
        self.assertFalse(summary['pair']['stable'])
        self.assertTrue(summary['pair']['oracle_match'])
        self.assertEqual(summary['rejection_reasons'], ['collector_instrumented'])
        with patch.object(measurement.sys, 'gettrace', return_value=object()):
            self.assertTrue(measurement._python_instrumentation_active())

    def test_transport_failures_are_retained_without_fabricated_exit(self):
        spec = plan()
        outputs = [OUTPUT, ProcessTimeout('process_timeout'), OUTPUT,
                   ProcessError('process_unavailable'), OUTPUT, OUTPUT, OUTPUT, OUTPUT]
        receipt = synthetic(spec, outputs=outputs)
        self.assertEqual(len(receipt['observations']), 8)
        failures = [row for row in receipt['observations'] if row['status'].endswith('_unknown')]
        self.assertEqual([row['status'] for row in failures], ['timeout_unknown', 'transport_unknown'])
        for row in failures:
            self.assertIsNone(row['returncode'])
            self.assertIsNone(row['stdout_sha256'])
        summary = measurement.summarize_block(spec, receipt)
        self.assertIsNone(summary['pair'])
        self.assertEqual(summary['rejection_reasons'], ['incomplete_execution'])

    def test_wrong_output_and_empty_success_never_become_usable_pairs(self):
        for wrong in (b'wrong result\n', b''):
            with self.subTest(wrong=wrong):
                spec = plan()
                receipt = synthetic(spec, outputs=[wrong] + [OUTPUT] * 7)
                self.assertEqual(receipt['observations'][0]['status'], 'output_mismatch')
                self.assertEqual(receipt['observations'][0]['returncode'], 0)
                self.assertEqual(base64.b64decode(receipt['stdout_artifacts'][digest(wrong)]), wrong)
                summary = measurement.summarize_block(spec, receipt)
                self.assertFalse(summary['pair']['oracle_match'])
                self.assertEqual(summary['rejection_reasons'], ['stdout_oracle_mismatch'])

    def test_high_variance_and_warmup_exclusion(self):
        spec = plan()
        receipt = synthetic(spec)
        for row in receipt['observations']:
            if row['iteration'] == -1:
                row['wall_ns'] = 999999
        self.assertTrue(measurement.summarize_block(spec, receipt)['pair']['stable'])
        receipt['observations'][4]['wall_ns'] = 1000
        summary = measurement.summarize_block(spec, receipt)
        self.assertFalse(summary['pair']['stable'])
        self.assertEqual(summary['pair']['baseline_ns'], 100)
        self.assertIn('within_block_spread', summary['rejection_reasons'])

    def test_duplicate_truncated_reordered_and_extra_observations_rejected(self):
        spec = plan()
        original = synthetic(spec)
        variants = []
        duplicate = copy.deepcopy(original)
        duplicate['observations'][1] = copy.deepcopy(duplicate['observations'][0])
        variants.append(duplicate)
        truncated = copy.deepcopy(original)
        truncated['observations'].pop()
        variants.append(truncated)
        extra = copy.deepcopy(original)
        extra['observations'].append(copy.deepcopy(extra['observations'][0]))
        variants.append(extra)
        reordered = copy.deepcopy(original)
        reordered['observations'].reverse()
        variants.append(reordered)
        for receipt in variants:
            with self.assertRaises(ValueError):
                measurement.summarize_block(spec, receipt)

    def test_stale_identity_and_tampered_command_bindings_rejected(self):
        spec = plan()
        receipt = synthetic(spec)
        for field, replacement in (
                ('attempt_id', 'new-attempt'), ('block_id', digest(b'other-block')),
                ('workload_sha256', digest(b'other-workload')), ('protocol_sha256', digest(b'other-protocol'))):
            changed = copy.deepcopy(spec)
            changed[field] = replacement
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'binding_mismatch'):
                measurement.summarize_block(changed, receipt)
        changed = copy.deepcopy(spec)
        changed['arms']['candidate']['argv'].append('--changed')
        with self.assertRaisesRegex(ValueError, 'binding_mismatch'):
            measurement.summarize_block(changed, receipt)

    def test_tampered_artifacts_status_and_raw_values_rejected(self):
        spec = plan()
        original = synthetic(spec)
        for field, value in (
                ('wall_ns', 0), ('wall_ns', True), ('wall_ns', float('nan')),
                ('returncode', False), ('stdout_bytes', 999), ('status', 'timeout_unknown'),
                ('stdout_sha256', digest(b'missing')), ('iteration', True)):
            receipt = copy.deepcopy(original)
            receipt['observations'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                measurement.summarize_block(spec, receipt)
        for encoded in ('not base64!', base64.b64encode(b'tampered').decode(),
                        base64.b64encode(b'x' * 65).decode()):
            receipt = copy.deepcopy(original)
            receipt['stdout_artifacts'][digest(OUTPUT)] = encoded
            with self.subTest(encoded=encoded), self.assertRaises(ValueError):
                measurement.summarize_block(spec, receipt)
        receipt = copy.deepcopy(original)
        receipt['stdout_artifacts'][digest(b'extra')] = base64.b64encode(b'extra').decode()
        with self.assertRaisesRegex(ValueError, 'unreferenced'):
            measurement.summarize_block(spec, receipt)

    def test_unsupported_platform_fails_before_execution(self):
        with patch.object(measurement.os, 'name', 'nt'), patch.object(measurement, 'run_bounded') as run:
            with self.assertRaisesRegex(ValueError, 'unsupported_measurement_platform'):
                measurement.measure_block(plan())
            run.assert_not_called()

    def test_configuration_fails_before_execution(self):
        original = plan()
        variants = []
        for field, value in (
                ('repetitions', 2), ('repetitions', 16), ('warmups', -1),
                ('timeout_seconds', float('inf')), ('output_limit_bytes', 65537),
                ('max_spread_basis_points', True), ('expected_stdout_sha256', digest(b'')),
                ('workload_sha256', '0' * 64), ('attempt_id', 'bad\nidentifier')):
            spec = copy.deepcopy(original)
            spec[field] = value
            variants.append(spec)
        spec = copy.deepcopy(original)
        spec.update(repetitions=15, warmups=2, timeout_seconds=5)
        variants.append(spec)
        for field, value in (('argv', ['python', '-c', 'print(1)']), ('cwd', '.'),
                             ('env', {'BAD=KEY': 'value'}), ('env', {'X': '\0'})):
            spec = copy.deepcopy(original)
            spec['arms']['baseline'][field] = value
            variants.append(spec)
        with patch.object(measurement, 'run_bounded') as run:
            for spec in variants:
                with self.assertRaises(ValueError):
                    measurement.measure_block(spec)
            run.assert_not_called()


class PairedAdapterTests(unittest.TestCase):
    def blocks(self, *, failed=False):
        blocks = []
        for number in range(6):
            spec = plan(f'block-{number}', f'attempt-{number}',
                        'baseline' if number % 2 == 0 else 'candidate')
            outputs = [ProcessError('process_unavailable')] + [OUTPUT] * 7 if failed and number == 0 else None
            blocks.append((spec, synthetic(spec, baseline=100, candidate=200, outputs=outputs)))
        return blocks

    def evaluate(self, blocks, expected=6):
        return measurement.evaluate_blocks(blocks, context_sha256=plan()['context_sha256'],
                                           budget_basis_points=500, expected_pairs=expected)

    def test_one_runner_block_with_repetitions_stays_one_pair(self):
        result = self.evaluate(self.blocks()[:1])
        self.assertEqual(result['classification'], 'inconclusive')
        self.assertEqual(result['observed_pairs'], 1)
        self.assertEqual(result['attempted_blocks'], 1)

    def test_synthetic_regression_reuses_advisory_engine(self):
        blocks = self.blocks()
        # These mock blocks test reduction only; they are not actual runner evidence.
        result = self.evaluate(blocks)
        self.assertEqual(result['classification'], 'regression_signal')
        self.assertEqual(result['observed_pairs'], 6)
        self.assertFalse(result['acceptance_authorized'])
        self.assertFalse(result['provenance_verified'])
        self.assertTrue(all(not summary['independent_blocks_verified']
                            for summary in result['block_summaries']))

    def test_failed_blocks_are_not_replaced_or_removed_from_expected_cohort(self):
        result = self.evaluate(self.blocks(failed=True))
        self.assertEqual(result['classification'], 'inconclusive')
        self.assertEqual(result['expected_pairs'], 6)
        self.assertEqual(result['attempted_blocks'], 6)
        self.assertEqual(result['observed_pairs'], 5)
        self.assertIsNone(result['block_summaries'][0]['pair'])

    def test_shared_run_id_allowed_duplicate_runner_block_rejected(self):
        blocks = self.blocks()
        self.assertEqual(len({spec['run_id'] for spec, _receipt in blocks}), 1)
        self.evaluate(blocks)
        other_attempt = copy.deepcopy(blocks[0][0])
        other_attempt['attempt_id'] = 'another-attempt'
        with self.assertRaisesRegex(ValueError, 'duplicate_runner_block'):
            self.evaluate([blocks[0], (other_attempt, synthetic(other_attempt))])

    def test_changed_context_sources_or_comparison_definition_rejected(self):
        first = self.blocks()[0]
        for field, value in (('context_sha256', digest(b'other-context')),
                             ('workload_sha256', digest(b'other-workload')),
                             ('max_spread_basis_points', 999)):
            changed = plan('different-block', 'different-attempt')
            changed[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'incomparable'):
                self.evaluate([first, (changed, synthetic(changed))])
        changed = plan('different-block', 'different-attempt')
        changed['arms']['candidate']['source_revision'] = 'b' * 40
        with self.assertRaisesRegex(ValueError, 'incomparable'):
            self.evaluate([first, (changed, synthetic(changed))])
        with self.assertRaises(ValueError):
            self.evaluate(self.blocks(), expected=5)


@unittest.skipUnless(os.name == 'posix', 'existing bounded transport requires POSIX pipes')
class NativeSyntheticExercise(unittest.TestCase):
    def test_fixed_python_probe_produces_raw_receipt_without_speed_claim(self):
        spec = plan('native-synthetic-only', 'native-fixture-attempt')
        receipt = measurement.measure_block(spec)
        summary = measurement.summarize_block(spec, receipt)
        self.assertEqual(len(receipt['observations']), 8)
        self.assertTrue(all(row['status'] == 'completed' and row['wall_ns'] > 0
                            for row in receipt['observations']))
        self.assertTrue(summary['pair']['oracle_match'])
        self.assertEqual(receipt['stdout_artifacts'],
                         {digest(OUTPUT): base64.b64encode(OUTPUT).decode('ascii')})
        result = measurement.evaluate_blocks(
            [(spec, receipt)], context_sha256=spec['context_sha256'],
            budget_basis_points=500, expected_pairs=6)
        self.assertEqual(result['classification'], 'inconclusive')
        self.assertEqual(result['observed_pairs'], 1)
        self.assertFalse(result['provenance_verified'])
        self.assertIsNone(receipt['peak_rss_bytes'])


class PE02HelpersTests(unittest.TestCase):
    WORKLOAD = digest(b'pe02-workload')
    REVISION = 'c' * 40

    def _pyperf_payload(self, *, top_meta=None, bench_meta=None, runs=None, unit='second'):
        meta_top = {
            'workload_sha256': self.WORKLOAD,
            'source_revision': self.REVISION,
            'instrumentation': 'none_declared',
            'profiler': 'none',
            'tracing': False,
        }
        if top_meta is not None:
            meta_top = top_meta
        meta_bench = {'name': 'kernel_solve', 'unit': unit, 'loops': 10}
        if bench_meta is not None:
            meta_bench = bench_meta
        run_list = runs if runs is not None else [
            {'values': [0.002, 0.0021, 0.0019], 'warmups': [[1, 0.01]]},
            {'values': [0.0022, 0.002, 0.00205], 'warmups': [[1, 0.009]]},
        ]
        return {
            'version': '1.0',
            'metadata': meta_top,
            'benchmarks': [{'metadata': meta_bench, 'runs': run_list}],
        }

    def _valid_env(self, **overrides):
        env = {
            'cpu_model': 'AMD EPYC 7763',
            'architecture': 'x86_64',
            'os': 'Ubuntu 24.04',
            'python_version': '3.15.1',
            'thread_count': 2,
            'allocator': 'pymalloc',
        }
        env.update(overrides)
        return env

    def _valid_stages(self):
        return {
            'setup': {'duration_ms': 1.5, 'items_processed': 10},
            'parse': {'duration_us': 250, 'empty_success': False},
            'compute': {'duration_seconds': 0.002, 'work_units': 100, 'status': 'completed'},
            'export': {'duration_ns': 50000, 'zero_work': False, 'skipped': False},
        }

    def test_parse_pyperf_groups_repeated_iterations_into_one_block(self):
        payload = self._pyperf_payload()
        for variant in (payload, json.dumps(payload), json.dumps(payload).encode('utf-8')):
            with self.subTest(kind=type(variant).__name__):
                parsed = measurement.parse_pyperf_benchmark(
                    variant,
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=self.REVISION,
                )
                self.assertEqual(parsed['block_count'], 1)
                self.assertEqual(parsed['independent_pairs_emitted'], 0)
                self.assertTrue(parsed['block_grouped'])
                self.assertEqual(parsed['total_runs'], 2)
                self.assertEqual(parsed['total_iterations'], 6)
                self.assertNotIn('instrumentation_clean', parsed)
                self.assertEqual(parsed['instrumentation'], 'none_declared')
                self.assertTrue(parsed['metadata_markers_clean'])
                self.assertFalse(parsed['provenance_verified'])
                self.assertFalse(parsed['independent_blocks_verified'])
                self.assertFalse(parsed['acceptance_authorized'])
                bench = parsed['benchmarks'][0]
                self.assertEqual(bench['warmup_count'], 2)
                self.assertEqual(bench['iteration_count'], 6)
                self.assertEqual(bench['values_ns'], [2_000_000, 2_100_000, 1_900_000, 2_200_000, 2_000_000, 2_050_000])
                self.assertEqual(bench['median_ns'], 2_025_000)

    def test_parse_pyperf_supports_units_default_second_and_sha256_revision(self):
        rev64 = 'd' * 64
        cases = [
            ('ms', [1.5], 1_500_000),
            ('us', [25], 25_000),
            ('ns', [750], 750),
            ('second', [0.0005], 500_000),
        ]
        for unit, vals, expected_ns in cases:
            with self.subTest(unit=unit):
                payload = self._pyperf_payload(
                    top_meta={},
                    bench_meta={
                        'name': 'unit_bench',
                        'unit': unit,
                        'workload_sha256': self.WORKLOAD,
                        'source_revision': rev64,
                    },
                    runs=[{'values': vals}],
                )
                parsed = measurement.parse_pyperf_benchmark(
                    payload,
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=rev64,
                )
                self.assertEqual(parsed['benchmarks'][0]['values_ns'], [expected_ns])

        default_unit = self._pyperf_payload(
            bench_meta={'name': 'default_unit'}
        )
        parsed = measurement.parse_pyperf_benchmark(
            default_unit,
            expected_workload_sha256=self.WORKLOAD,
            expected_source_revision=self.REVISION,
        )
        self.assertEqual(parsed['benchmarks'][0]['unit'], 'second')

    def test_parse_pyperf_single_benchmark_name_fallback_and_calibration_and_median(self):
        suite_named = self._pyperf_payload(
            top_meta={
                'workload_sha256': self.WORKLOAD,
                'source_revision': self.REVISION,
                'name': 'coverage_report',
            },
            bench_meta={'unit': 'ns'},
            runs=[
                {'warmups': [[1, 100], [2, 95]]},
                {'values': [1, 2], 'warmups': [[1, 90]]},
            ],
        )
        parsed = measurement.parse_pyperf_benchmark(
            suite_named,
            expected_workload_sha256=self.WORKLOAD,
            expected_source_revision=self.REVISION,
        )
        self.assertEqual(parsed['total_runs'], 1)
        self.assertEqual(parsed['total_iterations'], 2)
        bench = parsed['benchmarks'][0]
        self.assertEqual(bench['name'], 'coverage_report')
        self.assertEqual(bench['warmup_count'], 3)
        self.assertEqual(bench['median_ns'], 1.5)

        entry_named = self._pyperf_payload(
            bench_meta={'unit': 'ns'},
            runs=[{'values': [10, 20, 30, 40]}],
        )
        entry_named['benchmarks'][0]['name'] = 'py_spy_parser'
        parsed_entry = measurement.parse_pyperf_benchmark(
            entry_named,
            expected_workload_sha256=self.WORKLOAD,
            expected_source_revision=self.REVISION,
        )
        self.assertEqual(parsed_entry['benchmarks'][0]['name'], 'py_spy_parser')
        self.assertEqual(parsed_entry['benchmarks'][0]['median_ns'], 25)

        multi_missing_name = copy.deepcopy(suite_named)
        multi_missing_name['benchmarks'].append(copy.deepcopy(suite_named['benchmarks'][0]))
        with self.assertRaisesRegex(ValueError, 'invalid_or_duplicate_pyperf_benchmark'):
            measurement.parse_pyperf_benchmark(
                multi_missing_name,
                expected_workload_sha256=self.WORKLOAD,
                expected_source_revision=self.REVISION,
            )

        for empty_runs in (
            [{'warmups': [[1, 0.01]]}],
            [{'warmups': [[1, 0.01]]}, {'warmups': [[2, 0.009]]}],
            [{}],
            [{'warmups': [[1, 0.01]]}, {'values': []}],
        ):
            with self.subTest(empty_runs=empty_runs), self.assertRaisesRegex(
                ValueError, 'empty_or_zero_iteration_benchmark'
            ):
                measurement.parse_pyperf_benchmark(
                    self._pyperf_payload(runs=empty_runs),
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=self.REVISION,
                )

        with self.assertRaisesRegex(ValueError, 'invalid_pyperf_warmups'):
            measurement.parse_pyperf_benchmark(
                self._pyperf_payload(runs=[{'warmups': [[0, 0.01]]}, {'values': [0.001]}]),
                expected_workload_sha256=self.WORKLOAD,
                expected_source_revision=self.REVISION,
            )

    def test_parse_pyperf_rejects_malformed_empty_nonfinite_bool_and_negative(self):
        bad_payloads = [
            '',
            b'',
            b'\xff\xfe',
            '\ud800',
            '{not json',
            '[]',
            '{"metadata": {}, "metadata": {}, "benchmarks": []}',
            '{"metadata": {}, "benchmarks": [{"metadata": {"name": "a"}, "runs": [{"values": [NaN]}]}]}',
            '{"metadata": {}, "benchmarks": [{"metadata": {"name": "a"}, "runs": [{"values": [Infinity]}]}]}',
            '{"metadata": {}, "benchmarks": [{"metadata": {"name": "a"}, "runs": [{"values": [1e500]}]}]}',
            '[' * 2000 + ']' * 2000,
            None,
            123,
            {'metadata': {'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION}, 'benchmarks': []},
            self._pyperf_payload(runs=[]),
            self._pyperf_payload(runs=[{'values': []}]),
            self._pyperf_payload(runs=[{'values': [True]}]),
            self._pyperf_payload(runs=[{'values': [False]}]),
            self._pyperf_payload(runs=[{'values': [float('nan')]}]),
            self._pyperf_payload(runs=[{'values': [float('inf')]}]),
            self._pyperf_payload(runs=[{'values': [float('-inf')]}]),
            self._pyperf_payload(runs=[{'values': [10**5000]}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'warmups': [[1, 10**5000]]}]),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'huge': 10**5000}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'loops': 0}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'inner_loops': True}),
            self._pyperf_payload(runs=[{'values': [-0.001]}]),
            self._pyperf_payload(runs=[{'values': [0.0]}]),
            self._pyperf_payload(runs=[{'values': [1e-12]}]),
            self._pyperf_payload(runs=[{'values': [1e9]}]),
            self._pyperf_payload(runs=[{'values': ['0.001']}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'loops': 0}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'loops': True}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'inner_loops': 0}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'inner_loops': False}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'warmups': [[0, 0.001]]}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'warmups': [[1, -0.001]]}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'warmups': [[True, 0.001]]}]),
            self._pyperf_payload(unit='bytes'),
            self._pyperf_payload(unit=None),
            self._pyperf_payload(bench_meta={'name': 'dup', 'loops': 0}),
            self._pyperf_payload(bench_meta={'name': ''}),
        ]
        dup = self._pyperf_payload()
        dup['benchmarks'].append(copy.deepcopy(dup['benchmarks'][0]))
        bad_payloads.append(dup)
        for index, bad in enumerate(bad_payloads):
            with self.subTest(case=index), self.assertRaises(ValueError):
                measurement.parse_pyperf_benchmark(
                    bad,
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=self.REVISION,
                )

        with self.assertRaisesRegex(ValueError, 'nonfinite_json_constant'):
            measurement.parse_pyperf_benchmark(
                '{"metadata": {}, "benchmarks": [{"metadata": {"name": "a"}, "runs": [{"values": [1e500]}]}]}',
                expected_workload_sha256=self.WORKLOAD,
                expected_source_revision=self.REVISION,
            )

    def test_parse_pyperf_rejects_profiling_contamination_markers(self):
        contaminated = [
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'profiler': 'py-spy'}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'tracing': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'coverage': '7.6'}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'scalene': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'cprofile': 'on'}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'py_spy': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'py-spy': '1'}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'memray': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'tracemalloc': 1}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'yappi': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'pyinstrument': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'viztracer': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'sys_monitoring': True}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'PYTHONPROFILEIMPORTTIME': '1'}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'args': ['-m', 'cProfile', 'bench.py']}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': self.REVISION, 'env': {'PYTHONPROFILEIMPORTTIME': '1'}}),
            self._pyperf_payload(bench_meta={'name': 'x', 'description': 'captured under scalene'}),
            self._pyperf_payload(runs=[{'values': [0.001], 'metadata': {'note': 'with tracing enabled'}}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'profiler': 'memray'}]),
        ]
        top_level_dirty = self._pyperf_payload()
        top_level_dirty['viztracer'] = True
        contaminated.append(top_level_dirty)
        entry_dirty = self._pyperf_payload()
        entry_dirty['benchmarks'][0]['tracemalloc'] = True
        contaminated.append(entry_dirty)
        for payload in contaminated:
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'profiling_contamination_detected'):
                measurement.parse_pyperf_benchmark(
                    payload,
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=self.REVISION,
                )

    def test_parse_pyperf_rejects_missing_or_mismatched_bindings(self):
        matching_run_meta = self._pyperf_payload(
            runs=[{
                'values': [0.001],
                'metadata': {
                    'workload_sha256': self.WORKLOAD,
                    'source_revision': self.REVISION,
                },
            }]
        )
        self.assertEqual(
            measurement.parse_pyperf_benchmark(
                matching_run_meta,
                expected_workload_sha256=self.WORKLOAD,
                expected_source_revision=self.REVISION,
            )['total_iterations'],
            1,
        )

        cases = [
            self._pyperf_payload(top_meta={'source_revision': self.REVISION}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD}),
            self._pyperf_payload(top_meta={'workload_sha256': digest(b'other'), 'source_revision': self.REVISION}),
            self._pyperf_payload(top_meta={'workload_sha256': self.WORKLOAD, 'source_revision': 'e' * 40}),
            self._pyperf_payload(bench_meta={'name': 'x', 'workload_sha256': digest(b'conflict')}),
            self._pyperf_payload(bench_meta={'name': 'x', 'source_revision': 'f' * 40}),
            self._pyperf_payload(runs=[{'values': [0.001], 'metadata': {'workload_sha256': digest(b'run-conflict')}}]),
            self._pyperf_payload(runs=[{'values': [0.001], 'metadata': {'source_revision': 'f' * 40}}]),
            self._pyperf_payload(runs=[{'warmups': [[1, 0.01]], 'metadata': {'source_revision': 'f' * 40}}, {'values': [0.001]}]),
        ]
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'pyperf_binding_mismatch'):
                measurement.parse_pyperf_benchmark(
                    payload,
                    expected_workload_sha256=self.WORKLOAD,
                    expected_source_revision=self.REVISION,
                )
        with self.assertRaisesRegex(ValueError, 'invalid_expected_binding'):
            measurement.parse_pyperf_benchmark(
                self._pyperf_payload(),
                expected_workload_sha256='0' * 64,
                expected_source_revision=self.REVISION,
            )

    def test_validate_stage_coverage_positive_and_negative_cases(self):
        class SubStr(str):
            pass

        res = measurement.validate_stage_coverage(
            measurement.DEFAULT_REQUIRED_STAGES, self._valid_stages()
        )
        self.assertTrue(res['valid'])
        self.assertEqual(res['missing_stages'], [])
        self.assertEqual(res['unknown_stages'], [])
        self.assertEqual(res['total_duration_ns'], 3_800_000)
        self.assertFalse(res['provenance_verified'])
        self.assertFalse(res['acceptance_authorized'])

        plain = measurement.validate_stage_coverage(
            ('init', 'solve'), {'init': 0.0, 'solve': 12}
        )
        self.assertTrue(plain['valid'])
        self.assertIsNone(plain['stage_durations_ns'])
        self.assertIsNone(plain['total_duration_ns'])

        bad_cases = [
            ((), self._valid_stages(), 'invalid_declared_stages'),
            (('setup', 'setup'), {'setup': 1}, 'invalid_declared_stages'),
            (measurement.DEFAULT_REQUIRED_STAGES, {'setup': 1, 'parse': 1, 'compute': 1}, 'missing_required_stages'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'extra': 1}, 'unknown_observed_stages'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': -1}, 'negative_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': True}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': float('nan')}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': float('inf')}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': 10**5000}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 10**5000}}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'duration_ns': 2}}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'empty_success': True}}, 'empty_success_stage'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'zero_work': True}}, 'zero_work_stage'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'work_units': 0}}, 'zero_work_stage'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'rows_processed': True}}, 'zero_work_stage'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'skipped': True}}, 'skipped_stage'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'status': 'skipped'}}, 'incomplete_stage_status'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_ms': 1, 'status': SubStr('completed')}}, 'incomplete_stage_status'),
            (measurement.DEFAULT_REQUIRED_STAGES, {**self._valid_stages(), 'setup': {'duration_seconds': 1e9}}, 'invalid_stage_duration'),
            (measurement.DEFAULT_REQUIRED_STAGES, ['not-a-mapping'], 'invalid_observed_stages'),
        ]
        for declared, observed, expected_reason in bad_cases:
            with self.subTest(expected=expected_reason), self.assertRaisesRegex(ValueError, expected_reason):
                measurement.validate_stage_coverage(declared, observed)

    def test_assert_comparable_environment_blocks_mismatches_and_placeholders(self):
        base = self._valid_env(blas='openblas')
        cand = self._valid_env(blas='openblas')
        result = measurement.assert_comparable_environment(base, cand)
        self.assertTrue(result['comparable'])
        self.assertTrue(result['cross_architecture_pooling_blocked'])
        self.assertFalse(result['provenance_verified'])
        self.assertFalse(result['acceptance_authorized'])
        self.assertEqual(result['environment_sha256'], measurement.assert_comparable_environment(cand, base)['environment_sha256'])

        mismatches = [
            ('cpu_model', 'Intel Xeon Platinum 8370C'),
            ('architecture', 'aarch64'),
            ('os', 'Darwin 24.0'),
            ('python_version', '3.15.2'),
            ('thread_count', 4),
            ('allocator', 'mimalloc'),
            ('blas', 'mkl'),
        ]
        for field, value in mismatches:
            with self.subTest(mismatch=field), self.assertRaisesRegex(ValueError, f'incomparable_environment:{field}'):
                measurement.assert_comparable_environment(base, self._valid_env(**{**cand, field: value}))

        with self.assertRaisesRegex(ValueError, 'incomparable_environment:cpu_features'):
            measurement.assert_comparable_environment(base, self._valid_env(**cand, cpu_features='avx512'))

        for missing in measurement.COMPARABLE_ENV_FIELDS:
            incomplete = dict(base)
            incomplete.pop(missing)
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, f'missing_environment_field:{missing}'):
                measurement.assert_comparable_environment(incomplete, cand)

        for bad_env in (
            self._valid_env(cpu_model='unknown'),
            self._valid_env(architecture='N/A'),
            self._valid_env(thread_count=True),
            self._valid_env(thread_count=0),
            self._valid_env(os=' Ubuntu 24.04'),
            self._valid_env(cpu_features=float('nan')),
            None,
        ):
            with self.subTest(bad_env=bad_env), self.assertRaises(ValueError):
                measurement.assert_comparable_environment(bad_env, self._valid_env())


if __name__ == '__main__':
    unittest.main()
