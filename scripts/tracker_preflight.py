#!/usr/bin/env python3
"""Read-only planning preflight for the two existing canonical issue trees."""
import argparse
import json
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from duplicate_issue_report import (
    MAX_INPUT_BYTES,
    _object_without_duplicates,
    _positive_integer,
    build_report,
)

REPOSITORY = 'edithatogo/repository-standards'
CANONICAL = {'scorecard': 54, 'tooling': 61}
MAX_AGE = timedelta(minutes=5)
MAX_DISPOSITIONS = 100
DISPOSITION_ENVELOPE_FIELDS = frozenset({'schema_version', 'snapshot_sha256', 'dispositions'})
DISPOSITION_ENTRY_FIELDS = frozenset(
    {'intent', 'issue', 'canonical', 'owner_approved', 'rationale', 'reviewer'}
)
_SHA256_HEX_RE = re.compile(r'[0-9a-f]{64}')
_REVIEWER_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._@-]{0,127}')


def _reject_json_constant(value):
    raise ValueError(f'non-standard JSON constant: {value}')


def _read_strict_json(path: Path) -> object:
    if os.name != 'posix' or not all(
        hasattr(os, flag) for flag in ('O_RDONLY', 'O_DIRECTORY', 'O_NOFOLLOW', 'O_NONBLOCK')
    ):
        raise OSError('strict no-follow file reads require POSIX support')
    raw_path = os.fspath(path)
    if not raw_path or '\x00' in raw_path:
        raise ValueError('invalid input path')
    if raw_path.endswith(os.sep):
        raise ValueError('input path must refer to a regular file')
    path_obj = Path(raw_path)
    if path_obj.is_absolute():
        start = os.sep
        components = path_obj.parts[1:]
    else:
        start = '.'
        components = path_obj.parts
    if not components or any(part in ('', '.') for part in components):
        raise ValueError('invalid input path component')
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    leaf_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    dir_fd = os.open(start, dir_flags)
    file_fd = None
    try:
        for part in components[:-1]:
            next_fd = os.open(part, dir_flags, dir_fd=dir_fd)
            old_fd, dir_fd = dir_fd, next_fd
            os.close(old_fd)
        file_fd = os.open(components[-1], leaf_flags, dir_fd=dir_fd)
        old_fd, dir_fd = dir_fd, None
        os.close(old_fd)
        meta = os.fstat(file_fd)
        if not stat.S_ISREG(meta.st_mode):
            raise ValueError('input must be a regular file')
        if meta.st_nlink != 1:
            raise ValueError('input must not be hardlinked')
        if meta.st_size > MAX_INPUT_BYTES:
            raise ValueError('input too large')
        limit = MAX_INPUT_BYTES + 1
        chunks = []
        total = 0
        while total < limit:
            chunk = os.read(file_fd, limit - total)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > MAX_INPUT_BYTES:
            raise ValueError('input too large')
        data = b''.join(chunks)
    finally:
        if file_fd is not None:
            os.close(file_fd)
        if dir_fd is not None:
            os.close(dir_fd)
    text = data.decode('utf-8')
    return json.loads(
        text,
        object_pairs_hook=_object_without_duplicates,
        parse_constant=_reject_json_constant,
    )


def _validate_dispositions(dispositions):
    if not isinstance(dispositions, dict) or set(dispositions) != DISPOSITION_ENVELOPE_FIELDS:
        raise ValueError('invalid disposition envelope')
    schema_version = dispositions['schema_version']
    if type(schema_version) is not int or schema_version != 1:
        raise ValueError('invalid disposition schema version')
    snapshot_sha256 = dispositions['snapshot_sha256']
    if not isinstance(snapshot_sha256, str) or not _SHA256_HEX_RE.fullmatch(snapshot_sha256):
        raise ValueError('invalid disposition snapshot digest')
    entries = dispositions['dispositions']
    if not isinstance(entries, list) or len(entries) > MAX_DISPOSITIONS:
        raise ValueError('invalid disposition list')
    seen_issues = set()
    validated = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != DISPOSITION_ENTRY_FIELDS:
            raise ValueError('invalid disposition entry')
        intent = entry['intent']
        issue = entry['issue']
        canonical = entry['canonical']
        owner_approved = entry['owner_approved']
        rationale = entry['rationale']
        reviewer = entry['reviewer']
        if not isinstance(intent, str) or intent not in CANONICAL:
            raise ValueError('invalid disposition intent')
        if not _positive_integer(issue) or issue in seen_issues:
            raise ValueError('invalid disposition issue')
        if not _positive_integer(canonical):
            raise ValueError('invalid disposition canonical issue')
        if type(owner_approved) is not bool:
            raise ValueError('invalid disposition approval flag')
        if (
            not isinstance(rationale, str)
            or rationale != rationale.strip()
            or not 1 <= len(rationale) <= 512
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in rationale)
        ):
            raise ValueError('invalid disposition rationale')
        if (
            not isinstance(reviewer, str)
            or reviewer != reviewer.strip()
            or not _REVIEWER_RE.fullmatch(reviewer)
        ):
            raise ValueError('invalid disposition reviewer')
        seen_issues.add(issue)
        validated.append(
            {
                'intent': intent,
                'issue': issue,
                'canonical': canonical,
                'owner_approved': owner_approved,
                'rationale': rationale,
                'reviewer': reviewer,
            }
        )
    return snapshot_sha256, validated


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


def plan_legacy_closure(snapshot, dispositions, now):
    preflight_result = preflight(snapshot, 'children', now)
    disposition_digest, entries = _validate_dispositions(dispositions)
    canonical_ids = set(CANONICAL.values())
    observed_canonical = {
        (row['intent'], row['number'])
        for row in snapshot['issues']
        if row['kind'] == 'parent'
    }
    all_canonical_observed = set(CANONICAL.items()).issubset(observed_canonical)

    planned_closures = []
    missing_disposition_issues = []
    evidence_note = None

    if preflight_result['decision'] == 'hold_stale_snapshot':
        decision = 'hold_stale_snapshot'
    elif preflight_result['decision'] == 'hold_parent_reconciliation' and (
        not preflight_result['closure_candidates'] or not all_canonical_observed
    ):
        decision = 'hold_incomplete_snapshot'
    elif disposition_digest != preflight_result['snapshot_sha256']:
        decision = 'hold_disposition_mismatch'
    elif preflight_result['decision'] == 'reuse_canonical_parents':
        if entries:
            decision = 'hold_disposition_mismatch'
        else:
            decision = 'no_closure_needed'
    else:
        expected = {
            item['issue']: (item['intent'], item['canonical'])
            for item in preflight_result['closure_candidates']
        }
        mismatched = any(
            entry['issue'] in canonical_ids
            or entry['issue'] not in expected
            or (entry['intent'], entry['canonical']) != expected[entry['issue']]
            or entry['owner_approved'] is not True
            for entry in entries
        )
        if mismatched:
            decision = 'hold_disposition_mismatch'
        else:
            missing = sorted(set(expected) - {entry['issue'] for entry in entries})
            if missing:
                decision = 'hold_missing_disposition'
                missing_disposition_issues = missing
            else:
                decision = 'ready_for_authorized_closure'
                planned_closures = [
                    {
                        'issue': entry['issue'],
                        'intent': entry['intent'],
                        'canonical': entry['canonical'],
                        'reviewer': entry['reviewer'],
                        'rationale': entry['rationale'],
                        'rationale_link': (
                            f"https://github.com/{REPOSITORY}/issues/{entry['canonical']}"
                        ),
                        'action': 'close_as_duplicate_pending_authorized_writer',
                    }
                    for entry in sorted(entries, key=lambda item: item['issue'])
                ]
                summary = ', '.join(
                    f"#{item['issue']}->#{item['canonical']} "
                    f"({item['intent']}, reviewer={item['reviewer']})"
                    for item in planned_closures
                )
                evidence_note = (
                    f"closure-plan snapshot_sha256={preflight_result['snapshot_sha256']} "
                    f"observed_at={preflight_result['observed_at']} "
                    f"planned={summary}"
                )

    return {
        'schema_version': 1,
        'operation': 'closure-plan',
        'decision': decision,
        'canonical_parents': dict(CANONICAL),
        'snapshot_sha256': preflight_result['snapshot_sha256'],
        'observed_at': preflight_result['observed_at'],
        'snapshot_verified': False,
        'write_authorized': False,
        'closure_executed': False,
        'planned_closures': planned_closures,
        'missing_disposition_issues': missing_disposition_issues,
        'evidence_note': evidence_note,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument(
        '--operation', choices=('parents', 'children', 'closure-plan'), required=True
    )
    parser.add_argument('--dispositions', type=Path, default=None)
    args = parser.parse_args()
    if args.operation == 'closure-plan' and args.dispositions is None:
        parser.error('--dispositions is required when --operation closure-plan')
    if args.operation != 'closure-plan' and args.dispositions is not None:
        parser.error('--dispositions is only valid when --operation closure-plan')
    try:
        snapshot = _read_strict_json(args.input)
        now = datetime.now(UTC)
        if args.operation == 'closure-plan':
            dispositions = _read_strict_json(args.dispositions)
            result = plan_legacy_closure(snapshot, dispositions, now)
        else:
            result = preflight(snapshot, args.operation, now)
    except (OSError, UnicodeError, ValueError, RecursionError):
        parser.exit(2, 'tracker preflight: invalid or unavailable input\n')
    print(json.dumps(result, sort_keys=True))
    if args.operation == 'closure-plan':
        return (
            0
            if result['decision'] in ('ready_for_authorized_closure', 'no_closure_needed')
            else 1
        )
    return 0 if result['decision'] == 'reuse_canonical_parents' else 1


if __name__ == '__main__':
    raise SystemExit(main())
