"""Compose the existing recovery components in a writer-disabled synthetic drill.

No new scheduler, provider client, credentials, model, executor or remote writer.
The supplied GET callbacks, timestamps, identity, trust and package pins are
fixture inputs, not independently authenticated live evidence. The private
SQLite database is the existing local advisory reservation boundary.
"""

import hashlib

from merge_conflict_controller import digest
import merge_conflict_watchdog as health
from merge_conflict_watchdog_provider import observe_provider
from merge_conflict_recovery import verify_fallback
from remediation_ledger import CLAIMANTS, reserve_recovery

SAMPLE_FIELDS = frozenset(('get', 'observed_at', 'trust', 'permission',
                           'watchdog', 'heartbeat'))


def _target(observation):
    identity = observation['identity']
    return {'repository_id': identity['repository_id'],
            'head_repository_id': identity['repository_id'], 'number': None,
            'head_sha': identity['revision'], 'base_sha': identity['revision'],
            'base_ref': identity['ref'][len('refs/heads/'): ]}


def prepare_fixture_recovery(*, expected, repository, workflow_path, samples,
                             catalogue_bytes, expected_catalogue_sha256,
                             expected_runtime_contract_sha256, previous_root,
                             qualification_bytes, database, claimant, now, scope):
    """Confirm a startup failure, verify retained bytes, reobserve and reserve.

    Only a synthetic default-branch recovery reservation is produced. The
    same failed run and immutable package/evidence pins retain one stable
    reservation fingerprint across fresh observations. Changed run or package
    evidence never resets the existing operation. The caller must own the
    private installation/database. No provider-side atomic snapshot or
    authorization follows from this local sequence.
    """
    report = {'schema_version': 1, 'scope': 'synthetic', 'disposition': 'hold',
              'reason': 'invalid_fixture', 'selected_revision': None,
              'manifest_sha256': None, 'evidence_digest': None, 'claim': None,
              'evidence_authenticated': False, 'runtime_qualified': False,
              'execute_authorized': False, 'inference_authorized': False,
              'write_authorized': False, 'merge_authorized': False}

    def held(reason):
        return dict(report, reason=reason)

    try:
        if (scope != 'synthetic' or type(claimant) is not str or claimant not in CLAIMANTS
                or type(samples) is not list or len(samples) != 3):
            return report
        health._identity(expected)
        current = health._time(now)
        stamps = []
        for sample in samples:
            if (type(sample) is not dict or set(sample) != SAMPLE_FIELDS
                    or not callable(sample['get'])):
                return report
            stamp = health._time(sample['observed_at'])
            if not current - health.MAX_AGE <= stamp <= current:
                return held('observation_not_fresh')
            stamps.append(stamp)
        if not stamps[0] < stamps[1] < stamps[2] == current:
            return held('observation_order')

        def acquire(sample):
            result = observe_provider(expected=expected, repository=repository,
                                      workflow_path=workflow_path, scope=scope, **sample)
            if result['disposition'] != 'observed_fixture':
                raise health.HealthHold('provider_observation_held')
            return result['observation']

        first, second = [acquire(sample) for sample in samples[:2]]
        initial = health.assess_health(expected=expected, observations=[first, second],
                                       now=now, scope=scope)
        if initial['state'] != 'failed' or not initial['fixture_fallback_candidate']:
            return held('failure_not_confirmed')

        def verify(projection):
            result = verify_fallback(
                catalogue_bytes=catalogue_bytes,
                expected_catalogue_sha256=expected_catalogue_sha256,
                expected_policy_sha256=expected['policy_sha256'],
                expected_runtime_contract_sha256=expected_runtime_contract_sha256,
                previous_root=previous_root, qualification_bytes=qualification_bytes,
                health=projection, now=now, scope=scope)
            if result['disposition'] != 'verified_fixture_fallback':
                raise health.HealthHold('fallback_verification_held')
            return result

        fallback = verify(initial['health'])
        fresh = acquire(samples[2])
        confirmed = health.assess_health(expected=expected, observations=[first, fresh],
                                         now=now, scope=scope)
        if (confirmed['state'] != 'failed' or not confirmed['fixture_fallback_candidate']
                or fresh['run'] != second['run']):
            return held('failure_changed')
        # The package may have changed during the fresh provider read. Repeat
        # integrity checking before any local claim. No retained code is loaded.
        final = verify(confirmed['health'])
        if final != fallback:
            return held('fallback_changed')
        # This stable fingerprint identifies the same failed run and pinned
        # package, not an authenticated transcript or chronological receipt.
        evidence = digest({'identity': fresh['identity'], 'run': fresh['run'],
                           'catalogue_sha256': expected_catalogue_sha256,
                           'runtime_contract_sha256': expected_runtime_contract_sha256,
                           'qualification_sha256': hashlib.sha256(qualification_bytes).hexdigest(),
                           'selected_revision': final['selected_revision'],
                           'manifest_sha256': final['manifest_sha256']})
        claim = reserve_recovery(database, snapshot=_target(second), fresh=_target(fresh),
                                 policy_digest=expected['policy_sha256'],
                                 evidence_digest=evidence, claimant=claimant, now=now, scope=scope)
        if claim['disposition'] not in ('reserved', 'already_reserved'):
            return held('reservation_held')
        return dict(report, disposition=claim['disposition'] + '_fixture',
                    reason='advisory_only', selected_revision=final['selected_revision'],
                    manifest_sha256=final['manifest_sha256'], evidence_digest=evidence, claim=claim)
    except health.HealthHold as error:
        return held(str(error))
    except (OSError, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return report
