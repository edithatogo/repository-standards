#!/usr/bin/env python3
"""Run F01 with an explicit audit token or an explicitly scoped read-only App.

The App private key signs a short-lived JWT in memory. Only the configured
installation and repository IDs can be requested; permissions are never
inherited. The token is passed only to the existing collector and revoked even
when collection or scope validation fails. This module has no repository writer.
"""
from __future__ import annotations

import base64
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

READ_PERMISSIONS = {
    'actions': 'read', 'administration': 'read', 'checks': 'read',
    'contents': 'read', 'metadata': 'read', 'statuses': 'read',
}
SENSITIVE_ENV = ('ESTATE_AUDIT_TOKEN', 'ESTATE_AUDIT_APP_PRIVATE_KEY',
                 'ESTATE_AUDIT_REPOSITORY_IDS', 'GH_TOKEN', 'GITHUB_TOKEN')
MAX_RESPONSE = 8 * 1024 * 1024
MIN_RSA_BITS = 2048


class CredentialError(ValueError):
    """Fixed reason code suitable for public output; never a remote message."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CredentialError('audit_app_invalid_response')
        result[key] = value
    return result


def reject_constant(value):
    raise CredentialError('audit_app_invalid_response')


class AppAPI:
    """Only App identity, scoped mint and self-revocation endpoints are allowed."""
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, method: str, path: str, token: str, expected: int,
                payload: dict[str, Any] | None = None) -> Any:
        allowed = ((method == 'GET' and (path == '/app' or
                    re.fullmatch(r'/app/installations/[1-9][0-9]*', path))) or
                   (method == 'POST' and
                    re.fullmatch(r'/app/installations/[1-9][0-9]*/access_tokens', path)) or
                   (method == 'DELETE' and path == '/installation/token'))
        if not allowed or not valid_token(token):
            raise CredentialError('audit_app_unsafe_request')
        headers = {'Accept': 'application/vnd.github+json',
                   'X-GitHub-Api-Version': '2022-11-28',
                   'User-Agent': 'repository-standards-F01-credential',
                   'Authorization': 'Bearer ' + token}
        data = None
        if payload is not None:
            data = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
            headers['Content-Type'] = 'application/json'
        request = urllib.request.Request('https://api.github.com' + path,
                                         data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=25) as response:
                if response.status != expected:
                    raise CredentialError('audit_app_http_failure')
                raw = response.read(MAX_RESPONSE + 1)
                if len(raw) > MAX_RESPONSE:
                    raise CredentialError('audit_app_response_too_large')
                value = json.loads(raw, object_pairs_hook=unique_object,
                                   parse_constant=reject_constant) if raw else None
                if (expected == 204 and raw) or (expected != 204 and not isinstance(value, dict)):
                    raise CredentialError('audit_app_invalid_response')
                return value
        except urllib.error.HTTPError as error:
            error.close()
            raise CredentialError('audit_app_http_failure') from None
        except (OSError, urllib.error.URLError, http.client.HTTPException):
            raise CredentialError('audit_app_transport_unavailable') from None
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            raise CredentialError('audit_app_invalid_response') from None


def valid_token(value: Any) -> bool:
    # GitHub's new installation token format is variable-length, not 40 bytes.
    return isinstance(value, str) and 1 <= len(value) <= 16384 and all(
        33 <= ord(char) <= 126 for char in value)


def owner_matches(value: Any, owner: str) -> bool:
    return (isinstance(value, dict) and isinstance(value.get('login'), str)
            and value['login'].casefold() == owner.casefold())


def read_permissions(value: Any) -> bool:
    # Metadata/read is implicit in App tokens and can be omitted in the response.
    return isinstance(value, dict) and dict({'metadata': 'read'}, **value) == READ_PERMISSIONS


@dataclass(frozen=True)
class AppScope:
    app_id: int
    installation_id: int
    owner: str
    repository_ids: tuple[int, ...] = field(repr=False)
    private_key: str = field(repr=False)

    @classmethod
    def parse(cls, env: dict[str, str], secrets: dict[str, str]) -> AppScope:
        ids = []
        for key in ('ESTATE_AUDIT_APP_ID', 'ESTATE_AUDIT_INSTALLATION_ID'):
            value = env.get(key, '')
            if not re.fullmatch(r'[1-9][0-9]{0,18}', value):
                raise CredentialError('audit_app_identity_unconfigured')
            ids.append(int(value))
        owner = env.get('ESTATE_AUDIT_OWNER', '')
        if not re.fullmatch(r'[A-Za-z0-9-]{1,39}', owner):
            raise CredentialError('audit_app_owner_unconfigured')
        try:
            scope_json = secrets['ESTATE_AUDIT_REPOSITORY_IDS']
            if len(scope_json) > 16384:
                raise CredentialError('audit_app_scope_invalid')
            repositories = json.loads(scope_json)
        except (ValueError, UnicodeError):
            raise CredentialError('audit_app_scope_unconfigured') from None
        if (not isinstance(repositories, list) or not 1 <= len(repositories) <= 500
                or any(type(item) is not int or not 0 < item < 2**63 for item in repositories)
                or len(set(repositories)) != len(repositories)):
            raise CredentialError('audit_app_scope_invalid')
        private_key = secrets['ESTATE_AUDIT_APP_PRIVATE_KEY']
        if not private_key or len(private_key) > 16384:
            raise CredentialError('audit_app_key_unconfigured')
        return cls(*ids, owner, tuple(sorted(repositories)), private_key)


def encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _validate_rsa_key(descriptor: int) -> None:
    """Let OpenSSL check the private key; inspect only its public modulus."""
    result = subprocess.run(
        ['/usr/bin/openssl', 'rsa', '-in', f'/proc/self/fd/{descriptor}',
         '-check', '-noout', '-modulus', '-passin', 'pass:'],
        capture_output=True, timeout=10, pass_fds=(descriptor,),
        env={'PATH': '/usr/bin:/bin', 'LANG': 'C'}, check=False)
    # -check verifies RSA consistency; -noout prevents private-key output.
    # Unexpected output fails closed and is never included in diagnostics.
    lines = result.stdout.splitlines()
    if result.returncode or len(lines) != 2 or lines.count(b'RSA key ok') != 1:
        raise CredentialError('audit_app_signing_failed')
    modulus_line = next(line for line in lines if line != b'RSA key ok')
    modulus = re.fullmatch(rb'Modulus=([0-9A-Fa-f]{1,8192})', modulus_line)
    if modulus is None or int(modulus[1], 16).bit_length() < MIN_RSA_BITS:
        raise CredentialError('audit_app_signing_failed')


def sign_jwt(scope: AppScope, now: datetime) -> str:
    """Use the hosted Linux OpenSSL backend; no key file, shell or secret env."""
    timestamp = int(now.timestamp())
    header = encode(b'{"alg":"RS256","typ":"JWT"}')
    claims = encode(json.dumps({'iat': timestamp - 60, 'exp': timestamp + 540,
                                'iss': str(scope.app_id)}, separators=(',', ':')).encode())
    unsigned = (header + '.' + claims).encode('ascii')
    try:
        descriptor = os.memfd_create('f01-app-key', flags=os.MFD_CLOEXEC)
    except (AttributeError, OSError):
        raise CredentialError('audit_app_signer_unavailable') from None
    try:
        key = scope.private_key.encode('ascii')
        if os.write(descriptor, key) != len(key):
            raise CredentialError('audit_app_signing_failed')
        os.lseek(descriptor, 0, os.SEEK_SET)
        _validate_rsa_key(descriptor)
        os.lseek(descriptor, 0, os.SEEK_SET)
        result = subprocess.run(
            ['/usr/bin/openssl', 'dgst', '-sha256', '-sign', f'/proc/self/fd/{descriptor}',
             '-sigopt', 'rsa_padding_mode:pkcs1', '-passin', 'pass:'],
            input=unsigned, capture_output=True, timeout=10,
            pass_fds=(descriptor,), env={'PATH': '/usr/bin:/bin', 'LANG': 'C'}, check=False)
        if result.returncode or not result.stdout:
            raise CredentialError('audit_app_signing_failed')
        return unsigned.decode('ascii') + '.' + encode(result.stdout)
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        raise CredentialError('audit_app_signing_failed') from None
    finally:
        os.close(descriptor)


def verify_identity(api: Any, jwt: str, scope: AppScope) -> None:
    app = api.request('GET', '/app', jwt, 200)
    if (not isinstance(app, dict) or type(app.get('id')) is not int or app['id'] != scope.app_id
            or not owner_matches(app.get('owner'), scope.owner)
            or not read_permissions(app.get('permissions'))):
        raise CredentialError('audit_app_identity_mismatch')
    installation = api.request('GET', f'/app/installations/{scope.installation_id}', jwt, 200)
    if (not isinstance(installation, dict)
            or type(installation.get('id')) is not int or installation['id'] != scope.installation_id
            or type(installation.get('app_id')) is not int or installation['app_id'] != scope.app_id
            or not owner_matches(installation.get('account'), scope.owner)
            or installation.get('suspended_at', 'missing') is not None
            or installation.get('repository_selection') != 'selected'
            or not read_permissions(installation.get('permissions'))):
        raise CredentialError('audit_app_installation_mismatch')


def verify_token(reply: dict[str, Any], scope: AppScope, now: datetime) -> None:
    if (not read_permissions(reply.get('permissions'))
            or reply.get('repository_selection') != 'selected'):
        raise CredentialError('audit_app_token_permissions_mismatch')
    repositories = reply.get('repositories')
    if (not isinstance(repositories, list) or len(repositories) != len(scope.repository_ids)
            or any(not isinstance(row, dict) or type(row.get('id')) is not int
                   or not owner_matches(row.get('owner'), scope.owner) for row in repositories)
            or sorted(row['id'] for row in repositories) != list(scope.repository_ids)):
        raise CredentialError('audit_app_token_scope_mismatch')
    try:
        expiry = datetime.fromisoformat(reply['expires_at'].replace('Z', '+00:00'))
        remaining = (expiry - now).total_seconds()
    except (KeyError, AttributeError, TypeError, ValueError):
        raise CredentialError('audit_app_token_expiry_invalid') from None
    if not 3000 <= remaining <= 3660:
        raise CredentialError('audit_app_token_expiry_invalid')


def collect(token: str, argv: list[str], owner: str) -> int:
    child_env = {key: value for key, value in os.environ.items() if key not in SENSITIVE_ENV}
    child_env['ESTATE_AUDIT_TOKEN'] = token
    try:
        result = subprocess.run(
            [sys.executable, '-I', str(Path(__file__).with_name('estate_evidence.py')),
             *argv, '--owner', owner], env=child_env, timeout=2400, check=False)
        return result.returncode
    except subprocess.TimeoutExpired:
        raise CredentialError('audit_collection_timeout') from None
    except OSError:
        raise CredentialError('audit_collection_unavailable') from None


def run(argv: list[str], env: dict[str, str], *, api=None, signer=None,
        collector=None, now: datetime | None = None) -> int:
    secrets = {key: env.pop(key, '') for key in SENSITIVE_ENV}
    if (env.get('GITHUB_ACTIONS') == 'true' and
            (env.get('GITHUB_REF') != 'refs/heads/main' or
             env.get('GITHUB_EVENT_NAME') not in {'push', 'schedule', 'workflow_dispatch'})):
        raise CredentialError('audit_credential_untrusted_run')
    mode = env.get('ESTATE_AUDIT_AUTH_MODE') or 'token'
    collector = collector or collect
    if mode == 'token':
        token = secrets['ESTATE_AUDIT_TOKEN']
        if not valid_token(token):
            raise CredentialError('estate_credential_unavailable')
        owner = env.get('ESTATE_AUDIT_OWNER') or 'edithatogo'
        if not re.fullmatch(r'[A-Za-z0-9-]{1,39}', owner):
            raise CredentialError('audit_app_owner_unconfigured')
        return collector(token, argv, owner)
    if mode != 'app':
        raise CredentialError('audit_credential_mode_invalid')
    scope = AppScope.parse(env, secrets)
    now = now or datetime.now(UTC)
    api = api or AppAPI()
    jwt = (signer or sign_jwt)(scope, now)
    verify_identity(api, jwt, scope)
    reply = api.request('POST', f'/app/installations/{scope.installation_id}/access_tokens',
                        jwt, 201, payload={'repository_ids': list(scope.repository_ids),
                                          'permissions': dict(READ_PERMISSIONS)})
    if not isinstance(reply, dict) or not valid_token(reply.get('token')):
        raise CredentialError('audit_app_token_invalid')
    token = reply['token']
    try:
        verify_token(reply, scope, now)
        return collector(token, argv, scope.owner)
    finally:
        try:
            api.request('DELETE', '/installation/token', token, 204)
        except CredentialError:
            raise CredentialError('audit_app_revocation_failed') from None


def interrupted(signum, frame):
    raise CredentialError('audit_collection_interrupted')


def main(argv: list[str] | None = None) -> int:
    previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        return run(sys.argv[1:] if argv is None else argv, os.environ)
    except CredentialError as error:
        print(json.dumps({'error': str(error)}))
        return 2
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == '__main__':
    raise SystemExit(main())
