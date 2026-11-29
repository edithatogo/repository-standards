import hashlib
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import attested_evidence as evidence


RAW = b'{"fixture":"synthetic"}'
CONTEXT = dict(expected_digest=hashlib.sha256(RAW).hexdigest(),
               producer_repository='owner/example', producer_revision='a' * 40,
               workflow='collect.yml')


class AttestationTests(unittest.TestCase):
    def verify(self, raw=RAW, **changes):
        return evidence.authenticate_bytes(raw, **dict(CONTEXT, **changes))

    def test_native_verifier_receives_exact_bytes_and_trusted_constraints(self):
        def native(args, **kwargs):
            self.assertEqual(args[:3], ['gh', 'attestation', 'verify'])
            self.assertEqual(Path(args[3]).read_bytes(), RAW)
            expected = {'--repo': 'owner/example', '--source-digest': 'a' * 40,
                        '--signer-digest': 'a' * 40, '--source-ref': 'refs/heads/main',
                        '--signer-workflow': 'owner/example/.github/workflows/collect.yml',
                        '--hostname': 'github.com', '--predicate-type': 'https://slsa.dev/provenance/v1',
                        '--cert-oidc-issuer': 'https://token.actions.githubusercontent.com'}
            for flag, value in expected.items():
                self.assertEqual(args[args.index(flag) + 1], value)
            self.assertIn('--deny-self-hosted-runners', args)
            self.assertNotIn('--bundle', args)
            self.assertNotIn('--custom-trusted-root', args)
            self.assertEqual(kwargs['timeout'], 120)
            self.assertNotEqual(kwargs.get('shell'), True)
            self.assertEqual(kwargs['env']['GH_PROMPT_DISABLED'], '1')
            return subprocess.CompletedProcess(args, 0)
        with patch.object(evidence.subprocess, 'run', side_effect=native):
            result = self.verify()
        self.assertTrue(result['producer_attestation_verified'])
        self.assertFalse(result['producer_run_verified'])
        self.assertFalse(result['snapshot_verified'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['artifact_sha256'], CONTEXT['expected_digest'])

    def test_substituted_bytes_never_reach_native_verification(self):
        with patch.object(evidence.subprocess, 'run') as run:
            with self.assertRaisesRegex(evidence.AttestationError, 'digest_mismatch'):
                self.verify(b'{"fixture":"different"}')
            run.assert_not_called()

    def test_untrusted_policy_arguments_rejected(self):
        with patch.object(evidence.subprocess, 'run') as run:
            for change in ({'producer_repository': '--owner/example'},
                           {'producer_revision': 'a' * 7}, {'workflow': '../collect.yml'},
                           {'workflow': 'https://example.org/collect.yml'},
                           {'expected_digest': 'invalid'}):
                with self.subTest(change=change), self.assertRaises(evidence.AttestationError):
                    self.verify(**change)
            run.assert_not_called()

    def test_nonzero_missing_binary_and_timeout_are_not_verified(self):
        for failure in (subprocess.CompletedProcess([], 1), FileNotFoundError('private-path'),
                        subprocess.TimeoutExpired(['gh'], 120)):
            kwargs = {'side_effect': failure} if isinstance(failure, Exception) else {'return_value': failure}
            with self.subTest(failure=type(failure)), patch.object(evidence.subprocess, 'run', **kwargs):
                with self.assertRaisesRegex(evidence.AttestationError, 'attestation_unverified'):
                    self.verify()

    def test_empty_and_oversized_inputs_are_rejected(self):
        with patch.object(evidence.subprocess, 'run') as run:
            for raw in (b'', b'x' * (evidence.MAX_BYTES + 1)):
                with self.assertRaisesRegex(evidence.AttestationError, 'artifact_size'):
                    self.verify(raw)
            run.assert_not_called()


class RunBindingTests(unittest.TestCase):
    def response(self, *, run_id=42, attempt=3, digest=None, invocation=None):
        certificate = {'runInvocationURI': invocation or
                       f'https://github.com/owner/example/actions/runs/{run_id}/attempts/{attempt}'}
        return {'verificationResult': {
            'signature': {'certificate': certificate},
            'statement': {'subject': [{'name': 'inventory.zip',
                                       'digest': {'sha256': digest or CONTEXT['expected_digest']}}]}}}

    def verify(self, **changes):
        context = dict(CONTEXT, expected_run_id=42, expected_run_attempt=3)
        return evidence.authenticate_bytes(RAW, **dict(context, **changes))

    def test_run_context_requires_a_paired_positive_integer_identity(self):
        changes = [dict(expected_run_id=None, expected_run_attempt=3),
                   dict(expected_run_id=42, expected_run_attempt=None)]
        for key in ('expected_run_id', 'expected_run_attempt'):
            changes.extend({key: value} for value in (True, False, 0, -1, 2**63, '42'))
        with patch.object(evidence.subprocess, 'run') as run:
            for change in changes:
                with self.subTest(change=change), self.assertRaisesRegex(
                        evidence.AttestationError, '^invalid_trusted_context$'):
                    self.verify(**change)
            run.assert_not_called()

    def test_verified_certificate_run_and_subject_are_bound_together(self):
        def native(args, **kwargs):
            self.assertEqual(args[:3], ['gh', 'attestation', 'verify'])
            self.assertEqual(Path(args[3]).read_bytes(), RAW)
            self.assertEqual(args[args.index('--format') + 1], 'json')
            self.assertEqual(kwargs['timeout'], 120)
            self.assertEqual(kwargs['limit'], evidence.MAX_VERIFICATION_OUTPUT)
            self.assertEqual(kwargs['env']['GH_PROMPT_DISABLED'], '1')
            self.assertEqual(Path(kwargs['cwd']), Path(args[3]).parent)
            return json.dumps([self.response()]).encode()
        with patch.object(evidence, 'run_bounded', side_effect=native):
            result = self.verify()
        self.assertTrue(result['producer_attestation_verified'])
        self.assertTrue(result['producer_run_verified'])
        self.assertFalse(result['snapshot_verified'])
        self.assertFalse(result['write_authorized'])

    def test_wrong_run_attempt_repository_and_subject_are_rejected(self):
        cases = [self.response(run_id=43), self.response(attempt=2),
                 self.response(invocation='https://github.com/other/example/actions/runs/42/attempts/3'),
                 self.response(invocation='https://github.com/owner/example/actions/runs/42/attempts/3/'),
                 self.response(digest='b' * 64)]
        for response in cases:
            with self.subTest(response=response), patch.object(
                    evidence, 'run_bounded', return_value=json.dumps([response]).encode()):
                with self.assertRaisesRegex(evidence.AttestationError, '^attestation_run_mismatch$'):
                    self.verify()

    def test_workflow_controlled_predicate_cannot_replace_certificate_invocation(self):
        response = self.response(attempt=2)
        response['verificationResult']['statement']['predicate'] = {
            'runDetails': {'metadata': {'invocationId':
                'https://github.com/owner/example/actions/runs/42/attempts/3'}}}
        with patch.object(evidence, 'run_bounded', return_value=json.dumps([response]).encode()):
            with self.assertRaisesRegex(evidence.AttestationError, '^attestation_run_mismatch$'):
                self.verify()

    def test_subject_and_certificate_from_different_results_cannot_be_combined(self):
        responses = [self.response(digest='b' * 64), self.response(attempt=2)]
        with patch.object(evidence, 'run_bounded', return_value=json.dumps(responses).encode()):
            with self.assertRaisesRegex(evidence.AttestationError, '^attestation_run_mismatch$'):
                self.verify()

    def test_one_matching_verified_result_can_coexist_with_another_attempt(self):
        with patch.object(evidence, 'run_bounded', return_value=json.dumps(
                [self.response(attempt=2), self.response()]).encode()):
            self.assertTrue(self.verify()['producer_run_verified'])

    def test_missing_or_malformed_verified_output_cannot_pass(self):
        missing_certificate = self.response()
        missing_certificate['verificationResult']['signature']['certificate'] = {}
        malformed_subjects = self.response()
        malformed_subjects['verificationResult']['statement']['subject'] = 'private-output'
        bodies = [b'', b'private-output', b'[]', b'{}', b'[true]', b'[{}]', b'\xff',
                  b'[{"verificationResult":NaN}]',
                  b'[{"verificationResult":{},"verificationResult":{}}]',
                  json.dumps([missing_certificate]).encode(),
                  json.dumps([malformed_subjects]).encode(),
                  json.dumps([self.response()] * 11).encode(),
                  b' ' * (256 * 1024 + 1)]
        for body in bodies:
            with self.subTest(body=body[:64]), patch.object(evidence, 'run_bounded', return_value=body):
                with self.assertRaisesRegex(evidence.AttestationError, '^attestation_result_invalid$'):
                    self.verify()

    def test_native_failure_does_not_become_a_run_mismatch(self):
        with patch.object(evidence, 'run_bounded', side_effect=evidence.ProcessError('private-output')):
            with self.assertRaisesRegex(evidence.AttestationError, '^attestation_unverified$'):
                self.verify()

    def test_staged_byte_mutation_cannot_be_hidden_by_verified_output(self):
        def native(args, **kwargs):
            Path(args[3]).write_bytes(b'changed')
            return json.dumps([self.response()]).encode()
        with patch.object(evidence, 'run_bounded', side_effect=native):
            with self.assertRaisesRegex(evidence.AttestationError, '^attestation_unverified$'):
                self.verify()


class ReceiptBindingTests(unittest.TestCase):
    def inspect(self, **changes):
        import json
        from datetime import UTC, datetime
        data = dict(schema_version=1, repository='owner/target', revision='b' * 40,
                    generated_at='2026-11-27T09:30:00Z', result='pass',
                    checks=[dict(name='tests', result='pass')])
        data.update(changes)
        raw = json.dumps(data).encode()
        return evidence.inspect_attested_receipt(
            raw, expected_digest=hashlib.sha256(raw).hexdigest(),
            producer_repository='owner/example', producer_revision='a' * 40, workflow='collect.yml',
            repository='owner/target', revision='b' * 40, required_checks=['tests'],
            not_before=datetime(2026, 11, 27, 9, tzinfo=UTC),
            now=datetime(2026, 11, 27, 10, tzinfo=UTC))

    def test_same_byte_receipt_binding_does_not_establish_check_truth(self):
        with patch.object(evidence.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)):
            result = self.inspect()
        self.assertTrue(result['producer_attestation_verified'])
        self.assertFalse(result['provenance_verified'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['result'], 'pass')

    def test_claimed_green_and_wrong_target_cannot_override_semantic_checks(self):
        from verify_receipt import ReceiptError
        with patch.object(evidence.subprocess, 'run') as run:
            for change in ({'revision': 'c' * 40}, {'checks': [dict(name='tests', result='fail')]},
                           {'generated_at': '2026-11-27T08:00:00Z'}, {'checks': [dict(name='other', result='pass')]}):
                with self.subTest(change=change), self.assertRaises(ReceiptError):
                    self.inspect(**change)
            run.assert_not_called()
