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


if __name__ == '__main__':
    unittest.main()
