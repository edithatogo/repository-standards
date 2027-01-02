#!/usr/bin/env python3
"""Update one existing public issue with attested, fresh public aggregates only."""
from __future__ import annotations

import argparse
import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
import sys

# Deliberate trusted-source import; the collector never imports consumer code.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import attested_evidence
import estate_evidence as evidence
import estate_evidence_freshness as freshness
from _github_api import strict_json_loads


FAILURES = (OSError, ValueError, TypeError, KeyError, ImportError, RecursionError, OverflowError)


class PublicationError(evidence.EvidenceError):
    """Only fixed operation names and reason codes may enter public diagnostics."""

    def __init__(self, stage: str, reason: str):
        super().__init__(reason)
        self.stage, self.reason = stage, reason


@contextmanager
def operation(stage: str, reason: str):
    try:
        yield
    except FAILURES:
        raise PublicationError(stage, reason) from None


def publish(api, report: dict, issue_number: int, now: datetime | None = None) -> bool:
    with operation('publication_validation', 'aggregate_not_publishable'):
        evidence.validate_public(report, now or datetime.now(UTC), require_complete=True)
        if type(issue_number) is not int or issue_number < 1:
            raise evidence.EvidenceError('invalid_issue_number')
    path = f'/repos/{evidence.SOURCE_REPOSITORY}/issues/{issue_number}'
    with operation('issue_read', 'issue_read_unavailable'):
        reply = api.get(path)
        if reply.status != 200 or not isinstance(reply.value, dict) or 'pull_request' in reply.value:
            raise evidence.EvidenceError('issue_read_unavailable')
        body = reply.value.get('body') or ''
        if not isinstance(body, str):
            raise evidence.EvidenceError('invalid_issue_body')
    with operation('issue_reconciliation', 'aggregate_section_invalid'):
        updated = evidence.reconcile_text(body, evidence.markdown(report))
    # A slow issue read can cross the deadline even when no update is needed.
    if (now or datetime.now(UTC)) >= evidence.stamp(report['expires_at']):
        raise PublicationError('freshness', 'aggregate_expired')
    if updated == body:
        return False
    if len(updated.encode()) > 60000:
        raise PublicationError('issue_reconciliation', 'issue_body_budget')
    with operation('issue_write', 'issue_update_unavailable'):
        result = api.request('PATCH', path, {'body': updated})
        if result.status != 200:
            raise evidence.EvidenceError('issue_update_unavailable')
    return True


def verified_report(path: Path, *, digest: str, revision: str, run_id: int, attempt: int) -> dict:
    """Authenticate one bounded byte string before interpreting any payload fields."""
    with operation('artifact_read', 'aggregate_read_unavailable'), path.open('rb') as stream:
        raw = stream.read(freshness.MAX_REPORT_BYTES + 1)
    if len(raw) > freshness.MAX_REPORT_BYTES:
        raise PublicationError('artifact_read', 'aggregate_too_large')
    with operation('provenance_verification', 'aggregate_provenance_unverified'):
        proof = attested_evidence.authenticate_bytes(
            raw, expected_digest=digest, producer_repository=evidence.SOURCE_REPOSITORY,
            producer_revision=revision, workflow='estate-conformance.yml',
            expected_run_id=run_id, expected_run_attempt=attempt)
        if proof['producer_run_verified'] is not True or proof['producer_attestation_verified'] is not True:
            raise evidence.EvidenceError('unverified_aggregate')
    with operation('report_validation', 'aggregate_invalid'):
        report = strict_json_loads(raw)
        if (not isinstance(report, dict) or report.get('source_sha') != revision
                or type(report.get('source_run_id')) is not int or report['source_run_id'] != run_id):
            raise evidence.EvidenceError('aggregate_identity_mismatch')
        # Includes schema and historical envelope validation, without refreshing expiry.
        assessment = freshness.assess_public_report(report, now=datetime.now(UTC))
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with (operation('freshness_summary', 'aggregate_summary_unavailable'),
              Path(summary).open('a', encoding='utf-8') as stream):
            stream.write(freshness.markdown(assessment))
    if assessment['state'] == 'invalid':
        raise PublicationError('report_validation', 'aggregate_invalid')
    if assessment['state'] != 'fresh':
        raise PublicationError('freshness', 'aggregate_expired')
    if report['inventory_complete_for_declared_scope'] is not True:
        raise PublicationError('inventory_completeness', 'aggregate_incomplete')
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--issue-number', type=int, default=16)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--run-attempt', type=int, required=True)
    args = parser.parse_args(argv)
    token = os.environ.get('GH_TOKEN', '')
    try:
        if not token:
            raise PublicationError('credentials', 'issue_credential_unavailable')
        report = verified_report(args.report, digest=args.sha256, revision=args.source_sha,
                                 run_id=args.run_id, attempt=args.run_attempt)
        # Budget for one GET and at most one PATCH, never a repeated mutation.
        with operation('issue_client', 'issue_client_unavailable'):
            api = evidence.API(token, max_requests=2)
        changed = publish(api, report, args.issue_number)
        print(json.dumps({'producer_run_verified': True, 'artifact_sha256': args.sha256,
                          'aggregate_issue_updated': changed}))
        return 0
    except FAILURES as error:
        # Never echo exceptions, native output, paths, credentials or issue text.
        # A failed PATCH response does not establish whether the issue changed.
        diagnostic = {'error': 'aggregate_issue_reconciliation_unavailable',
                      'stage': 'publisher', 'reason': 'operation_unavailable'}
        if isinstance(error, PublicationError):
            diagnostic.update(stage=error.stage, reason=error.reason)
        print(json.dumps(diagnostic))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
