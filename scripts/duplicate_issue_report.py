#!/usr/bin/env python3
"""Report explicitly classified issue parents without changing GitHub state."""

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path


MAX_ISSUES = 10_000
MAX_INPUT_BYTES = 4_000_000
SNAPSHOT_FIELDS = {'schema_version', 'repository', 'observed_at', 'snapshot_complete',
                   'open_issue_total', 'expected_parents', 'issues'}
ISSUE_FIELDS = {'number', 'intent', 'kind'}


def _positive_integer(value):
    return type(value) is int and value > 0


def _object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def build_report(snapshot):
    """Assess a caller-classified snapshot; this does not verify its origin or authority."""
    if (not isinstance(snapshot, dict) or set(snapshot) != SNAPSHOT_FIELDS
            or type(snapshot['schema_version']) is not int or snapshot['schema_version'] != 1
            or not isinstance(snapshot['repository'], str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}', snapshot['repository'])
            or type(snapshot['snapshot_complete']) is not bool
            or type(snapshot['open_issue_total']) is not int or snapshot['open_issue_total'] < 0):
        raise ValueError('invalid snapshot metadata')
    observed = snapshot['observed_at']
    if not isinstance(observed, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', observed):
        raise ValueError('invalid observation timestamp')
    try:
        datetime.strptime(observed, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        raise ValueError('invalid observation timestamp') from None

    expected = snapshot['expected_parents']
    if (not isinstance(expected, dict) or not 0 < len(expected) <= 100
            or any(not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', name)
                   or not _positive_integer(number) for name, number in expected.items())
            or len(set(expected.values())) != len(expected)):
        raise ValueError('invalid expected parent mapping')
    issues = snapshot['issues']
    if not isinstance(issues, list) or len(issues) > MAX_ISSUES:
        raise ValueError('invalid issue inventory')
    seen = set()
    parents = {name: [] for name in expected}
    unknown = []
    for row in issues:
        if not isinstance(row, dict) or set(row) != ISSUE_FIELDS:
            raise ValueError('invalid issue record')
        number, intent, kind = row['number'], row['intent'], row['kind']
        if not _positive_integer(number) or number in seen or not isinstance(kind, str):
            raise ValueError('invalid issue identity')
        seen.add(number)
        if kind in ('parent', 'child'):
            if not isinstance(intent, str) or intent not in expected:
                raise ValueError('invalid issue intent')
            if kind == 'parent':
                parents[intent].append(number)
        elif kind == 'other':
            if intent is not None:
                raise ValueError('invalid other issue')
        elif kind == 'unknown':
            if intent is not None and (not isinstance(intent, str) or intent not in expected):
                raise ValueError('invalid unknown issue')
            unknown.append(number)
        else:
            raise ValueError('invalid issue classification')

    inventory_complete = snapshot['snapshot_complete'] and snapshot['open_issue_total'] == len(issues)
    classification_complete = not unknown
    result = []
    for name, canonical in sorted(expected.items()):
        observed_parents = sorted(parents[name])
        canonical_observed = canonical in observed_parents
        duplicates = [number for number in observed_parents if number != canonical] if canonical_observed else []
        if not inventory_complete or not classification_complete:
            assessment = 'hold_incomplete'
        elif not canonical_observed:
            assessment = 'hold_canonical_missing'
        elif duplicates:
            assessment = 'review_duplicates'
        else:
            assessment = 'single_observed_parent'
        result.append({'intent': name, 'expected_parent': canonical,
                       'observed_parents': observed_parents, 'potential_duplicates': duplicates,
                       'assessment': assessment})

    normalized = {**snapshot, 'issues': sorted(issues, key=lambda row: row['number'])}
    digest = hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(',', ':'),
                                       ensure_ascii=True).encode('utf-8')).hexdigest()
    return {'schema_version': 1, 'mode': 'read_only', 'write_authorized': False,
            'snapshot_verified': False, 'repository': snapshot['repository'],
            'observed_at': observed, 'snapshot_sha256': digest,
            'declared_open_issue_total': snapshot['open_issue_total'], 'observed_issue_count': len(issues),
            'inventory_complete': inventory_complete, 'classification_complete': classification_complete,
            'unknown_issues': sorted(unknown), 'intents': result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='new output file; never overwritten')
    args = parser.parse_args()
    try:
        with args.input.open('rb') as source:
            data = source.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            raise ValueError('input too large')
        snapshot = json.loads(data, object_pairs_hook=_object_without_duplicates)
        report = build_report(snapshot)
        with args.output.open('x', encoding='utf-8') as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write('\n')
    except (OSError, UnicodeError, ValueError, RecursionError) as error:
        parser.exit(2, f'duplicate issue report failed: {error}\n')


if __name__ == '__main__':
    main()
