#!/usr/bin/env python3
"""Assess the age of one public receipt without refreshing its evidence.

Exit codes: 0 fresh, 1 expired, 2 invalid or output unavailable. Fresh describes
the original receipt's time window only; it does not establish compliance.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

# Only reviewed sibling code is imported, including under Python isolated mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import estate_evidence as evidence

MAX_REPORT_BYTES = 256 * 1024
PUBLIC_SCHEMA = Path(__file__).resolve().parents[1] / 'schemas/estate-evidence-public.schema.json'


def invalid_result() -> dict[str, Any]:
    return {'schema_version': 1, 'visibility': 'aggregate_only', 'assurance': 'not_certified',
            'state': 'invalid', 'reason': 'invalid_public_receipt'}


def assess_public_report(report: Any, *, now: datetime) -> dict[str, Any]:
    """Validate the historical envelope, then assess its age at explicit UTC now.

    No fields from an invalid receipt are returned. The input is never changed;
    original control counts remain historical observations even after expiry.
    """
    result = invalid_result()
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() != timedelta(0):
        result['reason'] = 'invalid_evaluation_time'
        return result
    result['evaluated_at'] = now.isoformat()
    try:
        if type(report) is not dict or len(evidence.canonical(report)) > MAX_REPORT_BYTES:
            return result
        evidence.schema_check(report, PUBLIC_SCHEMA)
        generated, expires = evidence.stamp(report['generated_at']), evidence.stamp(report['expires_at'])
        # Historical validation does not make the receipt current again.
        evidence.validate_public(report, generated)
        if generated > now:
            return result
        state = 'expired' if now >= expires else 'fresh'
        result.update({key: copy.deepcopy(report[key]) for key in (
            'generated_at', 'expires_at', 'source_repository', 'source_sha', 'source_run_id',
            'scope', 'discovery_source', 'inventory_complete_for_declared_scope',
            'unobservable_owned_total', 'counts', 'controls')})
        result.update(state=state, reason='receipt_expired' if state == 'expired' else 'within_original_window',
                      age_seconds=(now - generated).total_seconds(),
                      expired_by_seconds=max(0.0, (now - expires).total_seconds()),
                      source_run_url=(f'https://github.com/{evidence.SOURCE_REPOSITORY}/actions/runs/'
                                      f"{report['source_run_id']}" if evidence.positive_id(report['source_run_id']) else None))
        return result
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError, RecursionError, OverflowError):
        return invalid_result() | {'evaluated_at': now.isoformat()}


def markdown(result: dict[str, Any]) -> str:
    lines = ['## Estate evidence freshness', '', f"Receipt state: **{result['state']}**.", '',
             'This evaluates an existing receipt only. It does not collect evidence, extend expiry, '
             'or establish compliance or continuous freshness.']
    if result['state'] == 'invalid':
        return '\n'.join(lines + ['', 'The receipt or evaluation time could not be validated.']) + '\n'
    lines += ['', f"Evaluated at: {result['evaluated_at']}.",
              f"Original generated at: {result['generated_at']}.",
              f"Original expiry: {result['expires_at']}.",
              f"Source commit: `{result['source_sha']}`."]
    if result['source_run_url']:
        lines.append(f"Source run: [{result['source_run_id']}]({result['source_run_url']}).")
    else:
        lines.append('Source run URL is unavailable.')
    scope = 'public owner scope' if result['discovery_source'] == 'public_owned' else 'credential-visible scope'
    lines += ['', f"Observed owned repositories: {result['counts']['observed_owned']}.",
              f'Inventory complete for the declared {scope}: '
              f"**{str(result['inventory_complete_for_declared_scope']).lower()}**.",
              'The unobservable owned total remains unknown.']
    if result['state'] == 'expired':
        lines += ['', '**Expired observations are unavailable as current evidence.**']
    lines += ['', 'Control counts below retain their original observation time.', '',
              '| Control | Pass | Fail | Unknown | Stale | Not applicable |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for control in evidence.CONTROLS:
        lines.append('| ' + control + ' | ' + ' | '.join(str(result['controls'][control][state])
                                                       for state in evidence.STATES) + ' |')
    return '\n'.join(lines) + '\n'


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_key')
        result[key] = value
    return result


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, '{"state":"invalid","reason":"invalid_freshness_arguments"}\n')


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--now', help='UTC ISO 8601 evaluation time; defaults to the current UTC time')
    parser.add_argument('--format', choices=('json', 'markdown'), default='json')
    parser.add_argument('--output', type=Path, help='Create a new output file; existing paths are never overwritten')
    args = parser.parse_args(argv)
    try:
        now = datetime.fromisoformat(args.now.replace('Z', '+00:00')) if args.now is not None else datetime.now(UTC)
        with args.report.open('rb') as handle:
            raw = handle.read(MAX_REPORT_BYTES + 1)
        if len(raw) > MAX_REPORT_BYTES:
            raise ValueError('receipt_too_large')
        report = json.loads(raw, object_pairs_hook=unique_object)
        result = assess_public_report(report, now=now)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        result = invalid_result()
    rendered = markdown(result) if args.format == 'markdown' else json.dumps(result, indent=2, sort_keys=True) + '\n'
    if args.output is not None:
        try:
            evidence.exclusive_write(args.output, rendered.encode(), 0o644)
        except (OSError, ValueError):
            print('{"state":"invalid","reason":"freshness_output_unavailable"}', file=sys.stderr)
            return 2
    else:
        print(rendered, end='')
    return {'fresh': 0, 'expired': 1, 'invalid': 2}[result['state']]


if __name__ == '__main__':
    raise SystemExit(main())
