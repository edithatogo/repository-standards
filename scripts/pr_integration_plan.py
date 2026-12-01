#!/usr/bin/env python3
"""Read-only PR triage; observations never authorize a GitHub mutation."""

import argparse
from collections import Counter
import json
import re
from datetime import UTC, datetime
from pathlib import Path


MAX_PRS = 100
MAX_INPUT_BYTES = 4 * 1024 * 1024
HOLD_LABELS = {'do-not-merge', 'manual-review', 'scientific-hold', 'hold'}
SHA = re.compile(r'[0-9a-f]{40}')
NEXT_ACTIONS = {
    'hold': ('Held', 'Respect the existing hold or unsupported scope.'),
    'wait': ('Awaiting provider state', 'Refresh mergeability before deciding.'),
    'inspect_conflict': ('Conflict inspection', 'Prepare an isolated three-way candidate and verify both branches.'),
    'inspect_base_update': ('Base update inspection', 'Preview the exact current base and head; rerun candidate checks.'),
    'inspect_checks': ('Check inspection', 'Inspect the failing or incomplete checks; do not retry indiscriminately.'),
    'inspect_merge_candidate': ('Merge candidate inspection', 'Recheck exact head, current base, required checks and holds.'),
}


def load_observations(raw):
    """Bound provider input and reject ambiguous JSON before making a plan."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_INPUT_BYTES:
        raise ValueError('observation_size')

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate_observation_key')
            result[key] = value
        return result

    def constant(_):
        raise ValueError('nonfinite_observation')

    try:
        result = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError('invalid_observation_json') from None
    if not isinstance(result, list) or len(result) > MAX_PRS:
        raise ValueError('observation_inventory')
    return result


def _check_succeeded(check):
    if not isinstance(check, dict):
        return False
    if 'state' in check:
        return (check['state'] == 'SUCCESS'
                and 'status' not in check and 'conclusion' not in check)
    return check.get('status') == 'COMPLETED' and check.get('conclusion') == 'SUCCESS'


def disposition(row, default_branch):
    if not all(type(row.get(key)) is bool for key in ('isDraft', 'isCrossRepository')):
        raise ValueError('missing PR eligibility metadata')
    labels = row.get('labels')
    if not isinstance(labels, list) or not all(
        isinstance(label, dict) and isinstance(label.get('name'), str) for label in labels
    ):
        raise ValueError('invalid label observation')
    if not all(isinstance(row.get(key), str) for key in (
        'baseRefName', 'mergeable', 'mergeStateStatus', 'reviewDecision'
    )):
        raise ValueError('missing PR state')
    if (row['isDraft'] or row['isCrossRepository'] or row['baseRefName'] != default_branch
            or HOLD_LABELS.intersection(label['name'].casefold() for label in labels)
            or row['reviewDecision'] not in ('', 'APPROVED')):
        return 'hold'
    state, mergeable = row['mergeStateStatus'], row['mergeable']
    if state == 'DIRTY' and mergeable == 'CONFLICTING':
        return 'inspect_conflict'
    if state == 'UNKNOWN' or mergeable != 'MERGEABLE':
        return 'wait'
    if state == 'BEHIND':
        return 'inspect_base_update'
    if state == 'UNSTABLE':
        return 'inspect_checks'
    if state != 'CLEAN':
        return 'hold'
    checks = row.get('statusCheckRollup')
    if not isinstance(checks, list) or not checks or not all(_check_succeeded(check) for check in checks):
        return 'inspect_checks'
    # A rollup is only a snapshot: it may omit checks or describe a stale base.
    return 'inspect_merge_candidate'


def plan(rows, default_branch):
    if (not isinstance(default_branch, str) or not default_branch
            or any(ord(char) < 32 for char in default_branch)):
        raise ValueError('invalid default branch')
    if not isinstance(rows, list) or len(rows) > MAX_PRS:
        raise ValueError('PR inventory missing or exceeds bounded scan')
    results = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('invalid PR record')
        number = row.get('number')
        if type(number) is not int or not 0 < number < 2**63 or number in seen:
            raise ValueError('invalid or duplicate PR number')
        if not all(isinstance(row.get(key), str) and SHA.fullmatch(row[key])
                   for key in ('baseRefOid', 'headRefOid')):
            raise ValueError('invalid PR revision')
        seen.add(number)
        results.append({'number': number, 'base_sha': row['baseRefOid'],
                        'head_sha': row['headRefOid'],
                        'disposition': disposition(row, default_branch)})
    return {'schema_version': 1, 'mode': 'plan_only', 'write_authorized': False,
            'pull_requests': sorted(results, key=lambda row: row['number'])}


def render_summary(receipt):
    """Render only validated identities and fixed guidance, never PR prose."""
    rows = receipt['pull_requests']
    counts = Counter(row['disposition'] for row in rows)
    lines = ['## Pull request integration plan', '',
             f'{len(rows)} open pull requests. No write or merge authority.', '',
             '| Assessment | Count |', '| --- | ---: |']
    lines.extend(f'| {label} | {counts[state]} |' for state, (label, _) in NEXT_ACTIONS.items())
    if rows:
        lines.extend(['', '| Pull request | Next step |', '| --- | --- |'])
        lines.extend(f'| PR #{row["number"]} | {NEXT_ACTIONS[row["disposition"]][1]} |'
                     for row in rows)
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--default-branch', required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    outputs = [args.output] + ([args.summary] if args.summary else [])
    if len({path.resolve() for path in [args.input, *outputs]}) != 1 + len(outputs):
        parser.error('input and output paths must be distinct')
    with args.input.open('rb') as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    receipt = plan(load_observations(raw), args.default_branch)
    if not SHA.fullmatch(args.revision):
        raise ValueError('invalid scanner revision')
    receipt.update(repository=args.repository, scanner_revision=args.revision,
                   observed_at=datetime.now(UTC).isoformat())
    args.output.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    if args.summary:
        args.summary.write_text(render_summary(receipt), encoding='utf-8')


if __name__ == '__main__':
    main()
