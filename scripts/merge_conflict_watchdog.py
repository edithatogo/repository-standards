"""Independent watchdog fixture classification; no provider I/O or recovery dispatch.

The future host must independently authenticate and freshly acquire the expected
identity, complete latest-run inventory, native status, heartbeat, administrative
state and permissions. Caller-supplied decoded fixtures do not prove any of them.
Do not use this module to acquire credentials, execute packages or authorize work.
"""

from datetime import datetime, timedelta, timezone
import re

MAX_AGE = timedelta(minutes=10)
MIN_CONFIRMATION_GAP = timedelta(seconds=60)
MAX_OBSERVATIONS = 2
IDENTITY_FIELDS = frozenset(('repository_id', 'workflow_id', 'revision', 'ref',
                             'workflow_sha256', 'policy_sha256', 'event'))
OBSERVATION_FIELDS = frozenset(('identity', 'observed_at', 'provider',
                                'administrative_state', 'trust', 'permission',
                                'watchdog', 'run', 'heartbeat'))
RUN_FIELDS = frozenset(('id', 'attempt', 'status', 'conclusion', 'updated_at', 'jobs'))
HEARTBEAT_FIELDS = frozenset(('identity', 'run_id', 'attempt', 'verified_at', 'result'))
PENDING = ('queued', 'in_progress', 'pending', 'requested', 'waiting')
EVENTS = ('push', 'schedule', 'workflow_dispatch')
VETOES = {
    'administrative_state': ('enabled', 'disabled', 'unknown'),
    'trust': ('valid', 'revoked', 'unknown'),
    'permission': ('allowed', 'denied', 'unknown'),
    'provider': ('available', 'unavailable', 'unknown'),
    'watchdog': ('healthy', 'failed', 'unknown'),
}


class HealthHold(ValueError):
    """Fixed reason, no source or provider details."""


def _require(condition, reason):
    if not condition:
        raise HealthHold(reason)


def _integer(value, low=1, high=2**63 - 1):
    return type(value) is int and low <= value <= high


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _time(value):
    _require(type(value) is str and re.fullmatch(
        r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value) is not None,
        'invalid_time')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        raise HealthHold('invalid_time') from None


def _identity(value):
    _require(type(value) is dict and set(value) == IDENTITY_FIELDS
             and all(_integer(value[key]) for key in ('repository_id', 'workflow_id'))
             and _hex(value['revision'], 40)
             and all(_hex(value[key], 64) for key in ('workflow_sha256', 'policy_sha256'))
             and value['event'] in EVENTS
             and type(value['ref']) is str
             and re.fullmatch(r'refs/heads/[A-Za-z0-9][A-Za-z0-9._/-]{0,254}', value['ref'])
             is not None and '..' not in value['ref'] and '//' not in value['ref']
             and not value['ref'].endswith(('/', '.')), 'invalid_identity')


def _run(value, observed):
    _require(type(value) is dict and set(value) == RUN_FIELDS
             and _integer(value['id']) and _integer(value['attempt'])
             and _integer(value['jobs'], low=0, high=10000)
             and value['status'] in (*PENDING, 'completed'), 'invalid_run')
    conclusion = value['conclusion']
    _require((value['status'] in PENDING and conclusion is None)
             or (value['status'] == 'completed' and conclusion in
                 ('success', 'failure', 'startup_failure', 'cancelled', 'timed_out',
                  'action_required', 'skipped', 'neutral', 'stale')), 'invalid_run_conclusion')
    updated = _time(value['updated_at'])
    _require(updated <= observed, 'future_run_update')
    return updated


def _heartbeat(value, expected, run, observed, updated, now):
    if value is None:
        return False
    _require(type(value) is dict and set(value) == HEARTBEAT_FIELDS, 'invalid_heartbeat')
    _identity(value['identity'])
    _require(value['identity'] == expected and _integer(value['run_id'])
             and _integer(value['attempt']) and value['run_id'] == run['id']
             and value['attempt'] == run['attempt'], 'heartbeat_identity_mismatch')
    verified = _time(value['verified_at'])
    _require(updated <= verified <= observed and now - MAX_AGE <= verified,
             'heartbeat_not_fresh')
    _require(value['result'] == 'passed', 'heartbeat_unverified')
    return True


def assess_health(*, expected, observations, now, scope):
    """Conservative initial state machine for startup-failure recovery fixtures.

    Two increasing, fresh observations of the same completed zero-job
    startup_failure, at least sixty seconds apart, permit only a fixture
    fallback candidate. A healthy result requires an exact fresh successful
    heartbeat. Unknown, old, generic failed, pending, disabled, revoked,
    permission-denied or contradictory evidence never selects a fallback.
    """
    report = {'schema_version': 1, 'scope': 'synthetic', 'state': 'indeterminate',
              'reason': 'invalid_evidence', 'health': None,
              'fixture_fallback_candidate': False, 'evidence_authenticated': False,
              'runtime_qualified': False, 'execute_authorized': False,
              'inference_authorized': False, 'write_authorized': False,
              'merge_authorized': False}

    def result(state, reason, health=None):
        return dict(report, state=state, reason=reason, health=health,
                    fixture_fallback_candidate=state == 'failed' and health is not None)

    try:
        _require(scope == 'synthetic', 'unsupported_scope')
        _identity(expected)
        current_time = _time(now)
        _require(type(observations) is list and 1 <= len(observations) <= MAX_OBSERVATIONS,
                 'observation_budget')
        times, updates = [], []
        for row in observations:
            _require(type(row) is dict and set(row) == OBSERVATION_FIELDS, 'invalid_observation')
            _identity(row['identity'])
            _require(row['identity'] == expected, 'observation_identity_mismatch')
            observed = _time(row['observed_at'])
            if not current_time - MAX_AGE <= observed <= current_time:
                return result('stale', 'observation_not_fresh')
            _require(not times or times[-1] < observed, 'observation_order')
            times.append(observed)
            for field, allowed in VETOES.items():
                _require(row[field] in allowed, 'invalid_observation_state')
            if row['administrative_state'] == 'disabled':
                return result('disabled', 'administrative_disable')
            if row['trust'] == 'revoked':
                return result('revoked', 'trust_revoked')
            if (row['administrative_state'] != 'enabled' or row['trust'] != 'valid'
                    or row['permission'] != 'allowed' or row['provider'] != 'available'
                    or row['watchdog'] != 'healthy'):
                return result('indeterminate', 'health_or_authority_unavailable')
            updated = _run(row['run'], observed)
            updates.append(updated)
            if updated < current_time - MAX_AGE:
                return result('stale', 'run_not_fresh')

        latest = observations[-1]
        run = latest['run']
        if run['status'] in PENDING:
            return result('pending', 'run_not_completed')
        health = {'revision': expected['revision'], 'observed_at': latest['observed_at']}
        if run['conclusion'] == 'success':
            if run['jobs'] > 0 and _heartbeat(latest['heartbeat'], expected, run,
                                              times[-1], updates[-1], current_time):
                return result('healthy', 'exact_heartbeat_verified_fixture',
                              dict(health, status='healthy'))
            return result('indeterminate', 'success_heartbeat_missing')
        if run['conclusion'] != 'startup_failure' or run['jobs'] != 0:
            return result('indeterminate', 'failure_not_qualified')
        if any(row['heartbeat'] is not None for row in observations):
            return result('indeterminate', 'startup_heartbeat_conflict')
        if (len(observations) != 2 or observations[0]['run'] != run
                or times[-1] - times[0] < MIN_CONFIRMATION_GAP):
            return result('suspected_failure', 'confirmation_required')
        return result('failed', 'startup_failure_confirmed_fixture',
                      dict(health, status='failed'))
    except HealthHold as error:
        return result('indeterminate', str(error))
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return report
