"""Read-only synthetic fallback verification using an independently provisioned bootstrap.

The caller must provision this adapter, the trusted launcher and runtime outside
the failing primary path, independently authenticate their source and the
catalogue, and retain exclusive access to the candidate installation. Checking
on-disk bootstrap bytes cannot authenticate already executing Python. This
adapter only selects an integrity-consistent fixture; it does not execute any
retained payload, inspect the failing primary, authenticate evidence, or dispatch.
"""

import hashlib
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re

import merge_conflict_launch as launch

MAX_CATALOGUE_BYTES = 16 * 1024
MAX_QUALIFICATION_BYTES = 128 * 1024
MAX_OBSERVATION_AGE = timedelta(minutes=10)
CATALOGUE_FIELDS = frozenset(('schema_version', 'scope', 'policy_sha256',
                              'runtime_contract_sha256', 'bootstrap_sha256',
                              'current', 'previous'))
SLOT_FIELDS = frozenset(('revision', 'tree', 'manifest_sha256', 'qualification_sha256',
                         'state', 'valid_until'))
REQUIRED_CHECKS = frozenset((
    'batch_two_candidates', 'batch_both_intents_preserved',
    'batch_grants_no_authority', 'batch_two_trees_assembled',
    'batch_full_tree_verified', 'batch_assembly_tree_bound',
    'batch_verification_grants_no_authority', 'batch_repeat_output_refused',
    'batch_mixed_hold_accounted', 'batch_refs_unchanged',
    'native_conflict_observed', 'preview_did_not_mutate_refs',
    'candidate_input_binding', 'both_intents_preserved',
    'proposal_grants_no_authority', 'candidate_uses_verified_tree',
    'candidate_parents_bound', 'transaction_applied',
    'main_unchanged', 'transaction_preserves_nonconflicting_files',
    'repeat_apply_refused', 'rollback_restored_tree',
    'stale_compensation_refused', 'stale_base_refused',
))


class RecoveryHold(ValueError):
    """Fixed reason only; never emit local paths or untrusted receipt content."""


def _require(condition, reason):
    if not condition:
        raise RecoveryHold(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _time(value):
    _require(type(value) is str and re.fullmatch(
        r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value) is not None,
        'invalid_timestamp')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        raise RecoveryHold('invalid_timestamp') from None


def _pinned_json(raw, expected, maximum):
    _require(type(raw) is bytes and 0 < len(raw) <= maximum
             and launch._hex(expected, 64) and _sha(raw) == expected,
             'pinned_bytes_mismatch')
    value = launch._json(raw)
    _require(type(value) is dict, 'invalid_pinned_document')
    return value


def _catalogue(raw, expected, policy, runtime, now):
    value = _pinned_json(raw, expected, MAX_CATALOGUE_BYTES)
    _require(set(value) == CATALOGUE_FIELDS
             and type(value['schema_version']) is int and value['schema_version'] == 1
             and value['scope'] == 'synthetic'
             and launch._canonical(value) + b'\n' == raw
             and launch._hex(policy, 64) and value['policy_sha256'] == policy
             and launch._hex(runtime, 64) and value['runtime_contract_sha256'] == runtime
             and launch._hex(value['bootstrap_sha256'], 64), 'invalid_catalogue')
    for slot in ('current', 'previous'):
        item = value[slot]
        _require(type(item) is dict and set(item) == SLOT_FIELDS
                 and all(launch._hex(item[key], 40) for key in ('revision', 'tree'))
                 and all(launch._hex(item[key], 64)
                         for key in ('manifest_sha256', 'qualification_sha256')),
                 'invalid_catalogue_slot')
        # Revocation of either slot is an explicit hold, not a fallback trigger.
        _require(item['state'] == 'qualified' and now < _time(item['valid_until']),
                 'catalogue_slot_unqualified')
    current, previous = value['current'], value['previous']
    _require(current['revision'] != previous['revision']
             and current['manifest_sha256'] != previous['manifest_sha256']
             and current['qualification_sha256'] != previous['qualification_sha256'],
             'duplicate_catalogue_slot')
    return value


def _bootstrap(previous_root, expected):
    root = launch._path(previous_root)
    adapter = launch._path(Path(__file__).absolute())
    verifier = launch._path(Path(launch.__file__).absolute())
    _require(not adapter.is_relative_to(root) and not verifier.is_relative_to(root),
             'bootstrap_inside_candidate')
    directory = launch._directory(verifier.parent)
    try:
        raw = launch._read(directory, verifier.name, launch.MAX_FILE_BYTES, private=False)
    finally:
        os.close(directory)
    _require(_sha(raw) == expected, 'bootstrap_pin_mismatch')
    return root


def _qualification(raw, slot, manifest):
    report = _pinned_json(raw, slot['qualification_sha256'], MAX_QUALIFICATION_BYTES)
    _require(type(report.get('schema_version')) is int and report['schema_version'] == 1
             and report.get('scope') == 'synthetic_disposable_local_git'
             and report.get('source_revision') == slot['revision']
             and report.get('installation_manifest_sha256') == slot['manifest_sha256']
             and all(report.get(key) is True for key in
                     ('source_bytes_match_revision', 'passed', 'installed_form_verified',
                      'installation_released'))
             and all(report.get(key) is False for key in
                     ('write_authorized', 'merge_authorized', 'remote_canary_verified',
                      'model_inference_executed'))
             and type(report.get('installation_payload_files')) is int
             and report['installation_payload_files'] == len(launch.PAYLOAD_PATHS)
             and type(report.get('installed_batch_invocations')) is int
             and report['installed_batch_invocations'] == 3
             and type(report.get('installed_assembly_invocations')) is int
             and report['installed_assembly_invocations'] == 2,
             'qualification_claims_mismatch')
    checks = report.get('checks')
    _require(type(checks) is dict and REQUIRED_CHECKS <= set(checks)
             and len(checks) <= 64
             and all(type(key) is str and re.fullmatch(r'[a-z0-9_]{1,100}', key)
                     and value is True for key, value in checks.items()),
             'qualification_checks_mismatch')
    sources = report.get('source_sha256')
    _require(type(sources) is dict and len(sources) <= 64
             and sources.get('scripts/merge_conflict_install.py') == manifest['installer_sha256']
             and all(sources.get(path) == record['sha256']
                     for path, record in manifest['files'].items())
             and report.get('installation_runtime_binary_sha256') ==
                 {name: record['sha256'] for name, record in manifest['runtime'].items()},
             'qualification_source_or_runtime_mismatch')


def verify_fallback(*, catalogue_bytes, expected_catalogue_sha256,
                    expected_policy_sha256, expected_runtime_contract_sha256,
                    previous_root, qualification_bytes, health, now, scope):
    """Verify retained installation bytes on a confirmed synthetic failure.

    All context is independently supplied by the caller, not obtained from the
    failing primary. This is not an authenticated host-health check, a runtime
    qualification, or a permission decision. No stale/disabled/unknown status
    selects a fallback; the future watchdog must qualify heartbeat grace first.
    """
    result = {'schema_version': 1, 'scope': 'synthetic', 'disposition': 'hold',
              'reason': 'recovery_unavailable', 'selected_revision': None,
              'manifest_sha256': None, 'evidence_authenticated': False,
              'runtime_qualified': False, 'execute_authorized': False,
              'inference_authorized': False, 'write_authorized': False,
              'merge_authorized': False}
    try:
        _require(scope == 'synthetic', 'unsupported_scope')
        current_time = _time(now)
        catalogue = _catalogue(catalogue_bytes, expected_catalogue_sha256,
                               expected_policy_sha256, expected_runtime_contract_sha256,
                               current_time)
        _require(type(health) is dict and set(health) == {'revision', 'status', 'observed_at'}
                 and health['revision'] == catalogue['current']['revision'],
                 'invalid_health_identity')
        observed = _time(health['observed_at'])
        _require(current_time - MAX_OBSERVATION_AGE <= observed <= current_time,
                 'health_evidence_not_fresh')
        if health['status'] == 'healthy':
            return dict(result, disposition='healthy', reason='no_recovery_needed')
        _require(health['status'] == 'failed', 'health_not_confirmed_failure')
        slot = catalogue['previous']
        root = _bootstrap(previous_root, catalogue['bootstrap_sha256'])
        manifest, payloads = launch.verify_installation(root, slot['manifest_sha256'])
        _require(manifest['source_revision'] == slot['revision']
                 and manifest['source_tree'] == slot['tree'], 'package_identity_mismatch')
        _qualification(qualification_bytes, slot, manifest)
        # Payloads were verified as bounded bytes by the existing verifier.
        # Never load, run or return them.
        return dict(result, disposition='verified_fixture_fallback', reason='fixture_integrity_passed',
                    selected_revision=slot['revision'], manifest_sha256=slot['manifest_sha256'])
    except RecoveryHold as error:
        return dict(result, reason=str(error))
    except (launch.InstallError, OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return result
