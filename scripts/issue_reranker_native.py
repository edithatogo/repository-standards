"""Bounded Qwen scorer for an externally contained, verified native worker.

The caller owns acquisition, the pinned installation, read-only asset access,
deadlines and process cleanup. This module adds no admission or issue writer.
"""

import hashlib
import importlib
import importlib.metadata
import json
import math
import platform
import re
import time

import issue_reranker_assets as assets
import issue_triage_rerank as rerank
from issue_triage import _positive, _text
from issue_triage_native import _valid_identity
from models_lang_decisions.contract import canonical_bytes


MAX_PREPARED_BYTES = 131072
MAX_CONTEXT = 2048
SERIALIZATION = 'canonical_json_title_body_v1'
CORE_PACKAGES = {'torch', 'transformers', 'tokenizers', 'safetensors'}
RUNTIME_FIELDS = {'python_version', 'packages', 'lock_sha256', 'threads',
                  'attention_backend', 'compute_dtype'}
REQUEST_FIELDS = {'schema_version', 'task', 'instruction', 'model_id', 'revision',
                  'score_kind', 'max_context_tokens', 'profile_sha256', 'policy_sha256',
                  'snapshot_sha256', 'decision_request_sha256', 'decision_policy_sha256',
                  'decision_response_sha256', 'repository_id', 'issue_number', 'query',
                  'pairs', 'decision_native_identity', 'decision_saved_response_sha256',
                  'decision_response_digest_kind', 'reranker_manifest_sha256'}


class NativeRerankerError(ValueError):
    """Fixed diagnostic with a separate, bounded partial execution receipt."""

    def __init__(self, reason, receipt=None):
        super().__init__(reason)
        self.receipt = receipt


def _need(condition, reason):
    if not condition:
        raise NativeRerankerError(reason)


def _freeze(value, limit=MAX_PREPARED_BYTES):
    try:
        raw = json.dumps(value, sort_keys=True, separators=(',', ':'),
                         ensure_ascii=True, allow_nan=False).encode('ascii')
        _need(0 < len(raw) <= limit, 'invalid_input_size')
        return json.loads(raw), raw
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise NativeRerankerError('invalid_input') from None


def _hex(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def validate_runtime(runtime_condition):
    """Check installed versions; the caller separately verifies the lock bytes."""
    condition, raw = _freeze(runtime_condition, 16384)
    _need(type(condition) is dict and set(condition) == RUNTIME_FIELDS,
          'invalid_runtime_condition')
    packages = condition['packages']
    _need(type(packages) is dict and CORE_PACKAGES <= set(packages)
          and 4 <= len(packages) <= 64 and _hex(condition['lock_sha256'])
          and type(condition['threads']) is int and 1 <= condition['threads'] <= 3
          and condition['attention_backend'] == 'sdpa'
          and condition['compute_dtype'] == 'float32'
          and type(condition['python_version']) is str
          and re.fullmatch(r'3\.[0-9]+\.[0-9]+', condition['python_version']) is not None,
          'invalid_runtime_condition')
    for name, version in packages.items():
        _need(type(name) is str and re.fullmatch(r'[a-z0-9]+(?:[-_][a-z0-9]+)*', name)
              and type(version) is str and 1 <= len(version) <= 64
              and re.fullmatch(r'[A-Za-z0-9.!+_-]+', version), 'invalid_runtime_condition')
    _need(platform.python_version() == condition['python_version'], 'runtime_version_mismatch')
    try:
        observed = {name: importlib.metadata.version(name) for name in sorted(packages)}
    except (importlib.metadata.PackageNotFoundError, ValueError, OSError):
        raise NativeRerankerError('runtime_package_unavailable') from None
    _need(observed == packages, 'runtime_version_mismatch')
    return {**condition, 'observed_packages': observed,
            'condition_digest': hashlib.sha256(raw).hexdigest(),
            'lock_bytes_verified_here': False}


def render_issue(value, *, body_limit):
    """Render original title/body only, with unambiguous Unicode preservation."""
    _need(type(value) is dict and set(value) == {'title', 'body'}
          and _text(value['title'], 1024) and bool(value['title'].strip())
          and _text(value['body'], body_limit), 'invalid_issue_text')
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def validate_prepared(prepared):
    """Check the native preparation's internal bindings, not external provenance."""
    prepared, _ = _freeze(prepared)
    _need(type(prepared) is dict and prepared.get('disposition') == 'prepared'
          and prepared.get('reason') == 'saved_response_required'
          and type(prepared.get('schema_version')) is int and prepared['schema_version'] == 1
          and prepared.get('scope') == 'synthetic_saved_rerank'
          and type(prepared.get('model_calls')) is int and prepared['model_calls'] == 0
          and all(prepared.get(key) is False for key in (
              'model_executed', 'identity_verified', 'inference_authorized',
              'promotion_authorized', 'write_authorized', 'close_authorized')),
          'request_not_prepared')
    request = prepared.get('request')
    _need(type(request) is dict and set(request) == REQUEST_FIELDS
          and type(request['schema_version']) is int and request['schema_version'] == 1
          and request['task'] == rerank.POLICY['task']
          and request['instruction'] == rerank.INSTRUCTION
          and request['score_kind'] == rerank.SCORE_KIND
          and request['max_context_tokens'] == MAX_CONTEXT
          and _positive(request['repository_id']) and _positive(request['issue_number'])
          and rerank._digest(request) == prepared.get('request_sha256'), 'invalid_request_binding')
    manifest = assets.load_manifest()
    preparation = assets.validate_manifest(manifest)
    _need(request['model_id'] == preparation['model_id']
          and request['revision'] == preparation['revision']
          and request['reranker_manifest_sha256'] == preparation['manifest_sha256']
          and request['profile_sha256'] == preparation['profile_sha256']
          and request['policy_sha256'] == rerank._digest(rerank.POLICY)
          and prepared.get('asset_preparation') == preparation, 'invalid_asset_binding')
    decision = prepared.get('decision')
    _need(type(decision) is dict and decision.get('disposition') == 'duplicate_review'
          and decision.get('decision_format') == 'native_saved_response'
          and request['decision_response_digest_kind'] == 'canonical_native_response_object'
          and decision.get('response_digest_kind') == request['decision_response_digest_kind']
          and _valid_identity(request['decision_native_identity'])
          and decision.get('native_identity') == request['decision_native_identity'],
          'invalid_decision_binding')
    bindings = {'snapshot_sha256': 'snapshot_sha256',
                'decision_request_sha256': 'request_sha256',
                'decision_policy_sha256': 'policy_sha256',
                'decision_response_sha256': 'response_sha256',
                'decision_saved_response_sha256': 'saved_response_sha256'}
    _need(all(_hex(request[key]) and request[key] == decision.get(target)
              for key, target in bindings.items()), 'invalid_decision_binding')
    _need(type(decision.get('source_response')) is dict
          and hashlib.sha256(canonical_bytes(decision['source_response'])).hexdigest()
          == request['decision_response_sha256']
          and hashlib.sha256(canonical_bytes(request['decision_native_identity'])).hexdigest()
          == decision.get('native_identity_sha256'), 'invalid_decision_binding')
    pairs = request['pairs']
    _need(type(pairs) is list and 1 <= len(pairs) <= 3
          and type(prepared.get('max_candidate_pairs')) is int
          and prepared['max_candidate_pairs'] == len(pairs), 'invalid_pair_inventory')
    query = render_issue(request['query'], body_limit=16384)
    seen = {request['issue_number']}
    rendered = []
    for pair in pairs:
        _need(type(pair) is dict and set(pair) == {'number', 'title', 'body'}
              and _positive(pair['number']) and pair['number'] not in seen, 'invalid_pair_inventory')
        seen.add(pair['number'])
        document = render_issue({key: pair[key] for key in ('title', 'body')}, body_limit=4096)
        body = manifest['prompt']['body_format'].format(
            instruction=request['instruction'], query=query, document=document)
        rendered.append({'number': pair['number'], 'body': body})
    duplicates = decision.get('duplicate_candidates')
    _need(type(duplicates) is list and 1 <= len(duplicates) <= len(pairs)
          and all(type(number) is int and number in seen - {request['issue_number']}
                  for number in duplicates) and len(set(duplicates)) == len(duplicates),
          'invalid_decision_binding')
    return prepared, manifest, preparation, rendered


def tokenize_pairs(tokenizer, rendered, manifest):
    """Use the publisher's three-segment encoding, refusing any truncation."""
    _need(getattr(tokenizer, 'is_fast', False) is True
          and tokenizer.padding_side == 'left', 'tokenizer_interface_mismatch')

    def encode(text):
        ids = tokenizer.encode(text, add_special_tokens=False, truncation=False)
        _need(type(ids) is list and bool(ids)
              and all(type(item) is int and 0 <= item < 151669 for item in ids),
              'invalid_encoding')
        return ids

    for name, expected in (('yes', 9693), ('no', 2152)):
        _need(tokenizer.convert_tokens_to_ids(name) == expected and encode(name) == [expected],
              'scoring_token_mismatch')
    prefix = encode(manifest['prompt']['prefix'])
    suffix = encode(manifest['prompt']['suffix'])
    result = []
    for row in rendered:
        body = encode(row['body'])
        ids = prefix + body + suffix
        _need(0 < len(ids) <= MAX_CONTEXT, 'complete_input_limit_exceeded')
        _, encoded = _freeze({'ids': ids})
        prompt = manifest['prompt']['prefix'] + row['body'] + manifest['prompt']['suffix']
        result.append({'number': row['number'], 'ids': ids,
                       'input_tokens': len(ids), 'prefix_tokens': len(prefix),
                       'body_tokens': len(body), 'suffix_tokens': len(suffix),
                       'encoding_digest': hashlib.sha256(encoded).hexdigest(),
                       'prompt_digest': hashlib.sha256(prompt.encode('utf-8')).hexdigest()})
    return result


def _load_model(torch, transformers, asset_directory, condition):
    torch.set_num_threads(condition['threads'])
    torch.set_num_interop_threads(1)
    _need(torch.get_num_threads() == condition['threads']
          and torch.get_num_interop_threads() == 1, 'runtime_thread_mismatch')
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(asset_directory), local_files_only=True, trust_remote_code=False,
        use_safetensors=True, dtype=torch.float32, device_map=None,
        attn_implementation='sdpa', use_kernels=False).to('cpu').eval()
    _need(type(model).__name__ == 'Qwen3ForCausalLM'
          and model.config.model_type == 'qwen3' and model.config.vocab_size == 151669
          and model.config.hidden_size == 1024 and model.config.num_hidden_layers == 28
          and model.config._attn_implementation == 'sdpa' and model.training is False,
          'model_interface_mismatch')
    count = 0
    for parameter in model.parameters():
        _need(parameter.device.type == 'cpu' and parameter.dtype == torch.float32,
              'model_device_or_dtype_mismatch')
        count += 1
    _need(count > 0, 'model_parameters_missing')
    return model


def _receipt():
    return {'schema_version': 1, 'scope': 'qwen_native_rerank_functional',
            'status': 'failed', 'phase': 'preparation', 'attempted': 0, 'completed': 0,
            'valid_scores': 0, 'model_loaded': False, 'tokenization_verified': False,
            'serialization': SERIALIZATION, 'observations': [],
            'qualification_status': 'unqualified', 'relevance_calibrated': False,
            'factual_validation': False, 'provenance_authenticated': False,
            'admission_authorized': False, 'promotion_authorized': False,
            'write_authorized': False, 'close_authorized': False}


def _emit(progress, phase, index, number, receipt, now):
    if progress is not None:
        event = {'phase': phase, 'pair_index': index, 'number': number,
                 'attempted': receipt['attempted'], 'completed': receipt['completed'],
                 'monotonic_ns': now}
        if phase == 'forward_start':
            event['next_attempt'] = index + 1
        try:
            progress(event)
        except Exception:
            raise NativeRerankerError('progress_callback_failed') from None


def _forward(torch, model, row):
    inputs = torch.tensor([row['ids']], dtype=torch.long, device='cpu')
    with torch.inference_mode():
        result = model(input_ids=inputs, attention_mask=torch.ones_like(inputs),
                       use_cache=False, logits_to_keep=1, return_dict=True,
                       output_hidden_states=False, output_attentions=False)
    return result.logits


def _score_logits(torch, logits):
    _need(tuple(logits.shape) == (1, 1, 151669) and logits.device.type == 'cpu'
          and logits.dtype == torch.float32, 'logit_interface_mismatch')
    yes, no = logits[0, -1, 9693], logits[0, -1, 2152]
    difference = yes - no
    values = [float(item.item()) for item in (yes, no, difference)]
    _need(all(math.isfinite(value) for value in values), 'nonfinite_native_score')
    strings = [repr(value) for value in values]
    try:
        rerank._score(strings[2])
    except rerank.RerankError:
        raise NativeRerankerError('invalid_native_score') from None
    return {'yes_logit': strings[0], 'no_logit': strings[1], 'score': strings[2]}


def _score_pairs(torch, model, rows, receipt, progress):
    scores = []
    for index, row in enumerate(rows):
        start = time.monotonic_ns()
        _emit(progress, 'forward_start', index, row['number'], receipt, start)
        receipt['attempted'] += 1
        receipt.setdefault('native_started_ns', start)
        observation = {'number': row['number'], 'pair_index': index,
                       'started_ns': start, 'status': 'attempted'}
        receipt['observations'].append(observation)
        logits = _forward(torch, model, row)
        end = time.monotonic_ns()
        receipt['completed'] += 1
        receipt['native_completed_ns'] = end
        receipt['native_elapsed_ns'] = end - receipt['native_started_ns']
        observation.update(completed_ns=end, duration_ns=end - start, status='returned')
        _emit(progress, 'forward_complete', index, row['number'], receipt, end)
        _need(0 <= end - start <= 60_000_000_000
              and 0 <= receipt['native_elapsed_ns'] <= 180_000_000_000,
              'native_deadline_exceeded')
        values = _score_logits(torch, logits)
        observation.update(values, status='validated')
        scores.append({'number': row['number'], 'score': values['score']})
        receipt['valid_scores'] += 1
    return scores


def score_prepared(prepared, asset_directory, *, runtime_condition, progress=None):
    """Run one prepared request only inside the caller's bounded native worker.

    The supplied runtime condition is not permission to launch a worker. The
    controller verifies its source/lock and the frozen fixture, supplies an
    exclusively owned read-only asset view, and enforces external deadlines.
    Forward-start events describe a pending call; completed counts describe
    returned forwards. Only the final passed receipt validates all scores.
    """
    receipt = _receipt()
    try:
        _need(progress is None or callable(progress), 'invalid_progress_callback')
        frozen, manifest, preparation, rendered = validate_prepared(prepared)
        request = frozen['request']
        receipt.update(request_sha256=frozen['request_sha256'],
                       reranker_manifest_sha256=preparation['manifest_sha256'],
                       profile_sha256=preparation['profile_sha256'],
                       model_id=request['model_id'], revision=request['revision'],
                       score_kind=request['score_kind'], planned_pairs=len(rendered))
        receipt['phase'] = 'runtime'
        condition = validate_runtime(runtime_condition)
        receipt['runtime'] = condition
        receipt['phase'] = 'assets'
        receipt['asset_verification'] = assets.verify_assets(asset_directory, manifest=manifest)
        _need(receipt['asset_verification']['model_bytes_verified'] is True
              and receipt['asset_verification']['metadata_bytes_verified'] is True,
              'asset_bytes_unverified')
        receipt['phase'] = 'runtime_import'
        torch = importlib.import_module('torch')
        transformers = importlib.import_module('transformers')
        _need(torch.__version__ == condition['packages']['torch']
              and transformers.__version__ == condition['packages']['transformers'],
              'runtime_implementation_mismatch')
        receipt['phase'] = 'tokenization'
        tokenizer = transformers.AutoTokenizer.from_pretrained(
            str(asset_directory), use_fast=True, padding_side='left',
            local_files_only=True, trust_remote_code=False)
        rows = tokenize_pairs(tokenizer, rendered, manifest)
        receipt['inputs'] = [{key: value for key, value in row.items() if key != 'ids'} for row in rows]
        receipt['tokenization_verified'] = True
        receipt['phase'] = 'model_load'
        started = time.monotonic_ns()
        model = _load_model(torch, transformers, asset_directory, condition)
        receipt['model_load_elapsed_ns'] = time.monotonic_ns() - started
        receipt['model_loaded'] = True
        receipt['phase'] = 'forward'
        scores = _score_pairs(torch, model, rows, receipt, progress)
        receipt['phase'] = 'response_validation'
        response = {'schema_version': 1, 'request_sha256': frozen['request_sha256'],
                    'model_id': request['model_id'], 'revision': request['revision'],
                    'score_kind': request['score_kind'], 'scores': scores}
        rerank._scores(response, frozen)
        _, raw = _freeze(response, rerank.MAX_RESPONSE_BYTES)
        receipt.update(status='passed', phase='complete', reason='native_scoring_complete',
                       response_digest_kind='canonical_rerank_response_object',
                       response_digest=hashlib.sha256(raw).hexdigest())
        return {'response': response, 'receipt': receipt}
    except NativeRerankerError as error:
        receipt['reason'] = str(error)
        error.receipt = _freeze(receipt)[0]
        raise error from None
    except Exception:
        reason = 'native_' + receipt['phase'] + '_failed'
        receipt['reason'] = reason
        raise NativeRerankerError(reason, _freeze(receipt)[0]) from None
