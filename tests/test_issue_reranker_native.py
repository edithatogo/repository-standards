"""Offline scorer contracts with inert fake runtimes; no model execution."""

import copy
import contextlib
import importlib.metadata
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

import issue_reranker_native as native
from issue_triage_rerank import prepare_native
from test_issue_triage_native_rerank import MEDIAN_IDENTITY, native_envelope, snapshot


RUNTIME = {
    'python_version': '3.12.16',
    'packages': {'torch': '2.13.0+cpu', 'transformers': '5.25.0',
                 'tokenizers': '0.23.3', 'safetensors': '0.7.0'},
    'lock_sha256': 'a' * 64, 'threads': 3,
    'attention_backend': 'sdpa', 'compute_dtype': 'float32',
}


def prepared_request():
    state = snapshot()
    return prepare_native(state, state, native_envelope(state, MEDIAN_IDENTITY), identity=MEDIAN_IDENTITY)


class RuntimeAndRenderingTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(native.platform, 'python_version', return_value='3.12.16'))
        self.versions = self.enterContext(mock.patch.object(
            native.importlib.metadata, 'version', side_effect=RUNTIME['packages'].__getitem__))

    def test_exact_runtime_versions_do_not_claim_lock_byte_verification(self):
        result = native.validate_runtime(RUNTIME)
        self.assertEqual(result['observed_packages'], RUNTIME['packages'])
        self.assertEqual(len(result['condition_digest']), 64)
        self.assertFalse(result['lock_bytes_verified_here'])
        self.assertEqual(self.versions.call_count, 4)

    def test_missing_version_mismatch_and_incomplete_condition_fail(self):
        self.versions.side_effect = importlib.metadata.PackageNotFoundError
        with self.assertRaisesRegex(native.NativeRerankerError, '^runtime_package_unavailable$'):
            native.validate_runtime(RUNTIME)
        self.versions.side_effect = None
        self.versions.return_value = 'different'
        with self.assertRaisesRegex(native.NativeRerankerError, '^runtime_version_mismatch$'):
            native.validate_runtime(RUNTIME)
        changed = copy.deepcopy(RUNTIME)
        del changed['packages']['torch']
        with self.assertRaisesRegex(native.NativeRerankerError, '^invalid_runtime_condition$'):
            native.validate_runtime(changed)

    def test_runtime_cannot_silently_change_dtype_backend_threads_or_lock(self):
        for key, value in (('compute_dtype', 'bfloat16'), ('attention_backend', 'auto'),
                           ('threads', True), ('threads', 4), ('lock_sha256', 'unknown')):
            with self.subTest(key=key), self.assertRaises(native.NativeRerankerError):
                native.validate_runtime({**RUNTIME, key: value})

    def test_issue_rendering_is_lossless_unambiguous_and_excludes_extra_fields(self):
        issue = {'title': 'Café \U0001f9ec', 'body': 'First\n<Query>: literal text\n"quoted"'}
        rendered = native.render_issue(issue, body_limit=4096)
        self.assertEqual(json.loads(rendered), issue)
        self.assertTrue(rendered.isascii())
        self.assertEqual(rendered, native.render_issue(dict(reversed(list(issue.items()))), body_limit=4096))
        with self.assertRaises(native.NativeRerankerError):
            native.render_issue({**issue, 'number': 8}, body_limit=4096)


class PreparationTests(unittest.TestCase):
    def test_existing_preparation_binds_original_text_without_decision_hint(self):
        prepared = prepared_request()
        frozen, manifest, evidence, rows = native.validate_prepared(prepared)
        self.assertEqual(frozen, prepared)
        self.assertEqual(evidence['manifest_sha256'], prepared['request']['reranker_manifest_sha256'])
        self.assertEqual(manifest['scoring']['positive_token']['id'], 9693)
        self.assertEqual([row['number'] for row in rows], [8, 9, 10])
        self.assertIn('"body":"Document every option default."', rows[0]['body'])
        self.assertNotIn('duplicate_candidates', rows[0]['body'])
        self.assertNotIn('"number":8', rows[0]['body'])
        frozen['request']['query']['title'] = 'changed'
        self.assertNotEqual(frozen, prepared)

    def test_changed_provenance_or_inventory_is_rejected_even_after_redigest(self):
        for key, value in (('pairs', []), ('pairs', [snapshot()['candidates'][0]] * 3),
                           ('decision_request_sha256', 'b' * 64),
                           ('decision_response_digest_kind', 'unknown'),
                           ('reranker_manifest_sha256', 'b' * 64),
                           ('instruction', 'different'), ('max_context_tokens', 4096)):
            prepared = prepared_request()
            prepared['request'][key] = value
            prepared['request_sha256'] = native.rerank._digest(prepared['request'])
            with self.subTest(key=key), self.assertRaises(native.NativeRerankerError):
                native.validate_prepared(prepared)

    def test_nonprepared_result_does_not_read_assets(self):
        with mock.patch.object(native.assets, 'load_manifest', side_effect=AssertionError('asset read')):
            with self.assertRaisesRegex(native.NativeRerankerError, '^request_not_prepared$'):
                native.validate_prepared({'disposition': 'not_applicable'})


class FakeTokenizer:
    is_fast = True
    padding_side = 'left'

    def __init__(self, body_size=3):
        self.calls = []
        self.body_size = body_size

    def encode(self, text, **kwargs):
        self.calls.append((text, kwargs))
        if text in ('yes', 'no'):
            return [9693 if text == 'yes' else 2152]
        if text == native.assets.PREFIX:
            return [151644, 9125, 198]
        if text == native.assets.SUFFIX:
            return [151645, 198, 151644, 77091, 198]
        if text.startswith('<Instruct>:'):
            return [101] * self.body_size
        # Joined text deliberately has a different BPE boundary in this fixture.
        return [999]

    def convert_tokens_to_ids(self, text):
        return {'yes': 9693, 'no': 2152}[text]


class TokenizationTests(unittest.TestCase):
    def inputs(self, tokenizer):
        _, manifest, _, rows = native.validate_prepared(prepared_request())
        return native.tokenize_pairs(tokenizer, rows, manifest)

    def test_separate_segments_and_complete_counts_are_preserved(self):
        tokenizer = FakeTokenizer()
        rows = self.inputs(tokenizer)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['ids'], [151644, 9125, 198, 101, 101, 101,
                                         151645, 198, 151644, 77091, 198])
        self.assertEqual(rows[0]['input_tokens'], 11)
        self.assertNotEqual(rows[0]['ids'], [999])
        self.assertTrue(all(kwargs == {'add_special_tokens': False, 'truncation': False}
                            for _, kwargs in tokenizer.calls))

    def test_exact_limit_passes_but_oversize_is_never_sliced(self):
        self.assertEqual(self.inputs(FakeTokenizer(2040))[0]['input_tokens'], 2048)
        with self.assertRaisesRegex(native.NativeRerankerError, '^complete_input_limit_exceeded$'):
            self.inputs(FakeTokenizer(2041))

    def test_slow_tokenizer_or_wrong_scoring_id_is_rejected(self):
        tokenizer = FakeTokenizer()
        tokenizer.is_fast = False
        with self.assertRaisesRegex(native.NativeRerankerError, '^tokenizer_interface_mismatch$'):
            self.inputs(tokenizer)
        tokenizer = FakeTokenizer()
        tokenizer.convert_tokens_to_ids = lambda name: 1
        with self.assertRaisesRegex(native.NativeRerankerError, '^scoring_token_mismatch$'):
            self.inputs(tokenizer)


class FakeScalar:
    def __init__(self, value):
        self.value = value

    def __sub__(self, other):
        return FakeScalar(self.value - other.value)

    def item(self):
        return self.value


class FakeLogits:
    shape = (1, 1, 151669)
    device = SimpleNamespace(type='cpu')
    dtype = 'float32'

    def __init__(self, yes=8.5, no=0.25):
        self.values = {9693: yes, 2152: no}
        self.selected = []

    def __getitem__(self, key):
        self.selected.append(key)
        if key[:2] != (0, -1):
            raise AssertionError('Only the final input position is relevant')
        return FakeScalar(self.values[key[2]])


class FakeTorch:
    float32 = 'float32'
    long = 'int64'
    __version__ = RUNTIME['packages']['torch']

    def set_num_threads(self, value):
        self.threads = value

    def set_num_interop_threads(self, value):
        self.interop = value

    def get_num_threads(self):
        return self.threads

    def get_num_interop_threads(self):
        return self.interop

    def tensor(self, data, *, dtype, device):
        if dtype != self.long or device != 'cpu':
            raise AssertionError('Unexpected input dtype/device')
        return SimpleNamespace(data=data)

    def ones_like(self, value):
        return SimpleNamespace(data=[[1 for _ in row] for row in value.data])

    def inference_mode(self):
        return contextlib.nullcontext()


class Qwen3ForCausalLM:
    def __init__(self):
        self.config = SimpleNamespace(model_type='qwen3', vocab_size=151669,
                                      hidden_size=1024, num_hidden_layers=28,
                                      _attn_implementation='sdpa')
        self.training = True
        self.calls = []
        self.outputs = [FakeLogits(8.5, 0.25), FakeLogits(1, 2), FakeLogits(-2, 2)]

    def to(self, device):
        if device != 'cpu':
            raise AssertionError('Unexpected model device')
        return self

    def eval(self):
        self.training = False
        return self

    def parameters(self):
        return iter([SimpleNamespace(device=SimpleNamespace(type='cpu'), dtype='float32')])

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        output = self.outputs[len(self.calls) - 1]
        if isinstance(output, Exception):
            raise output
        return SimpleNamespace(logits=output)


class ScoreTests(unittest.TestCase):
    def test_local_loader_and_forward_use_the_bounded_cpu_interface(self):
        model = Qwen3ForCausalLM()
        loader = mock.Mock(return_value=model)
        transformers = SimpleNamespace(AutoModelForCausalLM=SimpleNamespace(from_pretrained=loader))
        torch = FakeTorch()
        self.assertIs(native._load_model(torch, transformers, '/snapshot', RUNTIME), model)
        self.assertFalse(model.training)
        self.assertTrue(loader.call_args.kwargs['local_files_only'])
        self.assertFalse(loader.call_args.kwargs['trust_remote_code'])
        self.assertTrue(loader.call_args.kwargs['use_safetensors'])
        native._forward(torch, model, {'ids': [1, 2, 3]})
        self.assertEqual(model.calls[0]['input_ids'].data, [[1, 2, 3]])
        self.assertEqual(model.calls[0]['attention_mask'].data, [[1, 1, 1]])
        self.assertFalse(model.calls[0]['use_cache'])
        self.assertEqual(model.calls[0]['logits_to_keep'], 1)

    def test_raw_difference_uses_final_position_without_sigmoid(self):
        logits = FakeLogits()
        result = native._score_logits(SimpleNamespace(float32='float32'), logits)
        self.assertEqual(result, {'yes_logit': '8.5', 'no_logit': '0.25', 'score': '8.25'})
        self.assertEqual(logits.selected, [(0, -1, 9693), (0, -1, 2152)])

    def test_nonfinite_or_wrong_shape_outputs_cannot_be_scores(self):
        for logits in (FakeLogits(float('nan')), FakeLogits(1, float('inf'))):
            with self.assertRaisesRegex(native.NativeRerankerError, '^nonfinite_native_score$'):
                native._score_logits(SimpleNamespace(float32='float32'), logits)
        logits = FakeLogits()
        logits.shape = (1, 2048, 151669)
        with self.assertRaisesRegex(native.NativeRerankerError, '^logit_interface_mismatch$'):
            native._score_logits(SimpleNamespace(float32='float32'), logits)

    def test_failed_second_forward_preserves_first_completed_score(self):
        receipt = native._receipt()
        rows = [{'number': 8}, {'number': 9}, {'number': 10}]
        events = []
        with mock.patch.object(native, '_forward', side_effect=[FakeLogits(), RuntimeError('private detail')]):
            with self.assertRaises(RuntimeError):
                native._score_pairs(SimpleNamespace(float32='float32'), None, rows, receipt, events.append)
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (2, 1, 1))
        self.assertEqual(receipt['observations'][0]['score'], '8.25')
        self.assertEqual(receipt['observations'][1]['status'], 'attempted')
        self.assertEqual([(e['phase'], e['attempted'], e['completed']) for e in events],
                         [('forward_start', 0, 0), ('forward_complete', 1, 1), ('forward_start', 1, 1)])


class NativeExecutionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(native.platform, 'python_version', return_value='3.12.16'))
        self.versions = self.enterContext(mock.patch.object(
            native.importlib.metadata, 'version', side_effect=RUNTIME['packages'].__getitem__))
        self.model = Qwen3ForCausalLM()
        self.tokenizer = FakeTokenizer()
        self.model_loader = mock.Mock(return_value=self.model)
        self.transformers = SimpleNamespace(
            __version__=RUNTIME['packages']['transformers'],
            AutoModelForCausalLM=SimpleNamespace(from_pretrained=self.model_loader),
            AutoTokenizer=SimpleNamespace(from_pretrained=mock.Mock(return_value=self.tokenizer)))
        self.imports = self.enterContext(mock.patch.object(
            native.importlib, 'import_module', side_effect={'torch': FakeTorch(),
                                                         'transformers': self.transformers}.__getitem__))
        self.assets = self.enterContext(mock.patch.object(native.assets, 'verify_assets', return_value={
            'model_bytes_verified': True, 'metadata_bytes_verified': True}))

    def run_scorer(self, **kwargs):
        return native.score_prepared(prepared_request(), '/verified/snapshot', runtime_condition=RUNTIME, **kwargs)

    def test_complete_saved_response_and_separate_execution_receipt(self):
        events = []
        result = self.run_scorer(progress=events.append)
        self.assertEqual(result['response']['scores'], [{'number': 8, 'score': '8.25'},
                                                       {'number': 9, 'score': '-1.0'},
                                                       {'number': 10, 'score': '-4.0'}])
        receipt = result['receipt']
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (3, 3, 3))
        self.assertEqual(receipt['status'], 'passed')
        self.assertTrue(receipt['model_loaded'])
        self.assertTrue(receipt['tokenization_verified'])
        self.assertEqual([row['input_tokens'] for row in receipt['inputs']], [11, 11, 11])
        self.assertEqual(events[-1]['completed'], 3)
        self.assertTrue(all(type(event['monotonic_ns']) is int for event in events))
        self.assertFalse(receipt['admission_authorized'])
        self.assertFalse(receipt['write_authorized'])

    def test_partial_failure_has_no_successful_response_or_exposed_exception_text(self):
        self.model.outputs[1] = RuntimeError('private path and content')
        with self.assertRaisesRegex(native.NativeRerankerError, '^native_forward_failed$') as raised:
            self.run_scorer()
        receipt = raised.exception.receipt
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (2, 1, 1))
        self.assertEqual(receipt['observations'][0]['score'], '8.25')
        self.assertEqual(receipt['observations'][1]['status'], 'attempted')
        self.assertEqual(receipt['status'], 'failed')
        self.assertNotIn('private', json.dumps(receipt))
        self.assertNotIn('response_digest', receipt)

    def test_nonfinite_return_counts_as_completed_but_not_validated(self):
        self.model.outputs[1] = FakeLogits(float('nan'))
        with self.assertRaisesRegex(native.NativeRerankerError, '^nonfinite_native_score$') as raised:
            self.run_scorer()
        receipt = raised.exception.receipt
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (2, 2, 1))
        self.assertEqual(receipt['observations'][1]['status'], 'returned')
        json.dumps(receipt, allow_nan=False)

    def test_missing_version_and_asset_fail_before_heavy_imports(self):
        self.versions.side_effect = importlib.metadata.PackageNotFoundError
        with self.assertRaisesRegex(native.NativeRerankerError, '^runtime_package_unavailable$') as raised:
            self.run_scorer()
        self.assertEqual(raised.exception.receipt['attempted'], 0)
        self.assets.assert_not_called()
        self.imports.assert_not_called()
        self.versions.side_effect = RUNTIME['packages'].__getitem__
        self.assets.side_effect = native.assets.RerankerAssetError('unreadable assets')
        with self.assertRaisesRegex(native.NativeRerankerError, '^native_assets_failed$'):
            self.run_scorer()
        self.imports.assert_not_called()

    def test_overlong_complete_input_fails_before_model_load(self):
        self.tokenizer.body_size = 2041
        with self.assertRaisesRegex(native.NativeRerankerError, '^complete_input_limit_exceeded$') as raised:
            self.run_scorer()
        self.model_loader.assert_not_called()
        self.assertEqual(raised.exception.receipt['attempted'], 0)
        self.assertFalse(raised.exception.receipt['tokenization_verified'])

    def test_failed_progress_checkpoint_does_not_invent_an_attempt_or_score(self):
        for phase, counts in (('forward_start', (0, 0, 0)), ('forward_complete', (1, 1, 0))):
            def fail(event):
                if event['phase'] == phase:
                    raise OSError('private callback detail')
            with self.subTest(phase=phase):
                self.model.calls.clear()
                with self.assertRaisesRegex(native.NativeRerankerError, '^progress_callback_failed$') as raised:
                    self.run_scorer(progress=fail)
                receipt = raised.exception.receipt
                self.assertEqual(tuple(receipt[k] for k in ('attempted', 'completed', 'valid_scores')), counts)
                self.assertEqual(len(self.model.calls), counts[0])

    def test_late_native_return_is_preserved_but_not_accepted(self):
        with mock.patch.object(native.time, 'monotonic_ns', side_effect=[0, 1, 2, 61_000_000_003]):
            with self.assertRaisesRegex(native.NativeRerankerError, '^native_deadline_exceeded$') as raised:
                self.run_scorer()
        receipt = raised.exception.receipt
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (1, 1, 0))
        self.assertEqual(receipt['observations'][0]['duration_ns'], 61_000_000_001)

    def test_unknown_imported_implementation_fails_before_tokenization(self):
        self.transformers.__version__ = 'other'
        with self.assertRaisesRegex(native.NativeRerankerError, '^runtime_implementation_mismatch$'):
            self.run_scorer()
        self.transformers.AutoTokenizer.from_pretrained.assert_not_called()
        self.model_loader.assert_not_called()

    def test_frozen_functional_fixture_and_full_condition_use_the_same_scorer(self):
        root = Path(__file__).resolve().parents[1]
        fixture = json.loads((root / 'tests/fixtures/qwen-reranker-functional-v1.json').read_text())
        condition = json.loads((root / 'profiles/qwen-reranker-cpu-condition.json').read_text())['runtime_condition']
        prepared = prepare_native(fixture['snapshot'], fixture['snapshot'],
                                  fixture['saved_decision_utf8'].encode(), identity=fixture['identity'])
        self.assertEqual(prepared['request_sha256'], fixture['prepared_request_sha256'])
        self.versions.side_effect = condition['packages'].__getitem__
        result = native.score_prepared(prepared, '/verified/snapshot', runtime_condition=condition)
        self.assertEqual(result['receipt']['request_sha256'], fixture['prepared_request_sha256'])
        self.assertEqual(result['receipt']['runtime']['observed_packages'], condition['packages'])
        self.assertEqual(result['receipt']['valid_scores'], 3)
        self.assertFalse(fixture['decision_model_executed'])
        self.assertFalse(fixture['paired_evaluation'])

    def test_aggregate_deadline_includes_gaps_between_individually_bounded_forwards(self):
        clock = [0, 1, 2, 59_000_000_002, 63_000_000_002, 122_000_000_002,
                 126_000_000_002, 185_000_000_002]
        with mock.patch.object(native.time, 'monotonic_ns', side_effect=clock):
            with self.assertRaisesRegex(native.NativeRerankerError, '^native_deadline_exceeded$') as raised:
                self.run_scorer()
        receipt = raised.exception.receipt
        self.assertEqual((receipt['attempted'], receipt['completed'], receipt['valid_scores']), (3, 3, 2))
        self.assertEqual(receipt['native_elapsed_ns'], 185_000_000_000)


if __name__ == '__main__':
    unittest.main()
