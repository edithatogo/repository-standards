"""Validate local model candidates and produce a bounded, non-executing review plan.

Public metadata and caller-supplied receipt identifiers are not authenticated
evidence. This module never acquires assets, imports inference engines, launches
processes, promotes a model, writes a patch or grants merge authority.
"""

import argparse
import copy
import hashlib
import json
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
         'code_generation': ('coding', {'llama.cpp', 'vllm_local'})}
TIERS = {'text_nli': {'historical_diagnostic', 'challenger'},
         'embedding': {'optional_retrieval'}, 'reranking': {'optional_retrieval'},
         'code_generation': {'cheap_baseline', 'default_benchmark_candidate',
                             'challenger', 'hardware_gated_escalation'}}
ROLES = frozenset(value[0] for value in KINDS.values())
BASELINES = ('git_three_way', 'structured_json', 'lexical_symbol_search')
BUDGET_CAPS = {'max_artifact_bytes': 256_000_000_000, 'max_memory_bytes': 512_000_000_000,
               'max_context_tokens': 32768, 'max_output_tokens': 4096,
               'max_latency_ms': 600_000, 'max_candidates': 8}
RECEIPTS = ('asset_manifest_sha256', 'rights_receipt_sha256',
            'runtime_receipt_sha256', 'resource_receipt_sha256')
IDENTITY = ('profile_sha256', 'model_id', 'revision', 'role', 'runtime', 'artifact_sha256')
MEASURES = ('peak_memory_bytes', 'latency_ms', 'context_tokens', 'output_tokens')
EVIDENCE_KEYS = frozenset(IDENTITY + RECEIPTS + MEASURES + ('hardware_qualified',))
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
    if (not isinstance(name, str) or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', name) is None
            or any(part in ('', '.', '..') for part in name.split('/'))):
        return False
    return (_model_id(value['model_id']) and _hex(value['revision'], 40)
            and _hex(value['sha256'], 64) and _integer(value['bytes'], 1, BUDGET_CAPS['max_artifact_bytes'])
            and value['hash_origin'] in ('provider_metadata', 'existing_repository_pin')
            and value['local_verification_performed_here'] is False
            and value['source_url'] == (f"https://huggingface.co/{value['model_id']}/blob/"
                                        f"{value['revision']}/{name}"))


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
    if (type(profile['schema_version']) is not int or profile['schema_version'] != 1
            or profile['policy_id'] != 'merge_conflict_candidates_v1' or profile['scope'] != 'synthetic'):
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
        if not isinstance(row, dict) or set(row) != row_keys:
            errors.append('invalid_candidate_shape')
            continue
        candidate_id = row['id']
        if (not isinstance(candidate_id, str) or re.fullmatch(r'[a-z][a-z0-9_]{0,63}', candidate_id) is None
                or candidate_id in ids):
            errors.append('invalid_candidate_id')
        else:
            ids.add(candidate_id)
        kind = row['kind']
        if not isinstance(kind, str) or kind not in KINDS:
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
                or kind != 'code_generation' and row['output_tokens'] != 0):
            errors.append('invalid_candidate_limits')
        if not _text(row['purpose']) or not _text(row['resource_note']) or not _sources(row['sources']):
            errors.append('invalid_candidate_provenance')
        if not _artifact(row['artifact']):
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


def _load_json(path):
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(MAX_JSON_BYTES + 1)
        if not 0 < len(raw) <= MAX_JSON_BYTES:
            raise ModelProfileError('invalid_json_size')
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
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


def _validate_inputs(profile, requested_roles, budget, evidence, lexical_failed, escalation_requested):
    errors = validate_profiles(profile)
    if errors:
        raise ModelProfileError(errors[0])
    if (not isinstance(requested_roles, (list, tuple)) or not requested_roles
            or any(not isinstance(role, str) or role not in ROLES for role in requested_roles)
            or len(set(requested_roles)) != len(requested_roles)):
        raise ModelProfileError('invalid_requested_roles')
    if (not isinstance(budget, dict) or set(budget) != set(BUDGET_CAPS)
            or any(not _integer(budget[key], 1, cap) for key, cap in BUDGET_CAPS.items())):
        raise ModelProfileError('invalid_budget')
    if type(lexical_failed) is not bool or type(escalation_requested) is not bool:
        raise ModelProfileError('invalid_stage_selection')
    ids = {row['id'] for row in profile['candidates']}
    if not isinstance(evidence, dict) or not evidence.keys() <= ids:
        raise ModelProfileError('invalid_evidence_candidate')
    for row in evidence.values():
        if not isinstance(row, dict) or not row.keys() <= EVIDENCE_KEYS:
            raise ModelProfileError('invalid_evidence_shape')
        for key, value in row.items():
            if value is None:
                continue
            if key.endswith('_sha256') and not _hex(value, 64):
                raise ModelProfileError('invalid_evidence_digest')
            if key in MEASURES and not _integer(value, 0 if key == 'output_tokens' else 1, 10**15):
                raise ModelProfileError('invalid_resource_evidence')
            if key == 'hardware_qualified' and type(value) is not bool:
                raise ModelProfileError('invalid_hardware_evidence')
            if key in ('model_id', 'revision', 'role', 'runtime') and not _text(value):
                raise ModelProfileError('invalid_identity_evidence')


def plan_models(profile, *, requested_roles, budget, evidence=None,
                lexical_failed=False, escalation_requested=False):
    """Plan candidates for independent synthetic review, never model execution.

    Resource ceilings apply to each sequential candidate, including its runtime
    overhead. Receipts are documentary inputs; callers must authenticate them in
    the existing asset/rights/runtime/role-admission gates before any execution.
    """
    evidence = {} if evidence is None else evidence
    _validate_inputs(profile, requested_roles, budget, evidence, lexical_failed, escalation_requested)
    profile_sha256 = digest(profile)
    result, selected = [], []
    order = {role: index for index, role in enumerate(requested_roles)}
    candidates = [row for row in profile['candidates'] if row['roles'][0] in order]
    for row in sorted(candidates, key=lambda item: (order[item['roles'][0]], item['priority'], item['id'])):
        observed = evidence.get(row['id'], {})
        artifact = row['artifact']
        limits = {'context_tokens': min(budget['max_context_tokens'], row['context_tokens']),
                  'output_tokens': min(budget['max_output_tokens'], row['output_tokens'])}
        holds = []
        if artifact is None:
            holds.append('exact_artifact_missing')
        elif artifact['bytes'] > budget['max_artifact_bytes']:
            holds.append('artifact_budget')
        if row['tier'] == 'optional_retrieval' and not lexical_failed:
            holds.append('lexical_baseline_not_exhausted')
        if row['tier'] == 'hardware_gated_escalation':
            if not escalation_requested:
                holds.append('escalation_not_requested')
            if observed.get('hardware_qualified') is not True:
                holds.append('hardware_qualification_missing')
        expected = {'profile_sha256': profile_sha256, 'model_id': row['model_id'], 'revision': row['revision'],
                    'role': row['roles'][0], 'runtime': row['intended_runtime'],
                    'artifact_sha256': artifact['sha256'] if artifact else None}
        for key in IDENTITY + RECEIPTS + MEASURES:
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
        result.append({'id': row['id'], 'model_id': row['model_id'], 'revision': row['revision'],
                       'role': row['roles'][0], 'tier': row['tier'], 'intended_runtime': row['intended_runtime'],
                       'limits': limits, 'artifact': copy.deepcopy(artifact),
                       'status': 'held' if holds else 'candidate_for_independent_review',
                       'holds': sorted(set(holds)), 'admission_status': 'not_admitted',
                       'evidence_authenticated': False, 'authority': dict(AUTHORITY)})
    return {'schema_version': 1, 'scope': 'synthetic', 'profile_sha256': profile_sha256,
            'baselines': copy.deepcopy(profile['baselines']), 'budget': dict(budget),
            'resource_accounting': 'per_candidate_sequential', 'candidates': result,
            'selected_candidates': selected, 'evidence_authenticated': False,
            'authority': dict(AUTHORITY)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, default=DEFAULT_PROFILE_PATH)
    parser.add_argument('--roles', nargs='+', choices=sorted(ROLES), default=['coding'])
    parser.add_argument('--budget', type=Path, required=True, help='Local JSON resource budget')
    parser.add_argument('--evidence', type=Path, help='Optional local documentary receipt identifiers')
    parser.add_argument('--lexical-failed', action='store_true')
    parser.add_argument('--escalation-requested', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = plan_models(load_profiles(args.profile), requested_roles=args.roles,
                             budget=_load_json(args.budget),
                             evidence=_load_json(args.evidence) if args.evidence else None,
                             lexical_failed=args.lexical_failed, escalation_requested=args.escalation_requested)
    except ModelProfileError as exc:
        print(json.dumps({'error': str(exc), 'authority': AUTHORITY}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0  # Successful planning is not model qualification; inspect candidate holds.


if __name__ == '__main__':
    raise SystemExit(main())
