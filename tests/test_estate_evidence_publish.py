from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import attested_evidence as attestation

import estate_evidence as evidence
import publish_estate_evidence as publisher
import test_estate_evidence as cases


class IssueAPI:
    def __init__(self, body):
        self.body = body
        self.writes = []

    def get(self, path):
        return evidence.Reply(200, {'body': self.body})

    def request(self, method, path, payload):
        self.writes.append((method, path, payload))
        self.body = payload['body']
        return evidence.Reply(200, {'body': self.body})


class PublishTests(unittest.TestCase):
    def test_same_report_updates_one_bounded_section_only_once(self):
        report = evidence.public_report(cases.PublicationTests().snapshot())
        api = IssueAPI('Preserve owner notes')
        self.assertTrue(publisher.publish(api, report, 16, cases.NOW))
        self.assertFalse(publisher.publish(api, report, 16, cases.NOW))
        self.assertEqual(len(api.writes), 1)
        self.assertTrue(api.body.startswith('Preserve owner notes'))
        self.assertEqual(api.body.count(evidence.START), 1)
        self.assertNotIn('very-private-project', api.body)

    def test_partial_or_stale_evidence_makes_no_issue_write(self):
        report = evidence.public_report(cases.PublicationTests().snapshot())
        for partial in (True, False):
            candidate = copy.deepcopy(report)
            if partial:
                candidate['inventory_complete_for_declared_scope'] = False
            else:
                candidate['expires_at'] = '2026-11-13T00:00:00Z'
            api = IssueAPI('Keep last accepted evidence')
            with self.assertRaises(evidence.EvidenceError):
                publisher.publish(api, candidate, 16, cases.NOW)
            self.assertEqual(api.body, 'Keep last accepted evidence')
            self.assertFalse(api.writes)


class HostedPublicationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'estate-evidence.json'
        self.summary = Path(directory.name) / 'summary'
        self.report = evidence.public_report(cases.PublicationTests().snapshot())
        self.raw = evidence.canonical(self.report)
        self.api = IssueAPI('Preserve owner notes')

    def execute(self, *, raw=None, digest=None, attempt=2, native=None, now=cases.NOW,
                verification_time=None, summary_path=None):
        raw = self.raw if raw is None else raw
        self.path.write_bytes(raw)
        self.summary.unlink(missing_ok=True)
        self.output = io.StringIO()
        digest = digest or hashlib.sha256(raw).hexdigest()

        def verify(args, **kwargs):
            self.assertEqual(args[:3], ['gh', 'attestation', 'verify'])
            self.assertEqual(Path(args[3]).read_bytes(), raw)
            for flag, value in (('--repo', evidence.SOURCE_REPOSITORY),
                                ('--source-digest', 'a' * 40), ('--signer-digest', 'a' * 40),
                                ('--source-ref', 'refs/heads/main'),
                                ('--signer-workflow', evidence.SOURCE_REPOSITORY +
                                 '/.github/workflows/estate-conformance.yml')):
                self.assertEqual(args[args.index(flag) + 1], value)
            self.assertEqual(kwargs['env']['GH_TOKEN'], 'synthetic')
            if verification_time is not None:
                publisher.datetime.now.return_value = verification_time
            if native:
                return native()
            # A path replacement during native verification cannot reach the publisher.
            self.path.write_bytes(b'not the verified report')
            invocation = f'https://github.com/{evidence.SOURCE_REPOSITORY}/actions/runs/123/attempts/{attempt}'
            return json.dumps([{'verificationResult': {
                'signature': {'certificate': {'runInvocationURI': invocation}},
                'statement': {'subject': [{'digest': {'sha256': digest}}]}}}]).encode()

        with (patch.dict(os.environ, GH_TOKEN='synthetic',
                         GITHUB_STEP_SUMMARY=str(summary_path or self.summary)),
              patch.object(attestation, 'run_bounded', side_effect=verify) as verifier,
              patch.object(evidence, 'API', return_value=self.api) as api,
              patch.object(publisher, 'datetime') as clock, redirect_stdout(self.output)):
            clock.now.return_value = now
            rc = publisher.main(['--report', str(self.path), '--issue-number', '16',
                                 '--sha256', digest, '--source-sha', 'a' * 40,
                                 '--run-id', '123', '--run-attempt', '2'])
        self.assertNotIn('synthetic', self.output.getvalue())
        return rc, verifier, api

    def assert_failure(self, stage, reason):
        self.assertEqual(json.loads(self.output.getvalue()), {
            'error': 'aggregate_issue_reconciliation_unavailable',
            'stage': stage, 'reason': reason,
        })

    def test_rejection_identifies_first_failed_gate_without_raw_error_text(self):
        for kwargs, stage, reason in (
                ({'raw': b'x' * (256 * 1024 + 1)}, 'artifact_read', 'aggregate_too_large'),
                ({'digest': 'b' * 64}, 'provenance_verification', 'aggregate_provenance_unverified'),
                ({'attempt': 1}, 'provenance_verification', 'aggregate_provenance_unverified'),
                ({'raw': b'private-output'}, 'report_validation', 'aggregate_invalid'),
                ({'raw': evidence.canonical(self.report | {'source_run_id': 124})},
                 'report_validation', 'aggregate_invalid'),
                ({'raw': evidence.canonical(self.report | {'unpublished': 'private-output'})},
                 'report_validation', 'aggregate_invalid'),
                ({'raw': evidence.canonical(self.report | {'inventory_complete_for_declared_scope': False})},
                 'inventory_completeness', 'aggregate_incomplete')):
            with self.subTest(stage=stage, reason=reason):
                rc, _, api = self.execute(**kwargs)
                self.assertEqual(rc, 2)
                api.assert_not_called()
                self.assert_failure(stage, reason)

    def test_expired_bytes_do_not_disguise_an_earlier_provenance_failure(self):
        def unavailable():
            raise attestation.ProcessError('private-output')

        rc, verify, api = self.execute(native=unavailable, now=evidence.stamp(self.report['expires_at']))
        self.assertEqual(rc, 2)
        verify.assert_called_once()
        api.assert_not_called()
        self.assertFalse(self.summary.exists())
        self.assert_failure('provenance_verification', 'aggregate_provenance_unverified')

    def test_expiry_during_native_verification_is_reported_without_a_write(self):
        expires = evidence.stamp(self.report['expires_at'])
        rc, verify, api = self.execute(now=expires - timedelta(seconds=1), verification_time=expires)
        self.assertEqual(rc, 2)
        verify.assert_called_once()
        api.assert_not_called()
        self.assertIn('**expired**', self.summary.read_text())
        self.assert_failure('freshness', 'aggregate_expired')

    def test_summary_failure_is_distinct_and_reveals_no_path(self):
        rc, _, api = self.execute(summary_path=self.path.parent / 'private-output' / 'summary')
        self.assertEqual(rc, 2)
        api.assert_not_called()
        self.assert_failure('freshness_summary', 'aggregate_summary_unavailable')

    def test_issue_read_and_reconciliation_failures_preserve_the_existing_body(self):
        original = 'private-output ' + evidence.START
        self.api.body = original
        with patch.object(self.api, 'get', return_value=evidence.Reply(403, None)):
            rc, _, _ = self.execute()
        self.assertEqual(rc, 2)
        self.assert_failure('issue_read', 'issue_read_unavailable')
        rc, _, _ = self.execute()
        self.assertEqual(rc, 2)
        self.assert_failure('issue_reconciliation', 'aggregate_section_invalid')
        self.assertEqual(self.api.body, original)
        self.assertFalse(self.api.writes)

    def test_ambiguous_issue_write_is_not_retried_or_reported_as_unchanged(self):
        with patch.object(self.api, 'request', side_effect=OSError('private-output')) as request:
            rc, _, _ = self.execute()
        self.assertEqual(rc, 2)
        request.assert_called_once()
        self.assertEqual(request.call_args.args[:2], ('PATCH', f'/repos/{evidence.SOURCE_REPOSITORY}/issues/16'))
        self.assert_failure('issue_write', 'issue_update_unavailable')

    def test_reconciles_verified_bytes_only_and_preserves_freshness_summary(self):
        rc, verify, api = self.execute()
        self.assertEqual(rc, 0)
        verify.assert_called_once()
        api.assert_called_once_with('synthetic', max_requests=2)
        self.assertIn('**fresh**', self.summary.read_text())
        self.assertIn(evidence.markdown(self.report), self.api.body)
        self.assertEqual(len(self.api.writes), 1)
        self.assertTrue(json.loads(self.output.getvalue())['producer_run_verified'])

    def test_missing_proof_or_mismatched_attempt_never_touches_issue_or_summary(self):
        def unavailable():
            raise attestation.ProcessError('private-output')

        for kwargs in ({'digest': 'b' * 64}, {'attempt': 1}, {'native': unavailable},
                       {'raw': b'x' * (256 * 1024 + 1)}):
            with self.subTest(keys=tuple(kwargs)):
                rc, verify, api = self.execute(**kwargs)
                self.assertEqual(rc, 2)
                api.assert_not_called()
                self.assertFalse(self.summary.exists())
                self.assertNotIn('private-output', self.output.getvalue())
                if 'digest' in kwargs or 'raw' in kwargs:
                    verify.assert_not_called()

    def test_even_attested_claims_require_matching_identity_schema_and_scope(self):
        for changes in ({'source_sha': 'b' * 40}, {'source_run_id': 124},
                        {'unpublished': 'private-output'}, {'inventory_complete_for_declared_scope': False}):
            with self.subTest(keys=tuple(changes)):
                rc, verify, api = self.execute(raw=evidence.canonical(self.report | changes))
                verify.assert_called_once()
                self.assertEqual(rc, 2)
                api.assert_not_called()
                self.assertNotIn('private-output', self.output.getvalue())
        rc, _, api = self.execute(raw=b'{"source_run_id":42,' + self.raw[1:])
        self.assertEqual(rc, 2)
        api.assert_not_called()

    def test_expiry_at_verification_or_during_issue_read_blocks_patch(self):
        expires = evidence.stamp(self.report['expires_at'])
        rc, _, api = self.execute(now=expires)
        self.assertEqual(rc, 2)
        api.assert_not_called()
        self.assertIn('**expired**', self.summary.read_text())
        self.assert_failure('freshness', 'aggregate_expired')

        def slow_read(path):
            publisher.datetime.now.return_value = expires
            return evidence.Reply(200, {'body': self.api.body})

        for identical in (False, True):
            with self.subTest(identical=identical), patch.object(self.api, 'get', side_effect=slow_read) as get:
                if identical:
                    self.api.body = evidence.reconcile_text(self.api.body, evidence.markdown(self.report))
                rc, _, _ = self.execute(now=expires - timedelta(seconds=1))
                get.assert_called_once()
                self.assertEqual(rc, 2)
                self.assertFalse(self.api.writes)
                self.assert_failure('freshness', 'aggregate_expired')


if __name__ == '__main__':
    unittest.main()
