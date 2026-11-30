#!/usr/bin/env python3
"""Read-only planning preflight for the two existing canonical issue trees."""
import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path

from duplicate_issue_report import MAX_INPUT_BYTES, _object_without_duplicates, build_report

REPOSITORY = 'edithatogo/repository-standards'
CANONICAL = {'scorecard': 54, 'tooling': 61}
MAX_AGE = timedelta(minutes=5)


def preflight(snapshot, operation, now):
    if operation not in ('parents', 'children') or now.utcoffset() is None:
        raise ValueError('invalid operation or clock')
    report = build_report(snapshot)
    if report['repository'] != REPOSITORY or snapshot['expected_parents'] != CANONICAL:
        raise ValueError('snapshot does not match canonical issue policy')
    observed = datetime.strptime(report['observed_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC)
    candidates = []
    if not timedelta(0) <= now - observed <= MAX_AGE:
        decision = 'hold_stale_snapshot'
    elif not report['inventory_complete'] or not report['classification_complete']:
        decision = 'hold_parent_reconciliation'
    else:
        for row in report['intents']:
            if row['assessment'] == 'review_duplicates':
                candidates.extend({'intent': row['intent'], 'issue': issue,
                                   'canonical': row['expected_parent']}
                                  for issue in row['potential_duplicates'])
        if any(row['assessment'] != 'single_observed_parent' for row in report['intents']):
            decision = 'hold_parent_reconciliation'
        elif operation == 'parents':
            decision = 'reject_parent_creation'
        else:
            decision = 'reuse_canonical_parents'
    return {'schema_version': 1, 'operation': operation, 'decision': decision,
            'canonical_parents': dict(CANONICAL), 'closure_candidates': candidates,
            'snapshot_sha256': report['snapshot_sha256'], 'observed_at': report['observed_at'],
            'snapshot_verified': False, 'write_authorized': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--operation', choices=('parents', 'children'), required=True)
    args = parser.parse_args()
    try:
        with args.input.open('rb') as stream:
            data = stream.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            raise ValueError('snapshot too large')
        result = preflight(json.loads(data, object_pairs_hook=_object_without_duplicates),
                           args.operation, datetime.now(UTC))
    except (OSError, UnicodeError, ValueError, RecursionError):
        parser.exit(2, 'tracker preflight: invalid or unavailable input\n')
    print(json.dumps(result, sort_keys=True))
    return 0 if result['decision'] == 'reuse_canonical_parents' else 1


if __name__ == '__main__':
    raise SystemExit(main())
