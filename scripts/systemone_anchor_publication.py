"""Synthetic external anchor publication proposal; no Git writer or dispatch authority.

A trusted caller must retain the actual external ref/checkpoint and unique
attempt identity independently. Git object identity is not an attestation or
proof of provider-side protection. All results remain fixture-only.
"""

import hashlib
import json
import re
from datetime import datetime

CHECKPOINT_KEYS = {'schema_version', 'scope', 'ledger_id', 'sequence', 'predecessor_sha256',
                   'captured_at', 'inventory_sha256', 'campaign_count', 'operation_count'}
ANCHOR_CONTEXT = ('ledger_id', 'sequence', 'predecessor_sha256', 'captured_at')
DENIED = ('inference_authorized', 'write_authorized', 'admission_authorized', 'reservation_released',
          'retry_authorized', 'latest_anchor_verified', 'storage_identity_verified',
          'provider_cas_qualified', 'model_executed')
TRANSITION_DENIED = tuple(k for k in DENIED if k != 'provider_cas_qualified')
PLAN_KEYS = {'schema_version', 'scope', 'disposition', 'local_checkpoint_match',
             'expected_old_commit', 'prior_checkpoint_sha256', 'next_checkpoint_sha256',
             'next_checkpoint_json', 'operation_key', 'attempt_id', 'candidate_tree_sha',
             'candidate_commit_sha', 'candidate_commit_text', 'plan_sha256', *DENIED}


class AnchorHold(ValueError):
    """Fixed diagnostic; never output untrusted source or provider contents."""


def _require(condition, reason):
    if not condition:
        raise AnchorHold(reason)


def _report(disposition='hold', **extra):
    return {'schema_version': 1, 'scope': 'synthetic_anchor_publication',
            'disposition': disposition, **dict.fromkeys(DENIED, False), **extra}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _hex(value, size):
    return type(value) is str and re.fullmatch(f'[0-9a-f]{{{size}}}', value) is not None


def _oid(kind, raw):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def _clock(value):
    _require(type(value) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value),
             'checkpoint_clock')
    return datetime.fromisoformat(value)


def _checkpoint(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= 4096, 'checkpoint_size')
    value = json.loads(raw.decode('ascii'))
    _require(type(value) is dict and set(value) == CHECKPOINT_KEYS and _canonical(value) == raw,
             'checkpoint_encoding')
    _require(type(value['schema_version']) is int and value['schema_version'] == 1
             and value['scope'] == 'synthetic_trial_checkpoint'
             and all(_hex(value[k], 64) for k in ('ledger_id', 'inventory_sha256'))
             and type(value['sequence']) is int and 0 < value['sequence'] < 2**63
             and ((value['sequence'] == 1 and value['predecessor_sha256'] is None)
                  or (value['sequence'] > 1 and _hex(value['predecessor_sha256'], 64)))
             and type(value['campaign_count']) is int and 0 < value['campaign_count'] <= 256
             and type(value['operation_count']) is int
             and value['campaign_count'] <= value['operation_count'] <= 4 * value['campaign_count'],
             'checkpoint_shape')
    _clock(value['captured_at'])
    return value


def _tree(raw):
    return _oid('tree', b'100644 checkpoint.json\0' + bytes.fromhex(_oid('blob', raw)))


def _old_commit(raw, expected, checkpoint_raw, sequence):
    _require(type(raw) is bytes and 0 < len(raw) <= 8192 and _oid('commit', raw) == expected,
             'predecessor_commit_identity')
    header, sep, _ = raw.partition(b'\n\n')
    lines = header.split(b'\n')
    parents = [line[7:] for line in lines if line.startswith(b'parent ')]
    _require(bool(sep) and lines[0] == b'tree ' + _tree(checkpoint_raw).encode('ascii')
             and len(parents) == (0 if sequence == 1 else 1)
             and all(re.fullmatch(b'[0-9a-f]{40}', parent) for parent in parents),
             'predecessor_tree_or_parent')


def _git_candidate(raw, previous, attempt, operation):
    checkpoint = _checkpoint(raw)
    tree = _tree(raw)
    clock = int(_clock(checkpoint['captured_at']).timestamp())
    identity = f'Fixture <fixture@example.invalid> {clock} +0000'
    commit = (f'tree {tree}\nparent {previous}\nauthor {identity}\ncommitter {identity}\n\n'
              f'Synthetic System One anchor {attempt}\nOperation {operation}\n').encode('ascii')
    return {'candidate_tree_sha': tree, 'candidate_commit_sha': _oid('commit', commit),
            'candidate_commit_text': commit.decode('ascii')}


def _seal(plan):
    plan = {k: v for k, v in plan.items() if k != 'plan_sha256'}
    return {**plan, 'plan_sha256': _digest(_canonical(plan))}


def build_candidate(*, previous_raw, previous_commit_raw, expected_previous_sha256,
                    expected_old_commit, observed_old_commit, transition,
                    expected_operation_key, attempt_id):
    """Build only exact candidate Git bytes; local checkpoint still unchecked."""
    try:
        old = _checkpoint(previous_raw)
        _require(_hex(expected_previous_sha256, 64) and _digest(previous_raw) == expected_previous_sha256
                 and _hex(expected_old_commit, 40) and expected_old_commit != '0' * 40
                 and observed_old_commit == expected_old_commit, 'predecessor_mismatch')
        _old_commit(previous_commit_raw, expected_old_commit, previous_raw, old['sequence'])
        _require(_hex(expected_operation_key, 64) and _hex(attempt_id, 64) and attempt_id != '0' * 64
                 and type(transition) is dict and transition.get('scope') == 'synthetic'
                 and transition.get('disposition') in ('consumed_fixture', 'fixture_valid', 'fixture_held')
                 and all(transition.get(k) is False for k in TRANSITION_DENIED)
                 and transition.get('external_anchor_update_required') is True
                 and transition.get('operation_key') == expected_operation_key
                 and transition.get('anchor_before_sha256') == expected_previous_sha256,
                 'transition_identity')
        text = transition.get('next_checkpoint_json')
        _require(type(text) is str and len(text) <= 4096, 'successor_size')
        raw = text.encode('ascii')
        new = _checkpoint(raw)
        _require(_digest(raw) == transition.get('next_checkpoint_sha256')
                 and new['ledger_id'] == old['ledger_id'] and new['sequence'] == old['sequence'] + 1
                 and new['predecessor_sha256'] == expected_previous_sha256
                 and _clock(new['captured_at']) >= _clock(old['captured_at'])
                 and new['inventory_sha256'] != old['inventory_sha256']
                 and all(new[k] == old[k] for k in ('campaign_count', 'operation_count')),
                 'successor_mismatch')
        return _seal(_report('publication_candidate', local_checkpoint_match=False,
                             expected_old_commit=expected_old_commit,
                             prior_checkpoint_sha256=expected_previous_sha256,
                             next_checkpoint_sha256=_digest(raw), next_checkpoint_json=text,
                             operation_key=expected_operation_key, attempt_id=attempt_id,
                             **_git_candidate(raw, expected_old_commit, attempt_id, expected_operation_key)))
    except AnchorHold as error:
        return _report(reason=str(error))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return _report(reason='candidate_invalid')


def prepare_publication(database, **context):
    """Require an actual read-only comparison to the current local ledger."""
    proposal = build_candidate(**context)
    if proposal['disposition'] != 'publication_candidate':
        return proposal
    try:
        from systemone_trial_checkpoint import compare_checkpoint
        raw = proposal['next_checkpoint_json'].encode('ascii')
        parsed = _checkpoint(raw)
        observed = compare_checkpoint(database, raw,
                                      expected_checkpoint_sha256=proposal['next_checkpoint_sha256'],
                                      **{k: parsed[k] for k in ANCHOR_CONTEXT})
        _require(observed.get('disposition') == 'checkpoint_matches'
                 and observed.get('checkpoint_sha256') == proposal['next_checkpoint_sha256']
                 and observed.get('latest_anchor_verified') is False
                 and observed.get('inference_authorized') is False, 'local_checkpoint_mismatch')
        return _seal({**proposal, 'local_checkpoint_match': True})
    except AnchorHold as error:
        return _report(reason=str(error))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, ImportError, OverflowError, RecursionError):
        return _report(reason='local_checkpoint_unavailable')


def inspect_publication(proposal, *, expected_plan_sha256, acknowledgement, observed_commit,
                        commit_raw, checkpoint_raw):
    """Require exact own-attempt acknowledgement and readback; never authorize retry."""
    try:
        _require(type(proposal) is dict and set(proposal) == PLAN_KEYS
                 and proposal['scope'] == 'synthetic_anchor_publication'
                 and proposal['disposition'] == 'publication_candidate'
                 and type(proposal['schema_version']) is int and proposal['schema_version'] == 1
                 and proposal['local_checkpoint_match'] is True
                 and all(proposal[k] is False for k in DENIED), 'publication_not_prepared')
        _require(type(proposal['next_checkpoint_json']) is str and len(proposal['next_checkpoint_json']) <= 4096
                 and type(proposal['candidate_commit_text']) is str and len(proposal['candidate_commit_text']) <= 8192
                 and _hex(proposal['expected_old_commit'], 40)
                 and all(_hex(proposal[k], 64) for k in ('operation_key', 'attempt_id', 'prior_checkpoint_sha256',
                                                        'next_checkpoint_sha256', 'plan_sha256'))
                 and all(_hex(proposal[k], 40) for k in ('candidate_tree_sha', 'candidate_commit_sha')),
                 'publication_shape')
        _require(_hex(expected_plan_sha256, 64) and _seal(proposal)['plan_sha256'] ==
                 proposal['plan_sha256'] == expected_plan_sha256, 'publication_digest')
        raw = proposal['next_checkpoint_json'].encode('ascii')
        checkpoint = _checkpoint(raw)
        _require(_digest(raw) == proposal['next_checkpoint_sha256']
                 and checkpoint['predecessor_sha256'] == proposal['prior_checkpoint_sha256']
                 and all(proposal[k] == v for k, v in _git_candidate(
                     raw, proposal['expected_old_commit'], proposal['attempt_id'], proposal['operation_key']).items()),
                 'publication_candidate_mismatch')
        _require(type(acknowledgement) is dict and acknowledgement == {
            k: proposal[k] for k in ('attempt_id', 'expected_old_commit', 'candidate_commit_sha')},
            'publication_acknowledgement_unverified')
        _require(observed_commit == proposal['candidate_commit_sha']
                 and type(commit_raw) is bytes and commit_raw == proposal['candidate_commit_text'].encode('ascii')
                 and type(checkpoint_raw) is bytes and checkpoint_raw == raw,
                 'publication_readback_mismatch')
        return _report('fixture_publication_observed', plan_sha256=expected_plan_sha256,
                       candidate_commit_sha=observed_commit,
                       checkpoint_sha256=proposal['next_checkpoint_sha256'])
    except AnchorHold as error:
        return _report(reason=str(error))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return _report(reason='publication_unverified')
