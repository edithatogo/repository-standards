"""A receipt can age; evaluating it must never renew its evidence."""
from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import estate_evidence as evidence
import estate_evidence_freshness as freshness
import test_estate_evidence as cases


def public_receipt():
    return evidence.public_report(cases.PublicationTests().snapshot())


class FreshnessTests(unittest.TestCase):
    def test_public_owner_receipt_explains_its_denominator(self):
        snapshot = cases.PublicationTests().snapshot()
        snapshot['scope'] = evidence.PUBLIC_SCOPE
        snapshot['discovery']['source'] = 'public_owned'
        snapshot['repositories'] = [evidence.empty_row(cases.repository(), cases.NOW)]
        report = evidence.public_report(snapshot)
        text = freshness.markdown(freshness.assess_public_report(report, now=cases.NOW))
        self.assertIn('public owner scope', text)
        self.assertNotIn('credential-visible scope', text)

    def test_freshness_preserves_original_identity_dates_and_counts(self):
        report = public_receipt()
        original = copy.deepcopy(report)
        result = freshness.assess_public_report(report, now=cases.NOW + timedelta(hours=1))
        self.assertEqual(result['state'], 'fresh')
        for key in ('generated_at', 'expires_at', 'source_sha', 'source_run_id', 'counts', 'controls'):
            self.assertEqual(result[key], original[key])
        self.assertEqual(report, original)
        self.assertNotEqual(result['evaluated_at'], result['generated_at'])
        self.assertEqual(result['source_run_url'],
                         'https://github.com/edithatogo/repository-standards/actions/runs/123')
        result['controls']['current_ci']['pass'] = 99
        self.assertEqual(report, original)

    def test_expiry_boundary_and_later_evaluation_never_extend_window(self):
        report = public_receipt()
        expires = evidence.stamp(report['expires_at'])
        for delta, state in ((timedelta(microseconds=-1), 'fresh'), (timedelta(0), 'expired'),
                             (timedelta(days=30), 'expired')):
            with self.subTest(delta=delta):
                result = freshness.assess_public_report(report, now=expires + delta)
                self.assertEqual(result['state'], state)
                self.assertEqual(result['expires_at'], report['expires_at'])
                self.assertEqual(result['controls'], report['controls'])
        text = freshness.markdown(result)
        self.assertIn('Expired observations are unavailable as current evidence', text)
        self.assertIn('retain their original observation time', text)

    def test_partial_inventory_is_explicit_and_freshness_is_not_compliance(self):
        report = public_receipt()
        report['inventory_complete_for_declared_scope'] = False
        result = freshness.assess_public_report(report, now=cases.NOW)
        self.assertEqual(result['state'], 'fresh')
        self.assertFalse(result['inventory_complete_for_declared_scope'])
        self.assertIsNone(result['unobservable_owned_total'])
        self.assertEqual(result['assurance'], 'not_certified')
        self.assertIn('**false**', freshness.markdown(result))

    def test_future_generation_naive_or_non_utc_now_are_invalid(self):
        for now in (cases.NOW - timedelta(microseconds=1), datetime(2026, 11, 14),
                    datetime.fromisoformat('2026-11-14T16:00:00+10:00')):
            with self.subTest(now=now):
                result = freshness.assess_public_report(public_receipt(), now=now)
                self.assertEqual(result['state'], 'invalid')
                self.assertNotIn('source_sha', result)
                self.assertNotIn('generated_at', result)

    def test_invalid_envelopes_counts_and_private_fields_are_not_echoed(self):
        mutations = (
            lambda r: r.update(expires_at=r['generated_at']),
            lambda r: r.update(expires_at=(cases.NOW + timedelta(days=2)).isoformat()),
            lambda r: r.update(generated_at='private-invalid-date'),
            lambda r: r.update(source_sha='private-invalid-sha'),
            lambda r: r.update(private_repository='private-marker'),
            lambda r: r['controls']['current_ci'].update(pass_=1),
            lambda r: r['controls']['enforcement'].update({'pass': 1, 'unknown': 0}),
            lambda r: r['controls']['current_ci'].update({'unknown': 2}),
        )
        for mutate in mutations:
            report = public_receipt()
            mutate(report)
            with self.subTest(report=report):
                result = freshness.assess_public_report(report, now=cases.NOW)
                self.assertEqual(result['state'], 'invalid')
                self.assertNotIn('source_sha', result)
                self.assertNotIn('private-', json.dumps(result))
                self.assertNotIn('private-', freshness.markdown(result))

    def test_run_zero_does_not_invent_a_source_link(self):
        report = public_receipt()
        report['source_run_id'] = 0
        result = freshness.assess_public_report(report, now=cases.NOW)
        self.assertEqual(result['state'], 'fresh')
        self.assertIsNone(result['source_run_url'])

    def test_invalid_validation_error_and_network_are_never_exposed_or_used(self):
        with patch.object(evidence.API, 'request', side_effect=AssertionError('unexpected network')):
            self.assertEqual(freshness.assess_public_report(public_receipt(), now=cases.NOW)['state'], 'fresh')
        with patch.object(evidence, 'schema_check', side_effect=ValueError('private-error-marker')):
            result = freshness.assess_public_report(public_receipt(), now=cases.NOW)
        self.assertEqual(result['state'], 'invalid')
        self.assertNotIn('private-error-marker', json.dumps(result))


class FreshnessCLITests(unittest.TestCase):
    def call(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = freshness.main(args)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_json_and_markdown_cli_create_new_outputs_and_keep_input_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'receipt.json'
            original = json.dumps(public_receipt())
            source.write_text(original)
            args = ['--report', str(source), '--now', cases.NOW.isoformat()]
            status, text, _ = self.call(args)
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(text)['state'], 'fresh')
            for form in ('json', 'markdown'):
                target = root / form
                status, text, _ = self.call(args + ['--format', form, '--output', str(target)])
                self.assertEqual(status, 0)
                self.assertEqual(text, '')
                self.assertIn('fresh', target.read_text())
                saved = target.read_bytes()
                self.assertEqual(self.call(args + ['--output', str(target)])[0], 2)
                self.assertEqual(target.read_bytes(), saved)
            self.assertEqual(source.read_text(), original)
            symlink = root / 'link'
            symlink.symlink_to(source)
            self.assertEqual(self.call(args + ['--output', str(symlink)])[0], 2)
            self.assertEqual(source.read_text(), original)

    def test_expired_exit_code_has_historical_dates_and_no_new_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'receipt.json'
            report = public_receipt()
            source.write_text(json.dumps(report))
            status, text, _ = self.call(['--report', str(source), '--now',
                                        (cases.NOW + timedelta(days=2)).isoformat()])
            self.assertEqual(status, 1)
            result = json.loads(text)
            self.assertEqual(result['state'], 'expired')
            self.assertEqual(result['generated_at'], report['generated_at'])
            self.assertEqual(result['expires_at'], report['expires_at'])

    def test_malformed_duplicate_large_and_missing_input_are_redacted(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'private-input.json'
            duplicate = json.dumps(public_receipt()).replace('"source_run_id": 123',
                                                              '"source_run_id": 123, "source_run_id": 123')
            for raw in ('private-marker', duplicate,
                        ' ' * (freshness.MAX_REPORT_BYTES + 1)):
                source.write_text(raw)
                status, text, error = self.call(['--report', str(source), '--now', cases.NOW.isoformat()])
                self.assertEqual(status, 2)
                self.assertEqual(json.loads(text)['state'], 'invalid')
                self.assertNotIn('private-', text + error)
            source.unlink()
            status, text, error = self.call(['--report', str(source)])
            self.assertEqual(status, 2)
            self.assertNotIn(str(source), text + error)

    def test_invalid_cli_arguments_are_not_echoed(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
            freshness.main(['--report', 'unused', '--format', 'private-invalid-format'])
        self.assertEqual(error.exception.code, 2)
        self.assertNotIn('private-invalid-format', stderr.getvalue())
        self.assertEqual(json.loads(stderr.getvalue())['reason'], 'invalid_freshness_arguments')


if __name__ == '__main__':
    unittest.main()
