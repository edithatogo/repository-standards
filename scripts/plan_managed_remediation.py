#!/usr/bin/env python3
"""Create bounded inspection proposals from conformance observations, never authorize writes."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


LOW_RISK = {
    "agents",
    "managed:AGENTS.md",
    "managed:CONTRIBUTING.md",
    "managed:SECURITY.md",
    "managed:renovate.json",
    "managed:.github/workflows/scorecard.yml",
}
MAX_REPOSITORIES = 10_000
MAX_LIMIT = 100
MAX_AUDIT_BYTES = 16 * 1024 * 1024


class PlanError(ValueError):
    """Fixed rejection reason, not audit content."""


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanError('duplicate_json_key')
        result[key] = value
    return result


def plan(audit, limit=25):
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise PlanError('invalid_limit')
    if not isinstance(audit, dict) or not isinstance(audit.get('repositories'), list):
        raise PlanError('invalid_audit')
    rows = audit['repositories']
    if (type(audit.get('repository_count')) is not int or audit['repository_count'] != len(rows)
            or len(rows) > MAX_REPOSITORIES):
        raise PlanError('invalid_inventory_count')
    operations, seen = [], set()
    held, no_gap = 0, 0
    for row in rows:
        if not isinstance(row, dict):
            raise PlanError('invalid_repository_observation')
        repo, violations = row.get('repository'), row.get('violations')
        if (not isinstance(repo, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}', repo)
                or any(part in ('.', '..') for part in repo.split('/')) or repo.casefold() in seen
                or not isinstance(violations, list) or len(violations) > 200
                or not all(isinstance(v, str) and 0 < len(v) <= 240 for v in violations)
                or len(set(violations)) != len(violations)):
            raise PlanError('invalid_repository_observation')
        seen.add(repo.casefold())
        controls = row.get('controls')
        gaps = LOW_RISK.intersection(violations)
        if ('scan_error' in row or 'scan_unavailable' in violations or not isinstance(controls, dict)
                or any(controls.get(gap) is not False for gap in gaps)
                or (gaps.intersection({'agents', 'managed:AGENTS.md'})
                    and any(controls.get(k) is not False for k in ('agents', 'managed:AGENTS.md')))):
            held += 1
            continue
        if not gaps:
            no_gap += 1
            continue
        # Two audit control names can refer to the same destination path.
        if 'agents' in gaps:
            gaps.remove('agents')
            gaps.add('managed:AGENTS.md')
        operations.append({
            'repository': repo,
            'delivery': 'managed_pull_request',  # Proposed route only.
            'controls': sorted(gaps),
            'automerge_eligible': False,
            'preconditions': [
                'verify exact source and target revisions and complete effective path inventory',
                'verify applicability and inherited defaults; no existing content overwritten',
                'inspect exact additive plan and reserve the operation under current policy',
                'verify stable required checks, independent review and approved App scope',
            ],
        })
    operations.sort(key=lambda row: row['repository'].casefold())
    return {'schema_version': 1, 'mode': 'plan_only', 'write_authorized': False,
            'snapshot_verified': False, 'repository_count': len(rows),
            'held_repository_count': held, 'no_managed_gap_count': no_gap,
            'total_candidates': len(operations), 'bounded_operations': operations[:limit],
            'deferred_candidates': max(0, len(operations) - limit)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--summary-output', type=Path)
    parser.add_argument('--limit', type=int, default=25)
    args = parser.parse_args()
    try:
        paths = [args.audit, args.output] + ([args.summary_output] if args.summary_output else [])
        if len({path.resolve() for path in paths}) != len(paths) or any(
                a.exists() and b.exists() and a.samefile(b)
                for i, a in enumerate(paths) for b in paths[i + 1:]):
            raise PlanError('overlapping_input_or_output')
        with args.audit.open('rb') as stream:
            raw = stream.read(MAX_AUDIT_BYTES + 1)
        if len(raw) > MAX_AUDIT_BYTES:
            raise PlanError('audit_budget')
        payload = plan(json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_pairs), args.limit)
        summary = {k: v for k, v in payload.items() if k != 'bounded_operations'}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
        if args.summary_output:
            args.summary_output.parent.mkdir(parents=True, exist_ok=True)
            args.summary_output.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(summary, indent=2))
        return 0
    except (ValueError, OSError, RecursionError):
        print(json.dumps({'mode': 'plan_only', 'status': 'held_invalid_or_unavailable_audit',
                          'write_authorized': False, 'snapshot_verified': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
