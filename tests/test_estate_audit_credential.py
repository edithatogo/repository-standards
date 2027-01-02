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


def security_environment():
    env = environment()
    env.update(GITHUB_ACTIONS='true', GITHUB_REF='refs/heads/main',
               GITHUB_EVENT_NAME='workflow_dispatch',
               GITHUB_REPOSITORY='example-owner/consumer', GITHUB_REPOSITORY_ID='101')
    del env['ESTATE_AUDIT_TOKEN']
    return env


def security_responses():
    rows = responses()
    for row in rows[:2]:
        row['permissions'] = dict(credential.APP_PERMISSIONS)
    rows[2]['permissions'] = dict(credential.SECURITY_PERMISSIONS)
    rows[2]['repositories'] = [repository(101)]
    return rows


def settings_environment():
    env = security_environment()
    env.update(ESTATE_AUDIT_OWNER='edithatogo',
               ESTATE_AUDIT_REPOSITORY_IDS='[101, 1318044577]',
               GITHUB_REPOSITORY='edithatogo/repository-standards',
               GITHUB_REPOSITORY_ID='1318044577')
    return env


def settings_responses():
    rows = responses()
    rows[0]['owner'] = rows[1]['account'] = {'login': 'edithatogo'}
    rows[2]['permissions'] = dict(credential.SETTINGS_PERMISSIONS)
    rows[2]['repositories'] = [{
        'id': 1318044577, 'owner': {'login': 'edithatogo'},
        'full_name': 'edithatogo/repository-standards', 'private': False}]
    return rows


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

    def test_public_scope_intersects_but_never_expands_the_secret_allowlist(self):
        # 102 is outside public scope. 103 is public but was never authorized.
        visible = {'complete': True, 'repositories': [repository(101), repository(103)]}
        replies = responses()
        replies[2]['repositories'] = [dict(repository(101), private=False)]
        api, collect = Mock(), Mock(return_value=0)
        api.request.side_effect = replies
        with patch('estate_evidence.discover', return_value=visible) as discovery:
            code = credential.run(['--public-owner-only'], environment(), api=api,
                                  signer=Mock(return_value='signed-jwt'), collector=collect, now=NOW)
        self.assertEqual(code, 0)
        self.assertTrue(discovery.call_args.kwargs['public_owner_only'])
        self.assertNotIn('Authorization', discovery.call_args.args[0]._headers)
        self.assertEqual(api.request.call_args_list[2].kwargs['payload']['repository_ids'], [101])
        collect.assert_called_once_with(SYNTHETIC_TOKEN, ['--public-owner-only', '--selected-installation'],
                                        'example-owner', selection_digest=credential.hashlib.sha256(b'[101]').hexdigest())
        self.assertEqual(api.request.call_args_list[-1].args[0], 'DELETE')

    def test_public_scope_unavailable_or_empty_cannot_mint(self):
        for config in ({'complete': False}, {'complete': True, 'repositories': [repository(103)]}):
            api, signer = Mock(), Mock()
            with patch('estate_evidence.discover', return_value=config), self.assertRaises(credential.CredentialError):
                credential.run(['--public-owner-only'], environment(), api=api, signer=signer, now=NOW)
            api.request.assert_not_called()
            signer.assert_not_called()

    def test_public_scope_rechecks_issued_visibility_and_revokes(self):
        for flag in (True, None):
            replies = responses()
            replies[2]['repositories'] = [dict(repository(101), private=flag)]
            api, collect = Mock(), Mock()
            api.request.side_effect = replies
            visible = {'complete': True, 'repositories': [repository(101)]}
            with patch('estate_evidence.discover', return_value=visible), self.assertRaisesRegex(
                    credential.CredentialError, '^audit_app_token_visibility_mismatch$'):
                credential.run(['--public-owner-only'], environment(), api=api,
                               signer=Mock(return_value='signed-jwt'), collector=collect, now=NOW)
            collect.assert_not_called()
            self.assertEqual(api.request.call_args_list[-1].args[0], 'DELETE')

    def test_token_mode_never_attempts_app_fallback_and_scrubs_other_credentials(self):
        env = environment()
        env['ESTATE_AUDIT_AUTH_MODE'] = ''
        api, collector = Mock(), Mock(return_value=3)
        code = credential.run([], env, api=api, signer=Mock(), collector=collector, now=NOW)
        self.assertEqual(code, 3)
        api.request.assert_not_called()
        collector.assert_called_once_with('unused-explicit-token', [], 'example-owner')
        self.assertFalse(any(name in env for name in credential.SENSITIVE_ENV))

    def test_explicit_all_installation_still_mints_only_allowlisted_read_token(self):
        rows, env = responses(), environment()
        rows[1]['repository_selection'] = 'all'
        env['ESTATE_AUDIT_INSTALLATION_SELECTION'] = 'all'
        code, api, collect, _ = self.run_app(replies=rows, env=env)
        self.assertEqual(code, 0)
        self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
            'repository_ids': [101, 102], 'permissions': credential.READ_PERMISSIONS})
        collect.assert_called_once_with(SYNTHETIC_TOKEN, [], 'example-owner')
        self.assertEqual(api.request.call_args_list[-1].args,
                         ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_installation_selection_must_match_the_explicit_declaration(self):
        env, api = environment(), Mock()
        env['ESTATE_AUDIT_INSTALLATION_SELECTION'] = 'all'
        api.request.side_effect = responses()
        with self.assertRaisesRegex(credential.CredentialError, 'audit_app_installation_mismatch'):
            credential.run([], env, api=api, signer=Mock(return_value='jwt'),
                           collector=Mock(), now=NOW)
        self.assertEqual([call.args[0] for call in api.request.call_args_list], ['GET', 'GET'])

    def test_approved_all_installation_never_accepts_an_all_repository_token(self):
        rows, env, api, collect = responses(), environment(), Mock(), Mock()
        env['ESTATE_AUDIT_INSTALLATION_SELECTION'] = 'all'
        rows[1]['repository_selection'] = 'all'
        rows[2]['repository_selection'] = 'all'
        api.request.side_effect = rows
        with self.assertRaisesRegex(credential.CredentialError, 'audit_app_token_permissions_mismatch'):
            credential.run([], env, api=api, signer=Mock(return_value='jwt'),
                           collector=collect, now=NOW)
        collect.assert_not_called()
        self.assertEqual(api.request.call_args_list[-1].args,
                         ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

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
            'ESTATE_AUDIT_INSTALLATION_SELECTION': ['auto', 'ALL', 'all ', None],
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


class SecurityObservationCredentialTests(unittest.TestCase):
    def run_security(self, *, rows=None, env=None, collector=None):
        api, signer = Mock(), Mock(return_value='signed-jwt')
        api.request.side_effect = security_responses() if rows is None else rows
        collect = collector or Mock(return_value=0)
        settings = security_environment() if env is None else env
        code = credential.run(['security-observe'], settings, api=api, signer=signer,
                              collector=collect, now=NOW)
        return code, api, signer, collect

    def test_current_repository_gets_only_security_reads_and_is_revoked(self):
        code, api, signer, collect = self.run_security()
        self.assertEqual(code, 0)
        self.assertEqual(signer.call_args.args[0].repository_ids, (101,))
        self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
            'repository_ids': [101], 'permissions': {
                'contents': 'read', 'metadata': 'read', 'security_events': 'read',
                'vulnerability_alerts': 'read', 'secret_scanning_alerts': 'read'}})
        collect.assert_called_once_with(SYNTHETIC_TOKEN, 'example-owner/consumer')
        self.assertEqual(api.request.call_args_list[-1].args,
                         ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_approved_all_installation_keeps_security_observation_single_repository(self):
        rows, env = security_responses(), security_environment()
        rows[1]['repository_selection'] = 'all'
        env['ESTATE_AUDIT_INSTALLATION_SELECTION'] = 'all'
        code, api, _, collect = self.run_security(rows=rows, env=env)
        self.assertEqual(code, 0)
        self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
            'repository_ids': [101], 'permissions': credential.SECURITY_PERMISSIONS})
        collect.assert_called_once_with(SYNTHETIC_TOKEN, 'example-owner/consumer')

    def test_expanded_app_keeps_f01_token_at_original_permissions(self):
        for app_expanded, installation_expanded in [(True, True), (True, False), (False, True)]:
            with self.subTest(app=app_expanded, installation=installation_expanded):
                rows, api = responses(), Mock()
                for index, expanded in enumerate((app_expanded, installation_expanded)):
                    if expanded:
                        rows[index]['permissions'] = dict(credential.APP_PERMISSIONS)
                api.request.side_effect = rows
                self.assertEqual(credential.run([], environment(), api=api,
                    signer=Mock(return_value='jwt'), collector=Mock(return_value=0), now=NOW), 0)
                self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
                    'repository_ids': [101, 102], 'permissions': credential.READ_PERMISSIONS})

    def test_native_scope_is_validated_before_key_signing_or_any_api_call(self):
        cases = {
            'GITHUB_REPOSITORY': ['', 'other-owner/consumer', 'example-owner',
                                  'example-owner/..', 'example-owner/a/b',
                                  'example-owner/consumer?extra=1', 'example-owner/consumer\n'],
            'GITHUB_REPOSITORY_ID': ['', '0', '-1', '0101', 'true', '101\n', '103'],
            'ESTATE_AUDIT_REPOSITORY_IDS': ['', '[]', '[101,101]', '[true]', '["101"]'],
        }
        for name, values in cases.items():
            for value in values:
                with self.subTest(name=name, value=value):
                    env, api, signer, collect = security_environment(), Mock(), Mock(), Mock()
                    env[name] = value
                    with self.assertRaises(credential.CredentialError):
                        credential.run(['security-observe'], env, api=api, signer=signer,
                                       collector=collect, now=NOW)
                    signer.assert_not_called()
                    api.request.assert_not_called()
                    collect.assert_not_called()

    def test_both_app_and_installation_need_all_security_grants_before_mint(self):
        for index, reason in [(0, 'audit_app_security_permissions_missing'),
                              (1, 'audit_installation_security_permissions_missing')]:
            with self.subTest(index=index):
                rows, api, collect = security_responses(), Mock(), Mock()
                rows[index]['permissions'] = dict(credential.READ_PERMISSIONS)
                api.request.side_effect = rows
                with self.assertRaisesRegex(credential.CredentialError, '^' + reason + '$'):
                    credential.run(['security-observe'], security_environment(), api=api,
                        signer=Mock(return_value='jwt'), collector=collect, now=NOW)
                self.assertEqual(api.request.call_count, index + 1)
                self.assertTrue(all(call.args[0] == 'GET' for call in api.request.call_args_list))
                collect.assert_not_called()

    def test_partial_security_grants_extra_permissions_and_writes_are_rejected(self):
        permissions = [
            dict(credential.READ_PERMISSIONS, security_events='read'),
            dict(credential.APP_PERMISSIONS, issues='read'),
            dict(credential.APP_PERMISSIONS, contents='write'),
            dict(credential.APP_PERMISSIONS, secret_scanning_alerts='write'),
        ]
        for index in (0, 1):
            for value in permissions:
                with self.subTest(index=index, permissions=value):
                    rows, api = security_responses(), Mock()
                    rows[index]['permissions'] = value
                    api.request.side_effect = rows
                    with self.assertRaises(credential.CredentialError):
                        credential.run(['security-observe'], security_environment(), api=api,
                            signer=Mock(return_value='jwt'), collector=Mock(), now=NOW)
                    self.assertTrue(all(call.args[0] == 'GET' for call in api.request.call_args_list))

    def test_wrong_token_permissions_or_repository_are_revoked_without_observation(self):
        cases = {
            'permissions': [credential.READ_PERMISSIONS, credential.APP_PERMISSIONS, {},
                            dict(credential.SECURITY_PERMISSIONS, security_events='write'),
                            dict(credential.SECURITY_PERMISSIONS, issues='read')],
            'repositories': [[repository(101), repository(102)], [repository(102)], [],
                             [{'id': 101, 'owner': {'login': 'other-owner'}}]],
            'repository_selection': ['all'],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    rows, api, collect = security_responses(), Mock(), Mock()
                    rows[2][field] = value
                    api.request.side_effect = rows
                    with self.assertRaises(credential.CredentialError):
                        credential.run(['security-observe'], security_environment(), api=api,
                            signer=Mock(return_value='jwt'), collector=collect, now=NOW)
                    collect.assert_not_called()
                    self.assertEqual(api.request.call_args_list[-1].args,
                                     ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_implicit_metadata_read_and_casefolded_owner_remain_supported(self):
        rows, env = security_responses(), security_environment()
        for row in rows[:3]:
            del row['permissions']['metadata']
        env['GITHUB_REPOSITORY'] = 'EXAMPLE-OWNER/consumer'
        self.assertEqual(self.run_security(rows=rows, env=env)[0], 0)

    def test_only_fixed_security_mode_is_accepted_before_credentials_are_used(self):
        for argv in [['security-observe', '--include-records'],
                     ['security-observe', '--repository', 'example-owner/other'],
                     ['security-observe', '--kind', 'secret-scanning'],
                     ['security-observe', 'verify-closure'], ['arbitrary-program']]:
            with self.subTest(argv=argv):
                api, signer, collect = Mock(), Mock(), Mock()
                with self.assertRaises(credential.CredentialError):
                    credential.run(argv, security_environment(), api=api, signer=signer,
                                   collector=collect, now=NOW)
                api.request.assert_not_called()
                signer.assert_not_called()
                collect.assert_not_called()

    def test_explicit_token_still_requires_allowlist_and_never_uses_job_token(self):
        env = security_environment()
        env.update(ESTATE_AUDIT_AUTH_MODE='token', ESTATE_AUDIT_TOKEN='explicit-audit-token')
        code, api, signer, collect = self.run_security(env=env)
        self.assertEqual(code, 0)
        api.request.assert_not_called()
        signer.assert_not_called()
        collect.assert_called_once_with('explicit-audit-token', 'example-owner/consumer')
        for token, identifier in [('', '101'), ('explicit-audit-token', '103')]:
            with self.subTest(token_present=bool(token), identifier=identifier):
                env = security_environment()
                env.update(ESTATE_AUDIT_AUTH_MODE='token', ESTATE_AUDIT_TOKEN=token,
                           GITHUB_REPOSITORY_ID=identifier)
                collect = Mock()
                with self.assertRaises(credential.CredentialError):
                    self.run_security(env=env, collector=collect)
                collect.assert_not_called()

    def test_security_subprocess_is_fixed_aggregate_only_and_receives_only_its_token(self):
        env = security_environment()
        env['KEEP'] = 'kept'
        with patch.dict(os.environ, env, clear=True), \
                patch.object(credential.subprocess, 'run', return_value=Mock(returncode=2)) as run:
            self.assertEqual(credential.observe_security(SYNTHETIC_TOKEN, 'example-owner/consumer'), 2)
        command = run.call_args.args[0]
        self.assertEqual(command, [credential.sys.executable, '-E', '-s', '-B',
            str(Path(credential.__file__).resolve().with_name('security_alerts.py')),
            'observe', '--repository', 'example-owner/consumer'])
        child_env = run.call_args.kwargs['env']
        self.assertEqual(child_env['GH_TOKEN'], SYNTHETIC_TOKEN)
        self.assertEqual(child_env['KEEP'], 'kept')
        self.assertTrue(all(name not in child_env for name in credential.SENSITIVE_ENV
                            if name != 'GH_TOKEN'))
        self.assertNotIn(SYNTHETIC_TOKEN, repr(command))
        self.assertEqual(run.call_args.kwargs['timeout'], 480)

    def test_real_security_child_ignores_pythonpath_and_untrusted_working_directory(self):
        real_run = subprocess.run
        captured = []
        with tempfile.TemporaryDirectory(prefix='audit-untrusted-python-') as directory:
            for name in ('security_alerts.py', 'merge_conflict_controller.py', 'sitecustomize.py'):
                (Path(directory) / name).write_text('raise RuntimeError("UNTRUSTED_IMPORT")\n')
            def capture(*args, **kwargs):
                result = real_run(*args, **kwargs, cwd=directory, capture_output=True, text=True)
                captured.append(result)
                return result
            with patch.dict(os.environ, {'PYTHONPATH': directory, 'PYTHONHOME': directory}), \
                    patch.object(credential.subprocess, 'run', side_effect=capture):
                self.assertEqual(credential.observe_security(SYNTHETIC_TOKEN, 'invalid-repository'), 2)
        self.assertEqual(len(captured), 1)
        self.assertEqual(json.loads(captured[0].stdout)['reason'], 'invalid_repository')
        self.assertNotIn('UNTRUSTED_IMPORT', captured[0].stderr)

    def test_security_failure_interruption_and_timeout_revoke(self):
        self.assertEqual(self.run_security(collector=Mock(return_value=2))[0], 2)
        for failure in [credential.CredentialError('audit_collection_interrupted'),
                        RuntimeError('synthetic collector failure')]:
            with self.subTest(failure=type(failure).__name__):
                api = Mock()
                api.request.side_effect = security_responses()
                with self.assertRaises(type(failure)):
                    credential.run(['security-observe'], security_environment(), api=api,
                        signer=Mock(return_value='jwt'), collector=Mock(side_effect=failure), now=NOW)
                self.assertEqual(api.request.call_args_list[-1].args,
                                 ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))
        api = Mock()
        api.request.side_effect = security_responses()
        with patch.object(credential.subprocess, 'run',
                          side_effect=subprocess.TimeoutExpired('fixed-security-command', 480)):
            with self.assertRaisesRegex(credential.CredentialError, '^audit_collection_timeout$'):
                credential.run(['security-observe'], security_environment(), api=api,
                               signer=Mock(return_value='jwt'), now=NOW)
        self.assertEqual(api.request.call_args_list[-1].args,
                         ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_security_revocation_failure_and_scope_diagnostics_are_safe(self):
        rows = security_responses()
        rows[-1] = credential.CredentialError('audit_app_http_failure')
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_revocation_failed$'):
            self.run_security(rows=rows)
        env, stream = security_environment(), io.StringIO()
        env['GITHUB_REPOSITORY_ID'] = '103'
        with patch.dict(os.environ, env, clear=True), redirect_stdout(stream):
            self.assertEqual(credential.main(['security-observe']), 2)
        self.assertEqual(json.loads(stream.getvalue()), {
            'error': 'audit_security_repository_not_allowlisted'})


class SettingsInspectionCredentialTests(unittest.TestCase):
    def test_only_fixed_repository_and_minimal_reads_are_minted_then_revoked(self):
        for app_permissions in (credential.READ_PERMISSIONS, credential.APP_PERMISSIONS):
            with self.subTest(app_permissions=app_permissions):
                rows, env, api = settings_responses(), settings_environment(), Mock()
                for row in rows[:2]:
                    row['permissions'] = dict(app_permissions)
                # Metadata/read is implicit; no other permission may be inherited.
                del rows[2]['permissions']['metadata']
                api.request.side_effect = rows
                signer, collect = Mock(return_value='signed-jwt'), Mock(return_value=0)
                self.assertEqual(credential.run(['settings-inspect'], env, api=api,
                    signer=signer, collector=collect, now=NOW), 0)
                self.assertEqual(signer.call_args.args[0].repository_ids, (1318044577,))
                self.assertEqual(api.request.call_args_list[2].kwargs['payload'], {
                    'repository_ids': [1318044577], 'permissions': {
                        'administration': 'read', 'contents': 'read', 'metadata': 'read'}})
                collect.assert_called_once_with(SYNTHETIC_TOKEN)
                self.assertEqual(api.request.call_args_list[-1].args,
                                 ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))
                self.assertFalse(any(name in env for name in credential.SENSITIVE_ENV))

    def test_invalid_target_auth_configuration_or_arguments_cannot_sign_or_mint(self):
        cases = {
            'ESTATE_AUDIT_AUTH_MODE': ['', 'token', 'auto'],
            'ESTATE_AUDIT_OWNER': ['other-owner'],
            'ESTATE_AUDIT_REPOSITORY_IDS': ['[101]', '[]'],
            'ESTATE_AUDIT_APP_ID': [''],
            'ESTATE_AUDIT_APP_PRIVATE_KEY': [''],
            'GITHUB_REPOSITORY': ['other-owner/repository-standards', 'edithatogo/other'],
            'GITHUB_REPOSITORY_ID': ['101', '01318044577'],
            'GITHUB_REF': ['refs/pull/1/merge', 'refs/heads/feature'],
            'GITHUB_EVENT_NAME': ['pull_request_target'],
        }
        for key, values in cases.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    env, api, signer, collect = settings_environment(), Mock(), Mock(), Mock()
                    env[key] = value
                    env['ESTATE_AUDIT_TOKEN'] = 'unrelated-personal-token'
                    with self.assertRaises(credential.CredentialError):
                        credential.run(['settings-inspect'], env, api=api, signer=signer,
                                       collector=collect, now=NOW)
                    api.request.assert_not_called()
                    signer.assert_not_called()
                    collect.assert_not_called()
        for argv in (['settings-inspect', '--output', 'other.json'],
                     ['settings-inspect', 'apply'], ['settings-inspect', '--public-owner-only']):
            api, signer, collect = Mock(), Mock(), Mock()
            with self.assertRaisesRegex(credential.CredentialError,
                                        '^audit_settings_arguments_invalid$'):
                credential.run(argv, settings_environment(), api=api, signer=signer,
                               collector=collect, now=NOW)
            api.request.assert_not_called()
            signer.assert_not_called()
            collect.assert_not_called()

    def test_changed_app_identity_or_grants_still_stop_before_mint(self):
        for index, key, value in (
            (0, 'id', 99), (1, 'app_id', 99),
            (0, 'permissions', dict(credential.READ_PERMISSIONS, administration='write')),
            (1, 'permissions', credential.SETTINGS_PERMISSIONS),
            (1, 'suspended_at', NOW.isoformat()),
        ):
            with self.subTest(index=index, key=key):
                rows, api, collect = settings_responses(), Mock(), Mock()
                rows[index][key] = value
                api.request.side_effect = rows
                with self.assertRaises(credential.CredentialError):
                    credential.run(['settings-inspect'], settings_environment(), api=api,
                        signer=Mock(return_value='jwt'), collector=collect, now=NOW)
                self.assertTrue(all(call.args[0] == 'GET' for call in api.request.call_args_list))
                collect.assert_not_called()

    def test_nonpublic_or_wrong_minted_scope_is_revoked_without_inspection(self):
        cases = [
            ('repositories', [{**settings_responses()[2]['repositories'][0], **change}])
            for change in ({'private': True}, {'private': None}, {'full_name': 'edithatogo/other'},
                           {'full_name': None}, {'id': 101}, {'owner': {'login': 'other-owner'}})
        ] + [
            ('permissions', credential.READ_PERMISSIONS),
            ('permissions', dict(credential.SETTINGS_PERMISSIONS, administration='write')),
            ('repositories', []), ('repository_selection', 'all'),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                rows, api, collect = settings_responses(), Mock(), Mock()
                rows[2][key] = value
                api.request.side_effect = rows
                with self.assertRaises(credential.CredentialError):
                    credential.run(['settings-inspect'], settings_environment(), api=api,
                        signer=Mock(return_value='jwt'), collector=collect, now=NOW)
                collect.assert_not_called()
                self.assertEqual(api.request.call_args_list[-1].args,
                                 ('DELETE', '/installation/token', SYNTHETIC_TOKEN, 204))

    def test_inspection_result_failure_interruption_and_timeout_all_revoke(self):
        for code in (0, 1, 2):
            api = Mock()
            api.request.side_effect = settings_responses()
            self.assertEqual(credential.run(['settings-inspect'], settings_environment(), api=api,
                signer=Mock(return_value='jwt'), collector=Mock(return_value=code), now=NOW), code)
            self.assertEqual(api.request.call_args_list[-1].args[0], 'DELETE')
        for failure in (credential.CredentialError('audit_collection_interrupted'),
                        RuntimeError('synthetic collector failure')):
            api = Mock()
            api.request.side_effect = settings_responses()
            with self.assertRaises(type(failure)):
                credential.run(['settings-inspect'], settings_environment(), api=api,
                    signer=Mock(return_value='jwt'), collector=Mock(side_effect=failure), now=NOW)
            self.assertEqual(api.request.call_args_list[-1].args[0], 'DELETE')
        api = Mock()
        api.request.side_effect = settings_responses()
        with patch.object(credential.subprocess, 'run',
                          side_effect=subprocess.TimeoutExpired('fixed-settings-command', 600)):
            with self.assertRaisesRegex(credential.CredentialError, '^audit_collection_timeout$'):
                credential.run(['settings-inspect'], settings_environment(), api=api,
                               signer=Mock(return_value='jwt'), now=NOW)
        self.assertEqual(api.request.call_args_list[-1].args[0], 'DELETE')

    def test_fixed_settings_child_receives_only_scoped_token(self):
        env = settings_environment()
        env['KEEP'] = 'kept'
        with patch.dict(os.environ, env, clear=True), \
                patch.object(credential.subprocess, 'run', return_value=Mock(returncode=2)) as run:
            self.assertEqual(credential.inspect_settings(SYNTHETIC_TOKEN), 2)
        root = Path(credential.__file__).resolve().parents[1]
        self.assertEqual(run.call_args.args[0], [credential.sys.executable, '-I',
            str(root / 'infra/github-settings/inspect_settings.py'), '--output',
            str(root / 'artifacts/github-settings/inspection.json')])
        child_env = run.call_args.kwargs['env']
        self.assertEqual(child_env['GITHUB_TOKEN'], SYNTHETIC_TOKEN)
        self.assertEqual(child_env['KEEP'], 'kept')
        self.assertTrue(all(name not in child_env for name in credential.SENSITIVE_ENV
                            if name != 'GITHUB_TOKEN'))
        self.assertNotIn(SYNTHETIC_TOKEN, repr(run.call_args.args))
        self.assertEqual(run.call_args.kwargs['timeout'], 600)

    def test_failed_revocation_cannot_report_success_and_missing_config_is_explicit(self):
        rows, api = settings_responses(), Mock()
        rows[-1] = credential.CredentialError('audit_app_http_failure')
        api.request.side_effect = rows
        with self.assertRaisesRegex(credential.CredentialError, '^audit_app_revocation_failed$'):
            credential.run(['settings-inspect'], settings_environment(), api=api,
                signer=Mock(return_value='jwt'), collector=Mock(return_value=0), now=NOW)
        env, stream = settings_environment(), io.StringIO()
        env['ESTATE_AUDIT_APP_ID'] = ''
        with patch.dict(os.environ, env, clear=True), redirect_stdout(stream):
            self.assertEqual(credential.main(['settings-inspect']), 2)
        self.assertEqual(json.loads(stream.getvalue()), {'error': 'audit_app_identity_unconfigured'})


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
                with self.assertRaisesRegex(credential.CredentialError, f'^audit_app_http_failure_app_identity_{status}$'):
                    api.request('GET', '/app', 'synthetic', 200)
                self.assertTrue(body.closed)
                api.opener.open.assert_called_once()

    def test_stage_and_http_status_are_the_only_remote_diagnostics(self):
        for method, path, expected, stage in (
                ('GET', '/app', 200, 'app_identity'),
                ('GET', '/app/installations/54123', 200, 'installation'),
                ('POST', '/app/installations/54123/access_tokens', 201, 'token_issue'),
                ('DELETE', '/installation/token', 204, 'token_revoke')):
            api = credential.AppAPI()
            api.opener = Mock()
            api.opener.open.side_effect = urllib.error.HTTPError(
                'https://api.github.com' + path, 422, 'sensitive-message',
                {'Location': 'https://elsewhere.invalid'}, io.BytesIO(b'do-not-print'))
            with self.assertRaises(credential.CredentialError) as failure:
                api.request(method, path, SYNTHETIC_TOKEN, expected)
            self.assertEqual(str(failure.exception), f'audit_app_http_failure_{stage}_422')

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
