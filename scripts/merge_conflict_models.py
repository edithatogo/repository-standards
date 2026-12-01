"""Validate local model candidates and produce a bounded, non-executing review plan.

Public metadata and caller-supplied receipt identifiers are not authenticated
evidence. This module never acquires assets, imports inference engines, launches
processes, promotes a model, writes a patch or grants merge authority.
"""

import argparse
import copy
import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit


DEFAULT_PROFILE_PATH = Path(__file__).resolve().parents[1] / 'profiles/merge-conflict-models.json'
AUTHORITY = {name + '_authorized': False for name in
             ('download', 'inference', 'admission', 'promotion', 'write', 'merge')}
KINDS = {'text_nli': ('nli', {'onnxruntime_cpu'}),
         'embedding': ('embedding', {'transformers_local'}),
         'reranking': ('reranking', {'transformers_local'}),
         'code_generation': ('coding', {'llama.cpp', 'vllm_local'}),
         'document_parsing': ('document_parsing', {'transformers_local'}),
         'vision': ('vision', {'transformers_local'}),
         'visual_embedding': ('visual_embedding', {'transformers_local'})}
VISUAL_KINDS = frozenset(('document_parsing', 'vision', 'visual_embedding'))
# These are task routing labels within existing broad admission roles. They do
# not assert that a broad role's benchmark qualifies document transcription.
ADMISSION_ROLES = {'nli': 'nli', 'embedding': 'embedding', 'reranking': 'reranking',
                   'coding': 'coding', 'document_parsing': 'vision', 'vision': 'vision',
                   'visual_embedding': 'embedding'}
TIERS = {'text_nli': {'historical_diagnostic', 'challenger'},
         'embedding': {'optional_retrieval'}, 'reranking': {'optional_retrieval'},
         'code_generation': {'cheap_baseline', 'default_benchmark_candidate',
                             'challenger', 'hardware_gated_escalation'},
         'document_parsing': {'optional_document_parsing', 'hardware_gated_escalation'},
         'vision': {'optional_vision'}, 'visual_embedding': {'optional_retrieval'}}
ROLES = frozenset(value[0] for value in KINDS.values())
LEGACY_ROLES = ROLES - VISUAL_KINDS
BASELINES = ('git_three_way', 'structured_json', 'lexical_symbol_search')
BUDGET_CAPS = {'max_artifact_bytes': 256_000_000_000, 'max_memory_bytes': 512_000_000_000,
               'max_context_tokens': 32768, 'max_output_tokens': 4096,
               'max_latency_ms': 600_000, 'max_candidates': 8}
VISUAL_BUDGET_CAPS = {'max_pages': 64, 'max_images': 64, 'max_pixels': 268_435_456,
                      'max_index_bytes': 8_000_000_000}
MAX_IMAGE_DIMENSION = 32768
MAX_WEIGHT_FILES = 16
RECEIPTS = ('asset_manifest_sha256', 'rights_receipt_sha256',
            'runtime_receipt_sha256', 'resource_receipt_sha256')
IDENTITY = ('profile_sha256', 'model_id', 'revision', 'role', 'runtime', 'artifact_sha256')
MEASURES = ('peak_memory_bytes', 'latency_ms', 'context_tokens', 'output_tokens')
EVIDENCE_KEYS = frozenset(IDENTITY + RECEIPTS + MEASURES + ('hardware_qualified',))
VISUAL_IDENTITY = tuple(key for key in IDENTITY if key != 'artifact_sha256') + (
    'admission_role', 'weight_manifest_sha256', 'visual_input_sha256')
VISUAL_RECEIPTS = RECEIPTS + ('processor_receipt_sha256', 'native_baseline_receipt_sha256')
MAX_JSON_BYTES = 256 * 1024


class ModelProfileError(ValueError):
    """Fixed error codes without printing untrusted input."""


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('utf-8')).hexdigest()


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{' + str(length) + '}', value) is not None


def _text(value):
    return isinstance(value, str) and 0 < len(value) <= 1024


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _model_id(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+', value) is not None


def _url(value):
    if not _text(value):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme == 'https' and bool(parsed.netloc) and not parsed.username and not parsed.password
    except ValueError:
        return False


def _sources(value):
    return isinstance(value, list) and 0 < len(value) <= 8 and all(_url(url) for url in value)


def _artifact(value):
    if value is None:
        return True  # Incomplete metadata is retained as a planning hold.
    keys = {'model_id', 'revision', 'filename', 'bytes', 'sha256', 'hash_origin',
            'local_verification_performed_here', 'source_url'}
    if not isinstance(value, dict) or set(value) != keys:
        return False
    name = value['filename']
    if (not _text(name) or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', name) is None
            or any(part in ('', '.', '..') for part in name.split('/'))):
        return False
    return (_model_id(value['model_id']) and _hex(value['revision'], 40)
            and _hex(value['sha256'], 64) and _integer(value['bytes'], 1, BUDGET_CAPS['max_artifact_bytes'])
            and value['hash_origin'] in ('provider_metadata', 'existing_repository_pin')
            and value['local_verification_performed_here'] is False
            and value['source_url'] == (f"https://huggingface.co/{value['model_id']}/blob/"
                                        f"{value['revision']}/{name}"))


def _weight_files(value, row):
    if value is None:
        return True  # Missing exact metadata must remain an explicit planning hold.
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_WEIGHT_FILES:
        return False
    names = set()
    for item in value:
        if (item is None or not _artifact(item) or item['model_id'] != row['model_id']
                or item['revision'] != row['revision']
                or not item['filename'].endswith('.safetensors')):
            return False
        name = item['filename'].casefold()
        if name in names:
            return False
        names.add(name)
    return True


def validate_profiles(profile):
    """Return stable error codes; an empty list means metadata is well formed.

    Valid metadata does not imply licensed use, verified local assets, a suitable
    runtime, benchmark qualification or model admission.
    """
    keys = {'schema_version', 'policy_id', 'observed_on', 'scope', 'authority',
            'baselines', 'candidates', 'surveillance'}
    if not isinstance(profile, dict) or set(profile) != keys:
        return ['invalid_profile_shape']
    errors = []
    version = profile['schema_version']
    if (type(version) is not int or version not in (1, 2)
            or profile['policy_id'] != f'merge_conflict_candidates_v{version}' or profile['scope'] != 'synthetic'):
        errors.append('invalid_profile_version_or_scope')
    try:
        if not isinstance(profile['observed_on'], str) or date.fromisoformat(profile['observed_on']).isoformat() != profile['observed_on']:
            errors.append('invalid_observation_date')
    except ValueError:
        errors.append('invalid_observation_date')
    authority = profile['authority']
    if (not isinstance(authority, dict) or set(authority) != set(AUTHORITY)
            or any(authority.get(key) is not False for key in AUTHORITY)):
        errors.append('model_authority_forbidden')
    baselines = profile['baselines']
    if (not isinstance(baselines, list) or len(baselines) != len(BASELINES)
            or any(not isinstance(row, dict) or set(row) != {'id', 'kind', 'purpose', 'sources'}
                   or row['id'] != expected or row['kind'] != 'deterministic'
                   or not _text(row['purpose']) or not _sources(row['sources'])
                   for expected, row in zip(BASELINES, baselines))):
        errors.append('invalid_deterministic_baselines')
    rows = profile['candidates']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        return errors + ['invalid_candidates']
    row_keys = {'id', 'model_id', 'revision', 'kind', 'roles', 'declared_license', 'status',
                'admission_status', 'tier', 'priority', 'intended_runtime', 'context_tokens',
                'output_tokens', 'purpose', 'resource_note', 'artifact', 'sources'}
    ids = set()
    for row in rows:
        visual = isinstance(row, dict) and isinstance(row.get('kind'), str) and row['kind'] in VISUAL_KINDS
        expected_keys = (row_keys - {'artifact'} | {'weight_files', 'requires_custom_code'}) if visual else row_keys
        if not isinstance(row, dict) or set(row) != expected_keys:
            errors.append('invalid_candidate_shape')
            continue
        candidate_id = row['id']
        if (not isinstance(candidate_id, str) or re.fullmatch(r'[a-z][a-z0-9_]{0,63}', candidate_id) is None
                or candidate_id in ids):
            errors.append('invalid_candidate_id')
        else:
            ids.add(candidate_id)
        kind = row['kind']
        if not isinstance(kind, str) or kind not in KINDS or version == 1 and visual:
            errors.append('invalid_candidate_kind')
        elif (row['roles'] != [KINDS[kind][0]] or not isinstance(row['intended_runtime'], str)
              or row['intended_runtime'] not in KINDS[kind][1]
              or not isinstance(row['tier'], str) or row['tier'] not in TIERS[kind]):
            errors.append('candidate_role_runtime_or_tier_mismatch')
        if not _model_id(row['model_id']) or not _hex(row['revision'], 40):
            errors.append('invalid_immutable_model_identity')
        if (row['status'] != 'candidate' or row['admission_status'] != 'not_admitted'
                or row['declared_license'] != 'apache-2.0'):
            errors.append('invalid_candidate_admission_or_license')
        if (not _integer(row['priority'], 1, 100) or not _integer(row['context_tokens'], 1, 8192)
                or not _integer(row['output_tokens'], 0, 2048)
                or kind not in ('code_generation', 'document_parsing', 'vision') and row['output_tokens'] != 0):
            errors.append('invalid_candidate_limits')
        if not _text(row['purpose']) or not _text(row['resource_note']) or not _sources(row['sources']):
            errors.append('invalid_candidate_provenance')
        if visual and (not _weight_files(row['weight_files'], row) or type(row['requires_custom_code']) is not bool):
            errors.append('invalid_exact_weight_files')
        elif not visual and not _artifact(row['artifact']):
            errors.append('invalid_exact_artifact')
    surveillance = profile['surveillance']
    surveillance_keys = {'model_id', 'revision', 'declared_license', 'status', 'reason', 'sources'}
    if (not isinstance(surveillance, list) or len(surveillance) > 16
            or any(not isinstance(row, dict) or set(row) != surveillance_keys
                   or not _model_id(row['model_id']) or not _hex(row['revision'], 40)
                   or row['status'] != 'surveillance_only' or not _text(row['declared_license'])
                   or not _text(row['reason']) or not _sources(row['sources']) for row in surveillance)):
        errors.append('invalid_surveillance')
    return sorted(set(errors))


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ModelProfileError('duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise ModelProfileError('nonfinite_json')


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ModelProfileError('nonfinite_json')
    return parsed


def _load_json(path):
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(MAX_JSON_BYTES + 1)
        if not 0 < len(raw) <= MAX_JSON_BYTES:
            raise ModelProfileError('invalid_json_size')
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite, parse_float=_finite_float)
    except ModelProfileError:
        raise
    except (OSError, ValueError, RecursionError):
        raise ModelProfileError('unreadable_or_invalid_json') from None


def load_profiles(path=DEFAULT_PROFILE_PATH):
    profile = _load_json(path)
    errors = validate_profiles(profile)
    if errors:
        raise ModelProfileError(errors[0])
    return profile


def _validate_visual_input(value):
    if value is None:
        return
    keys = {'kind', 'source_sha256', 'page_count', 'images', 'required_output_tokens'}
    if (not isinstance(value, dict) or set(value) != keys
            or value['kind'] not in ('document_pages', 'images')
            or not _hex(value['source_sha256'], 64)
            or not _integer(value['page_count'], 0, VISUAL_BUDGET_CAPS['max_pages'])
            or not _integer(value['required_output_tokens'], 0, BUDGET_CAPS['max_output_tokens'])
            or not isinstance(value['images'], list)
            or not 1 <= len(value['images']) <= VISUAL_BUDGET_CAPS['max_images']):
        raise ModelProfileError('invalid_visual_input')
    if ((value['kind'] == 'document_pages' and value['page_count'] != len(value['images']))
            or (value['kind'] == 'images' and value['page_count'] != 0)):
        raise ModelProfileError('invalid_visual_page_count')
    for item in value['images']:
        if (not isinstance(item, dict) or set(item) != {'sha256', 'width', 'height'}
                or not _hex(item['sha256'], 64)
                or not _integer(item['width'], 1, MAX_IMAGE_DIMENSION)
                or not _integer(item['height'], 1, MAX_IMAGE_DIMENSION)):
            raise ModelProfileError('invalid_visual_image')
    if sum(item['width'] * item['height'] for item in value['images']) > VISUAL_BUDGET_CAPS['max_pixels']:
        raise ModelProfileError('visual_input_pixel_limit')


def _required_evidence(row):
    if row['kind'] not in VISUAL_KINDS:
        return IDENTITY + RECEIPTS + MEASURES
    fields = VISUAL_IDENTITY + VISUAL_RECEIPTS + MEASURES
    if row['requires_custom_code']:
        fields += ('custom_code_receipt_sha256',)
    if row['kind'] == 'visual_embedding':
        fields += ('index_manifest_sha256', 'index_bytes')
    return fields


def _validate_inputs(profile, requested_roles, budget, evidence, lexical_failed, escalation_requested,
                     visual_input, visual_budget, native_baseline_failed):
    errors = validate_profiles(profile)
    if errors:
        raise ModelProfileError(errors[0])
    roles = LEGACY_ROLES if profile['schema_version'] == 1 else ROLES
    if (not isinstance(requested_roles, (list, tuple)) or not requested_roles
            or any(not isinstance(role, str) or role not in roles for role in requested_roles)
            or len(set(requested_roles)) != len(requested_roles)):
        raise ModelProfileError('invalid_requested_roles')
    if (not isinstance(budget, dict) or set(budget) != set(BUDGET_CAPS)
            or any(not _integer(budget[key], 1, cap) for key, cap in BUDGET_CAPS.items())):
        raise ModelProfileError('invalid_budget')
    if (type(lexical_failed) is not bool or type(escalation_requested) is not bool
            or type(native_baseline_failed) is not bool):
        raise ModelProfileError('invalid_stage_selection')
    _validate_visual_input(visual_input)
    if visual_budget is not None and (not isinstance(visual_budget, dict)
            or set(visual_budget) != set(VISUAL_BUDGET_CAPS)
            or any(not _integer(visual_budget[key], 1, cap) for key, cap in VISUAL_BUDGET_CAPS.items())):
        raise ModelProfileError('invalid_visual_budget')
    candidates = {row['id']: row for row in profile['candidates']}
    if not isinstance(evidence, dict) or not evidence.keys() <= candidates.keys():
        raise ModelProfileError('invalid_evidence_candidate')
    for identifier, row in evidence.items():
        fields = frozenset(_required_evidence(candidates[identifier])) | {'hardware_qualified'}
        if not isinstance(row, dict) or not row.keys() <= fields:
            raise ModelProfileError('invalid_evidence_shape')
        for key, value in row.items():
            if value is None:
                continue
            if key.endswith('_sha256') and not _hex(value, 64):
                raise ModelProfileError('invalid_evidence_digest')
            if key in MEASURES + ('index_bytes',) and not _integer(value, 0 if key == 'output_tokens' else 1, 10**15):
                raise ModelProfileError('invalid_resource_evidence')
            if key == 'hardware_qualified' and type(value) is not bool:
                raise ModelProfileError('invalid_hardware_evidence')
            if key in ('model_id', 'revision', 'role', 'admission_role', 'runtime') and not _text(value):
                raise ModelProfileError('invalid_identity_evidence')


def _visual_holds(row, observed, visual_input, visual_budget, native_baseline_failed, limits):
    holds = []
    if not native_baseline_failed:
        holds.append('native_baseline_not_exhausted')
    if visual_input is None:
        holds.append('visual_input_missing')
    else:
        if row['kind'] in ('document_parsing', 'visual_embedding') and visual_input['kind'] != 'document_pages':
            holds.append('visual_input_kind_mismatch')
        if visual_input['required_output_tokens'] > limits['output_tokens']:
            holds.append('visual_output_budget')
    if visual_budget is None:
        holds.append('visual_budget_missing')
    else:
        if visual_input is not None:
            counts = {'max_pages': (visual_input['page_count'], 'page_budget'),
                      'max_images': (len(visual_input['images']), 'image_budget'),
                      'max_pixels': (sum(item['width'] * item['height'] for item in visual_input['images']), 'pixel_budget')}
            holds.extend(hold for key, (count, hold) in counts.items() if count > visual_budget[key])
        if (row['kind'] == 'visual_embedding' and observed.get('index_bytes') is not None
                and observed['index_bytes'] > visual_budget['max_index_bytes']):
            holds.append('index_budget')
    return holds


def plan_models(profile, *, requested_roles, budget, evidence=None,
                lexical_failed=False, escalation_requested=False,
                visual_input=None, visual_budget=None, native_baseline_failed=False):
    """Plan candidates for independent synthetic review, never model execution.

    Resource ceilings apply to each sequential candidate, including its runtime
    overhead. Weight metadata is separate from the full tokenizer, processor,
    custom-code and runtime asset closure. Receipt hashes and visual descriptors
    are documentary inputs, not authenticated measurements or native outcomes.
    No images are read, pages truncated, models invoked, or outputs accepted as
    merge evidence. Existing independent asset/runtime/admission gates apply.
    """
    evidence = {} if evidence is None else evidence
    _validate_inputs(profile, requested_roles, budget, evidence, lexical_failed, escalation_requested,
                     visual_input, visual_budget, native_baseline_failed)
    profile_sha256 = digest(profile)
    result, selected = [], []
    order = {role: index for index, role in enumerate(requested_roles)}
    candidates = [row for row in profile['candidates'] if row['roles'][0] in order]
    for row in sorted(candidates, key=lambda item: (order[item['roles'][0]], item['priority'], item['id'])):
        observed = evidence.get(row['id'], {})
        visual = row['kind'] in VISUAL_KINDS
        artifact = row.get('artifact')
        weights = row.get('weight_files')
        limits = {'context_tokens': min(budget['max_context_tokens'], row['context_tokens']),
                  'output_tokens': min(budget['max_output_tokens'], row['output_tokens'])}
        holds = []
        if visual and weights is None:
            holds.append('exact_weight_files_missing')
        elif visual and sum(item['bytes'] for item in weights) > budget['max_artifact_bytes']:
            holds.append('artifact_budget')
        elif not visual and artifact is None:
            holds.append('exact_artifact_missing')
        elif not visual and artifact['bytes'] > budget['max_artifact_bytes']:
            holds.append('artifact_budget')
        if visual:
            holds.extend(_visual_holds(row, observed, visual_input, visual_budget, native_baseline_failed, limits))
        if row['tier'] == 'optional_retrieval' and not lexical_failed:
            holds.append('lexical_baseline_not_exhausted')
        if row['tier'] == 'hardware_gated_escalation':
            if not escalation_requested:
                holds.append('escalation_not_requested')
            if observed.get('hardware_qualified') is not True:
                holds.append('hardware_qualification_missing')
        expected = {'profile_sha256': profile_sha256, 'model_id': row['model_id'], 'revision': row['revision'],
                    'role': row['roles'][0], 'runtime': row['intended_runtime']}
        if visual:
            expected.update(admission_role=ADMISSION_ROLES[row['roles'][0]],
                            weight_manifest_sha256=digest(weights) if weights is not None else None,
                            visual_input_sha256=digest(visual_input) if visual_input is not None else None)
        else:
            expected['artifact_sha256'] = artifact['sha256'] if artifact else None
        for key in _required_evidence(row):
            if observed.get(key) is None:
                holds.append('missing_' + key)
            elif key in expected and observed[key] != expected[key]:
                holds.append('mismatch_' + key)
        if observed.get('peak_memory_bytes', 0) is not None and observed.get('peak_memory_bytes', 0) > budget['max_memory_bytes']:
            holds.append('memory_budget')
        if observed.get('latency_ms', 0) is not None and observed.get('latency_ms', 0) > budget['max_latency_ms']:
            holds.append('latency_budget')
        for key in ('context_tokens', 'output_tokens'):
            if observed.get(key) is not None and observed[key] < limits[key]:
                holds.append(key.removesuffix('_tokens') + '_evidence_insufficient')
        if not holds and len(selected) >= budget['max_candidates']:
            holds.append('candidate_count_budget')
        if not holds:
            selected.append(row['id'])
        item = {'id': row['id'], 'model_id': row['model_id'], 'revision': row['revision'],
                'role': row['roles'][0], 'tier': row['tier'], 'intended_runtime': row['intended_runtime'],
                'limits': limits, 'status': 'held' if holds else 'candidate_for_independent_review',
                'holds': sorted(set(holds)), 'admission_status': 'not_admitted',
                'evidence_authenticated': False, 'authority': dict(AUTHORITY)}
        if visual:
            item.update(weight_files=copy.deepcopy(weights), requires_custom_code=row['requires_custom_code'],
                        weight_bytes=sum(file['bytes'] for file in weights) if weights is not None else None,
                        weight_manifest_sha256=expected['weight_manifest_sha256'])
        else:
            item['artifact'] = copy.deepcopy(artifact)
        if profile['schema_version'] == 2:
            item['admission_role'] = ADMISSION_ROLES[row['roles'][0]]
        result.append(item)
    plan = {'schema_version': profile['schema_version'], 'scope': 'synthetic', 'profile_sha256': profile_sha256,
            'baselines': copy.deepcopy(profile['baselines']), 'budget': dict(budget),
            'resource_accounting': 'per_candidate_sequential', 'candidates': result,
            'selected_candidates': selected, 'evidence_authenticated': False,
            'authority': dict(AUTHORITY)}
    if profile['schema_version'] == 2:
        plan.update(visual_input=copy.deepcopy(visual_input), visual_budget=copy.deepcopy(visual_budget),
                    native_baseline_failed=native_baseline_failed)
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, default=DEFAULT_PROFILE_PATH)
    parser.add_argument('--roles', nargs='+', choices=sorted(ROLES), default=['coding'])
    parser.add_argument('--budget', type=Path, required=True, help='Local JSON resource budget')
    parser.add_argument('--evidence', type=Path, help='Optional local documentary receipt identifiers')
    parser.add_argument('--visual-input', type=Path, help='Typed synthetic visual-input JSON descriptor; no image bytes are read')
    parser.add_argument('--visual-budget', type=Path, help='Separate page/image/pixel/index JSON ceilings')
    parser.add_argument('--native-baseline-failed', action='store_true', help='Caller-reported native visual baseline failure; not authenticated evidence')
    parser.add_argument('--lexical-failed', action='store_true')
    parser.add_argument('--escalation-requested', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = plan_models(load_profiles(args.profile), requested_roles=args.roles,
                             budget=_load_json(args.budget),
                             evidence=_load_json(args.evidence) if args.evidence else None,
                             lexical_failed=args.lexical_failed, escalation_requested=args.escalation_requested,
                             visual_input=_load_json(args.visual_input) if args.visual_input else None,
                             visual_budget=_load_json(args.visual_budget) if args.visual_budget else None,
                             native_baseline_failed=args.native_baseline_failed)
    except ModelProfileError as exc:
        print(json.dumps({'error': str(exc), 'authority': AUTHORITY}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0  # Successful planning is not model qualification; inspect candidate holds.


if __name__ == '__main__':
    raise SystemExit(main())
