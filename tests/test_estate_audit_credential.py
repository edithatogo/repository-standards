"""Explicit read-only App scope, secret isolation and cleanup counterexamples."""
from __future__ import annotations

import base64
import http.client
import io
import json
import os
import subprocess
import tempfile
import urllib.error
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import estate_audit_credential as credential


NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)
SYNTHETIC_TOKEN = 'synthetic-installation-token'


def environment():
    return {
        'ESTATE_AUDIT_AUTH_MODE': 'app',
        'ESTATE_AUDIT_APP_ID': '41',
        'ESTATE_AUDIT_INSTALLATION_ID': '73',
        'ESTATE_AUDIT_OWNER': 'example-owner',
        'ESTATE_AUDIT_REPOSITORY_IDS': '[101, 102]',
        'ESTATE_AUDIT_APP_PRIVATE_KEY': 'synthetic-key',
        'ESTATE_AUDIT_TOKEN': 'unused-explicit-token',
        'GH_TOKEN': 'unrelated-token',
        'GITHUB_TOKEN': 'job-token',
    }


def repository(identifier):
    return {'id': identifier, 'owner': {'login': 'example-owner'}}


def responses():
    return [
        {'id': 41, 'owner': {'login': 'example-owner'},
         'permissions': dict(credential.READ_PERMISSIONS)},
        {'id': 73, 'app_id': 41, 'account': {'login': 'example-owner'},
         'permissions': dict(credential.READ_PERMISSIONS),
         'suspended_at': None, 'repository_selection': 'selected'},
        {'token': SYNTHETIC_TOKEN,
         'expires_at': (NOW + timedelta(hours=1)).isoformat(),
         'permissions': dict(credential.READ_PERMISSIONS),
         'repository_selection': 'selected',
         'repositories': [repository(101), repository(102)]},
        None,
    ]


class AuditCredentialTests(unittest.TestCase):
    def run_app(self, replies=None, collector=None, env=None):
        api = Mock()
        api.request.side_effect = responses() if replies is None else replies
        collect = collector or Mock(return_value=0)
        settings = environment() if env is None else env
        code = credential.run([], settings, api=api, signer=Mock(return_value='signed-jwt'),
                              collector=collect, now=NOW)
        return code, api, collect, settings

    def test_mint_requests_exact_ids_and_explicit_read_permissions_then_revokes(self):
        code, api, collect, settings = self.run_app()
        self.assertEqual(code, 0)
        self.assertEqual(api.request.call_args_list[2].args,
                         ('POST', '/app/installations/73/access_tokens', 'signed-jwt', 201))
        self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
            'repository_ids': [101, 102], 'permissions': credential.READ_PERMISSIONS})
        collect.assert_called_once_with(SYNTHETIC_TOKEN, [], 'example-owner')
        self.assertEqual(api.request.call_args_list[-1].args,
                         ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))
        self.assertFalse(any(name in settings for name in credential.SENSITIVE_ENV))

    def test_token_mode_never_attempts_app_fallback_and_scrubs_other_credentials(self):
        env = environment()
        env['ESTATE_AUDIT_AUTH_MODE'] = ''
        api, collector = Mock(), Mock(return_value=3)
        code = credential.run([], env, api=api, signer=Mock(), collector=collector, now=NOW)
        self.assertEqual(code, 3)
        api.request.assert_not_called()
        collector.assert_called_once_with('unused-explicit-token', [], 'example-owner')
        self.assertFalse(any(name in env for name in credential.SENSITIVE_ENV))

    def test_missing_explicit_token_cannot_use_default_token_or_app_key(self):
        env = environment()
        env['ESTATE_AUDIT_AUTH_MODE'] = 'token'
        env['ESTATE_AUDIT_TOKEN'] = ''
        with self.assertRaisesRegex(credential.CredentialError, '^estate_credential_unavailable$'):
            self.run_app(env=env)

    def test_invalid_scope_or_identity_is_rejected_before_signing_or_api(self):
        cases = {
            'ESTATE_AUDIT_REPOSITORY_IDS': ['', '[]', '[1,1]', '[true]', '[0]', '[-1]',
                                            '["101"]', '{}', json.dumps(list(range(1, 502)))],
            'ESTATE_AUDIT_APP_ID': ['', '0', '-1', '41/other', 'true'],
            'ESTATE_AUDIT_INSTALLATION_ID': ['', '0', '73?extra=1'],
            'ESTATE_AUDIT_OWNER': ['', 'other/owner', 'owner\n'],
            'ESTATE_AUDIT_APP_PRIVATE_KEY': [''],
            'ESTATE_AUDIT_AUTH_MODE': ['auto', 'anything'],
        }
        for key, values in cases.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    env, api, signer = environment(), Mock(), Mock()
                    env[key] = value
                    with self.assertRaises(credential.CredentialError):
                        credential.run([], env, api=api, signer=signer, collector=Mock(), now=NOW)
                    signer.assert_not_called()
                    api.request.assert_not_called()

    def test_wrong_app_installation_owner_suspension_or_permission_stops_before_mint(self):
        changes = [
            (0, 'id', 99), (0, 'owner', {'login': 'other-owner'}),
            (1, 'id', 99), (1, 'app_id', 99),
            (1, 'account', {'login': 'other-owner'}),
            (1, 'suspended_at', '2026-12-01T00:00:00Z'),
            (1, 'repository_selection', 'all'),
            (0, 'permissions', dict(credential.READ_PERMISSIONS, contents='write')),
            (1, 'permissions', dict(credential.READ_PERMISSIONS, issues='read')),
            (1, 'permissions', {'contents': 'read'}),
        ]
        for index, field, value in changes:
            with self.subTest(index=index, field=field, value=value):
                rows, api = responses(), Mock()
                rows[index][field] = value
                api.request.side_effect = rows
                with self.assertRaises(credential.CredentialError):
                    credential.run([], environment(), api=api, signer=Mock(return_value='jwt'),
                                   collector=Mock(), now=NOW)
                self.assertTrue(all(call.args[0] == 'GET' for call in api.request.call_args_list))

    def test_minted_scope_permission_or_expiry_mismatch_revokes_without_collecting(self):
        changes = {
            'repositories': [[], [repository(101)], [repository(101), repository(101)],
                             [repository(101), repository(102), repository(103)],
                             [repository(101), {'id': 102, 'owner': {'login': 'other'}}]],
            'permissions': [dict(credential.READ_PERMISSIONS, contents='write'),
                            dict(credential.READ_PERMISSIONS, issues='read'), {}],
            'repository_selection': ['all', None],
            'expires_at': ['not-a-date', NOW.isoformat(),
                           (NOW + timedelta(days=1)).isoformat()],
        }
        for key, values in changes.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    rows, api, collect = responses(), Mock(), Mock()
                    rows[2][key] = value
                    api.request.side_effect = rows
                    with self.assertRaises(credential.CredentialError):
                        credential.run([], environment(), api=api, signer=Mock(return_value='jwt'),
                                       collector=collect, now=NOW)
                    collect.assert_not_called()
                    self.assertEqual(api.request.call_args_list[-1].args,
                                     ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_implicit_metadata_read_is_accepted_but_no_other_permission_is_inherited(self):
        rows = responses()
        for row in rows[:3]:
            del row['permissions']['metadata']
        self.assertEqual(self.run_app(replies=rows)[0], 0)

    def test_failed_collection_and_exception_both_revoke(self):
        self.assertEqual(self.run_app(collector=Mock(return_value=3))[0], 3)
        api = Mock()
        api.request.side_effect = responses()
        with self.assertRaisesRegex(RuntimeError, 'synthetic collector failure'):
            credential.run([], environment(), api=api, signer=Mock(return_value='jwt'),
                           collector=Mock(side_effect=RuntimeError('synthetic collector failure')),
                           now=NOW)
        self.assertEqual(api.request.call_args_list[-1].args[0:2],
                         ('DELETE', '/installation/token'))

    def test_revoke_failure_cannot_be_reported_as_success(self):
        rows = responses()
        rows[-1] = credential.CredentialError('audit_app_http_failure')
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_revocation_failed$'):
            self.run_app(replies=rows)

    def test_non_main_or_untrusted_event_cannot_mint(self):
        for ref, event in [('refs/pull/1/merge', 'pull_request'),
                           ('refs/heads/main', 'pull_request_target'),
                           ('refs/heads/feature', 'workflow_dispatch')]:
            with self.subTest(ref=ref, event=event):
                env = environment()
                env.update(GITHUB_ACTIONS='true', GITHUB_REF=ref, GITHUB_EVENT_NAME=event)
                with self.assertRaisesRegex(credential.CredentialError, '^audit_credential_untrusted_run$'):
                    self.run_app(env=env)

    def test_collector_subprocess_gets_token_but_no_key_other_token_or_scope(self):
        with patch.dict(os.environ, {'KEEP': 'kept'}, clear=True), \
                patch.object(credential.subprocess, 'run', return_value=Mock(returncode=0)) as run:
            self.assertEqual(credential.collect(SYNTHETIC_TOKEN, ['--workers', '2'], 'example-owner'), 0)
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs['env'], {'KEEP': 'kept', 'ESTATE_AUDIT_TOKEN': SYNTHETIC_TOKEN})
        self.assertEqual(run.call_args.args[0][-2:], ['--owner', 'example-owner'])
        self.assertNotIn(SYNTHETIC_TOKEN, repr(run.call_args.args))
        self.assertEqual(kwargs['timeout'], 2400)

    def test_cli_emits_only_fixed_reason_on_expected_failure(self):
        stream = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(stream):
            self.assertEqual(credential.main([]), 2)
        self.assertEqual(json.loads(stream.getvalue()), {'error': 'estate_credential_unavailable'})

    def test_reviewed_registration_config_matches_the_enforced_permissions(self):
        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / 'config/estate-audit-app.json').read_text())
        self.assertEqual(config['permissions'], credential.READ_PERMISSIONS)
        self.assertEqual(config['repository_selection'], 'selected')
        self.assertIs(config['public'], False)
        self.assertIs(config['webhooks_enabled'], False)


class AppTransportTests(unittest.TestCase):
    def test_destination_and_method_allowlist_precedes_network(self):
        for method, path in [('GET', 'https://other.invalid/app'), ('GET', '//other.invalid'),
                             ('GET', '/app/installations'), ('POST', '/app/installations/1'),
                             ('DELETE', '/app/installations/1'), ('PATCH', '/repos/owner/repo'),
                             ('GET', '/app\n'), ('GET', '/app/installations/1?extra=1')]:
            with self.subTest(method=method, path=path):
                api = credential.AppAPI()
                api.opener = Mock()
                with self.assertRaisesRegex(credential.CredentialError, '^audit_app_unsafe_request$'):
                    api.request(method, path, 'synthetic', 200)
                api.opener.open.assert_not_called()

    def test_redirect_or_api_denial_never_exposes_body_or_follows_location(self):
        for status in (302, 401, 403, 429, 500):
            with self.subTest(status=status):
                api = credential.AppAPI()
                api.opener = Mock()
                body = io.BytesIO(b'private remote error and synthetic token')
                api.opener.open.side_effect = urllib.error.HTTPError(
                    'https://api.github.com/app', status, 'private reason',
                    {'Location': 'https://other.invalid'}, body)
                with self.assertRaisesRegex(credential.CredentialError, '^audit_app_http_failure$'):
                    api.request('GET', '/app', 'synthetic', 200)
                self.assertTrue(body.closed)
                api.opener.open.assert_called_once()

    def test_oversized_or_invalid_response_is_not_reused(self):
        for raw, reason in [(b'x' * (credential.MAX_RESPONSE + 1), 'audit_app_response_too_large'),
                            (b'not json', 'audit_app_invalid_response'),
                            (b'{"permissions":{},"permissions":{"contents":"read"}}',
                             'audit_app_invalid_response'),
                            (b'{"id":NaN}', 'audit_app_invalid_response'),
                            (b'[' * 1100 + b']' * 1100, 'audit_app_invalid_response')]:
            with self.subTest(reason=reason):
                api = credential.AppAPI()
                api.opener = Mock()
                response = Mock(status=200)
                response.read.return_value = raw
                context = api.opener.open.return_value
                context.__enter__ = Mock(return_value=response)
                context.__exit__ = Mock(return_value=False)
                with self.assertRaisesRegex(credential.CredentialError, '^' + reason + '$'):
                    api.request('GET', '/app', 'synthetic', 200)

    def test_truncated_transport_is_reduced_to_fixed_reason(self):
        api = credential.AppAPI()
        api.opener = Mock()
        api.opener.open.side_effect = http.client.IncompleteRead(b'private body')
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_transport_unavailable$'):
            api.request('GET', '/app', 'synthetic', 200)

    def test_environment_proxies_are_not_credential_destinations(self):
        with patch.dict(os.environ, {'https_proxy': 'https://untrusted.invalid'}):
            api = credential.AppAPI()
        self.assertFalse(any(isinstance(handler, credential.urllib.request.ProxyHandler)
                             and handler.proxies for handler in api.opener.handlers))

    def test_token_header_injection_is_rejected(self):
        api = credential.AppAPI()
        api.opener = Mock()
        for token in ('bad\nheader', 'space token', '', 'x' * 16385):
            with self.subTest(length=len(token)), self.assertRaises(credential.CredentialError):
                api.request('GET', '/app', token, 200)
        api.opener.open.assert_not_called()


@unittest.skipUnless(hasattr(os, 'memfd_create') and Path('/usr/bin/openssl').is_file(),
                     'hosted Linux OpenSSL signing capability is required')
class NativeSigningTests(unittest.TestCase):
    @staticmethod
    def private_key(algorithm, option):
        return subprocess.run(['/usr/bin/openssl', 'genpkey', '-algorithm', algorithm,
                               '-pkeyopt', option], capture_output=True,
                              timeout=15, check=True).stdout

    def assert_rs256_signature(self, key):
        public = subprocess.run(['/usr/bin/openssl', 'pkey', '-pubout'], input=key,
                                capture_output=True, timeout=10, check=True).stdout
        scope = credential.AppScope(41, 73, 'example-owner', (101, 102), key.decode('ascii'))
        token = credential.sign_jwt(scope, NOW)
        header, claims, signature = token.split('.')
        def decode(value):
            return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))

        self.assertEqual(json.loads(decode(header)), {'alg': 'RS256', 'typ': 'JWT'})
        self.assertEqual(json.loads(decode(claims)), {
            'iat': int(NOW.timestamp()) - 60, 'exp': int(NOW.timestamp()) + 540, 'iss': '41'})
        with tempfile.TemporaryDirectory(prefix='audit-public-signature-') as directory:
            root = Path(directory)
            (root / 'public.pem').write_bytes(public)
            (root / 'signature').write_bytes(decode(signature))
            result = subprocess.run(['/usr/bin/openssl', 'dgst', '-sha256', '-verify',
                                     str(root / 'public.pem'), '-signature', str(root / 'signature')],
                                    input=(header + '.' + claims).encode('ascii'),
                                    capture_output=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0)

    def test_signature_and_claims_verify_without_persisting_private_key(self):
        self.assert_rs256_signature(self.private_key('RSA', 'rsa_keygen_bits:2048'))

    def test_traditional_pkcs1_and_larger_rsa_keys_remain_compatible(self):
        key = self.private_key('RSA', 'rsa_keygen_bits:3072')
        traditional = subprocess.run(['/usr/bin/openssl', 'rsa', '-traditional'],
                                     input=key, capture_output=True,
                                     timeout=10, check=True).stdout
        self.assertTrue(traditional.startswith(b'-----BEGIN RSA PRIVATE KEY-----'))
        self.assert_rs256_signature(traditional)

    def test_weak_or_non_rsa_keys_are_rejected_before_signing(self):
        for algorithm, option in [('RSA', 'rsa_keygen_bits:1024'),
                                  ('RSA', 'rsa_keygen_bits:2047'),
                                  ('EC', 'ec_paramgen_curve:prime256v1')]:
            with self.subTest(algorithm=algorithm, option=option):
                key = self.private_key(algorithm, option)
                scope = credential.AppScope(41, 73, 'example-owner', (101,),
                                            key.decode('ascii'))
                with patch.object(credential.subprocess, 'run', wraps=subprocess.run) as run:
                    with self.assertRaisesRegex(credential.CredentialError,
                                                '^audit_app_signing_failed$'):
                        credential.sign_jwt(scope, NOW)
                self.assertNotIn('dgst', [call.args[0][1] for call in run.call_args_list])

    def test_rsa_pss_key_cannot_emit_a_token_labelled_rs256(self):
        key = self.private_key('RSA-PSS', 'rsa_keygen_bits:2048')
        scope = credential.AppScope(41, 73, 'example-owner', (101,), key.decode('ascii'))
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_signing_failed$'):
            credential.sign_jwt(scope, NOW)

    def test_rejected_key_cli_has_no_key_diagnostics_or_api_request(self):
        settings = environment()
        settings['ESTATE_AUDIT_APP_PRIVATE_KEY'] = self.private_key(
            'RSA', 'rsa_keygen_bits:1024').decode('ascii')
        stdout, stderr, api = io.StringIO(), io.StringIO(), Mock()
        with patch.dict(os.environ, settings, clear=True), \
                patch.object(credential, 'AppAPI', return_value=api), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(credential.main([]), 2)
        self.assertEqual(json.loads(stdout.getvalue()), {'error': 'audit_app_signing_failed'})
        self.assertEqual(stderr.getvalue(), '')
        api.request.assert_not_called()

    def test_invalid_private_key_produces_fixed_error(self):
        scope = credential.AppScope(41, 73, 'example-owner', (101,), 'invalid synthetic key')
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_signing_failed$'):
            credential.sign_jwt(scope, NOW)


if __name__ == '__main__':
    unittest.main()
