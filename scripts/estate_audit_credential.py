#!/usr/bin/env python3
"""Run fixed audit collectors with an explicit token or scoped read-only App.

The App private key signs a short-lived JWT in memory. Only the configured
installation and repository IDs can be requested; permissions are never
inherited. The token is passed only to the existing collector and revoked even
when collection or scope validation fails. This module has no repository writer.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

READ_PERMISSIONS = {
    'actions': 'read', 'administration': 'read', 'checks': 'read',
    'contents': 'read', 'metadata': 'read', 'statuses': 'read',
}
SECURITY_PERMISSIONS = {
    'contents': 'read', 'metadata': 'read', 'security_events': 'read',
    'vulnerability_alerts': 'read', 'secret_scanning_alerts': 'read',
}
SETTINGS_PERMISSIONS = {'administration': 'read', 'contents': 'read', 'metadata': 'read'}
SETTINGS_REPOSITORY = 'edithatogo/repository-standards'
SETTINGS_REPOSITORY_ID = 1318044577
APP_PERMISSIONS = READ_PERMISSIONS | SECURITY_PERMISSIONS
SENSITIVE_ENV = ('ESTATE_AUDIT_TOKEN', 'ESTATE_AUDIT_APP_PRIVATE_KEY',
                 'ESTATE_AUDIT_REPOSITORY_IDS', 'GH_TOKEN', 'GITHUB_TOKEN', 'ESTATE_PUBLIC_SELECTION_SHA256')
MAX_RESPONSE = 8 * 1024 * 1024
MIN_RSA_BITS = 2048


class CredentialError(ValueError):
    """Fixed reason code suitable for public output; never a remote message."""


class AppHTTPError(CredentialError):
    """Only the operation and numeric status may leave the transport."""

    def __init__(self, method: str, path: str, status: int):
        if method == 'POST':
            stage = 'token_issue'
        elif method == 'DELETE':
            stage = 'token_revoke'
        else:
            stage = 'app_identity' if path == '/app' else 'installation'
        code = status if type(status) is int and 100 <= status <= 599 else 0
        super().__init__(f'audit_app_http_failure_{stage}_{code}')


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
                    raise AppHTTPError(method, path, response.status)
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
            raise AppHTTPError(method, path, error.code) from None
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


def read_permissions(value: Any, expected: dict[str, str] = READ_PERMISSIONS) -> bool:
    # Metadata/read is implicit in App tokens and can be omitted in the response.
    return isinstance(value, dict) and dict({'metadata': 'read'}, **value) == expected


def repository_ids(value: str) -> tuple[int, ...]:
    if len(value) > 16384:
        raise CredentialError('audit_app_scope_invalid')
    try:
        repositories = json.loads(value)
    except (ValueError, UnicodeError, RecursionError):
        raise CredentialError('audit_app_scope_unconfigured') from None
    if (not isinstance(repositories, list) or not 1 <= len(repositories) <= 500
            or any(type(item) is not int or not 0 < item < 2**63 for item in repositories)
            or len(set(repositories)) != len(repositories)):
        raise CredentialError('audit_app_scope_invalid')
    return tuple(sorted(repositories))


def security_target(env: dict[str, str], owner: str, allowed: tuple[int, ...]) -> tuple[str, int]:
    repository = env.get('GITHUB_REPOSITORY', '')
    identifier = env.get('GITHUB_REPOSITORY_ID', '')
    if (not re.fullmatch(r'[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}', repository)
            or repository.split('/')[0].casefold() != owner.casefold()
            or repository.split('/')[1] in {'.', '..'}
            or not re.fullmatch(r'[1-9][0-9]{0,18}', identifier)):
        raise CredentialError('audit_security_repository_invalid')
    if int(identifier) not in allowed:
        raise CredentialError('audit_security_repository_not_allowlisted')
    return repository, int(identifier)


@dataclass(frozen=True)
class AppScope:
    app_id: int
    installation_id: int
    owner: str
    repository_ids: tuple[int, ...] = field(repr=False)
    private_key: str = field(repr=False)
    installation_selection: str = 'selected'

    @classmethod
    def parse(cls, env: dict[str, str], secrets: dict[str, str], *, security: bool = False) -> AppScope:
        ids = []
        for key in ('ESTATE_AUDIT_APP_ID', 'ESTATE_AUDIT_INSTALLATION_ID'):
            value = env.get(key, '')
            if not re.fullmatch(r'[1-9][0-9]{0,18}', value):
                raise CredentialError('audit_app_identity_unconfigured')
            ids.append(int(value))
        owner = env.get('ESTATE_AUDIT_OWNER', '')
        if not re.fullmatch(r'[A-Za-z0-9-]{1,39}', owner):
            raise CredentialError('audit_app_owner_unconfigured')
        selection = env.get('ESTATE_AUDIT_INSTALLATION_SELECTION', '')
        if selection == '':
            selection = 'selected'
        if selection not in ('selected', 'all'):
            raise CredentialError('audit_app_installation_selection_invalid')
        repositories = repository_ids(secrets['ESTATE_AUDIT_REPOSITORY_IDS'])
        if security:
            _, identifier = security_target(env, owner, repositories)
            repositories = (identifier,)
        private_key = secrets['ESTATE_AUDIT_APP_PRIVATE_KEY']
        if not private_key or len(private_key) > 16384:
            raise CredentialError('audit_app_key_unconfigured')
        return cls(*ids, owner, repositories, private_key, selection)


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


def verify_identity(api: Any, jwt: str, scope: AppScope, *, security: bool = False) -> None:
    app = api.request('GET', '/app', jwt, 200)
    if (not isinstance(app, dict) or type(app.get('id')) is not int or app['id'] != scope.app_id
            or not owner_matches(app.get('owner'), scope.owner)
            or not (read_permissions(app.get('permissions'))
                    or read_permissions(app.get('permissions'), APP_PERMISSIONS))):
        raise CredentialError('audit_app_identity_mismatch')
    if security and not read_permissions(app.get('permissions'), APP_PERMISSIONS):
        raise CredentialError('audit_app_security_permissions_missing')
    installation = api.request('GET', f'/app/installations/{scope.installation_id}', jwt, 200)
    if (not isinstance(installation, dict)
            or type(installation.get('id')) is not int or installation['id'] != scope.installation_id
            or type(installation.get('app_id')) is not int or installation['app_id'] != scope.app_id
            or not owner_matches(installation.get('account'), scope.owner)
            or installation.get('suspended_at', 'missing') is not None
            or installation.get('repository_selection') != scope.installation_selection
            or not (read_permissions(installation.get('permissions'))
                    or read_permissions(installation.get('permissions'), APP_PERMISSIONS))):
        raise CredentialError('audit_app_installation_mismatch')
    if security and not read_permissions(installation.get('permissions'), APP_PERMISSIONS):
        raise CredentialError('audit_installation_security_permissions_missing')


def verify_token(reply: dict[str, Any], scope: AppScope, now: datetime,
                 permissions: dict[str, str] = READ_PERMISSIONS) -> None:
    if (not read_permissions(reply.get('permissions'), permissions)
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


def _collect(token: str, command: list[str], token_name: str, timeout: int,
             selection_digest: str | None = None) -> int:
    child_env = {key: value for key, value in os.environ.items() if key not in SENSITIVE_ENV}
    child_env[token_name] = token
    if selection_digest is not None:
        child_env['ESTATE_PUBLIC_SELECTION_SHA256'] = selection_digest
    try:
        result = subprocess.run(command, env=child_env, timeout=timeout, check=False)
        return result.returncode
    except subprocess.TimeoutExpired:
        raise CredentialError('audit_collection_timeout') from None
    except OSError:
        raise CredentialError('audit_collection_unavailable') from None


def collect(token: str, argv: list[str], owner: str, *, selection_digest: str | None = None) -> int:
    return _collect(token, [sys.executable, '-I',
                    str(Path(__file__).with_name('estate_evidence.py')), *argv, '--owner', owner],
                    'ESTATE_AUDIT_TOKEN', 2400, selection_digest)


def observe_security(token: str, repository: str) -> int:
    # Trusted sibling imports are needed; ignore Python environment and user site.
    return _collect(token, [sys.executable, '-E', '-s', '-B',
                    str(Path(__file__).resolve().with_name('security_alerts.py')),
                    'observe', '--repository', repository], 'GH_TOKEN', 480)


def inspect_settings(token: str) -> int:
    root = Path(__file__).resolve().parents[1]
    return _collect(token, [sys.executable, '-I',
                    str(root / 'infra/github-settings/inspect_settings.py'),
                    '--output', str(root / 'artifacts/github-settings/inspection.json')],
                    'GITHUB_TOKEN', 600)


def public_subset(scope: AppScope) -> AppScope:
    """Narrow the operator allowlist before minting. Public metadata cannot add a grant."""
    # The wrapper runs under -I. Admit only this trusted checkout's collector.
    original_path = sys.path[:]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import estate_evidence as evidence
        public = evidence.discover(evidence.API('', max_requests=40, follow_renames=False), scope.owner, public_owner_only=True)
    except (OSError, ValueError, ImportError, LookupError, TypeError):
        raise CredentialError('audit_public_scope_unavailable') from None
    finally:
        sys.path[:] = original_path
    if not public['complete']:
        raise CredentialError('audit_public_scope_unavailable')
    visible = {row['id'] for row in public['repositories']}
    selected = tuple(identifier for identifier in scope.repository_ids if identifier in visible)
    if not selected:
        raise CredentialError('audit_no_authorized_public_repositories')
    return replace(scope, repository_ids=selected)


def run(argv: list[str], env: dict[str, str], *, api=None, signer=None,
        collector=None, now: datetime | None = None) -> int:
    secrets = {key: env.pop(key, '') for key in SENSITIVE_ENV}
    security = bool(argv and argv[0] == 'security-observe')
    settings = bool(argv and argv[0] == 'settings-inspect')
    if security and argv != ['security-observe']:
        raise CredentialError('audit_security_arguments_invalid')
    if settings and argv != ['settings-inspect']:
        raise CredentialError('audit_settings_arguments_invalid')
    if argv and not (security or settings) and not argv[0].startswith('-'):
        raise CredentialError('audit_credential_purpose_invalid')
    if (env.get('GITHUB_ACTIONS') == 'true' and
            (env.get('GITHUB_REF') != 'refs/heads/main' or
             env.get('GITHUB_EVENT_NAME') not in {'push', 'schedule', 'workflow_dispatch'})):
        raise CredentialError('audit_credential_untrusted_run')
    mode = env.get('ESTATE_AUDIT_AUTH_MODE') or 'token'
    collector = collector or (
        inspect_settings if settings else observe_security if security else collect)
    if settings and mode != 'app':
        raise CredentialError('audit_settings_app_required')
    if mode == 'token':
        token = secrets['ESTATE_AUDIT_TOKEN']
        if not valid_token(token):
            raise CredentialError('estate_credential_unavailable')
        owner = env.get('ESTATE_AUDIT_OWNER') or 'edithatogo'
        if not re.fullmatch(r'[A-Za-z0-9-]{1,39}', owner):
            raise CredentialError('audit_app_owner_unconfigured')
        if security:
            repository, _ = security_target(env, owner,
                repository_ids(secrets['ESTATE_AUDIT_REPOSITORY_IDS']))
            return collector(token, repository)
        return collector(token, argv, owner)
    if mode != 'app':
        raise CredentialError('audit_credential_mode_invalid')
    scope = AppScope.parse(env, secrets, security=security)
    if settings:
        if (scope.owner != 'edithatogo' or env.get('GITHUB_REPOSITORY') != SETTINGS_REPOSITORY
                or env.get('GITHUB_REPOSITORY_ID') != str(SETTINGS_REPOSITORY_ID)):
            raise CredentialError('audit_settings_repository_invalid')
        if SETTINGS_REPOSITORY_ID not in scope.repository_ids:
            raise CredentialError('audit_settings_repository_not_allowlisted')
        scope = replace(scope, repository_ids=(SETTINGS_REPOSITORY_ID,))
    public = '--public-owner-only' in argv
    if public:
        scope = public_subset(scope)
    now = now or datetime.now(UTC)
    api = api or AppAPI()
    jwt = (signer or sign_jwt)(scope, now)
    verify_identity(api, jwt, scope, security=security)
    permissions = (
        SETTINGS_PERMISSIONS if settings else SECURITY_PERMISSIONS if security else READ_PERMISSIONS)
    reply = api.request('POST', f'/app/installations/{scope.installation_id}/access_tokens',
                        jwt, 201, payload={'repository_ids': list(scope.repository_ids),
                                          'permissions': dict(permissions)})
    if not isinstance(reply, dict) or not valid_token(reply.get('token')):
        raise CredentialError('audit_app_token_invalid')
    token = reply['token']
    try:
        verify_token(reply, scope, now, permissions)
        if settings:
            repository = reply['repositories'][0]
            if (repository.get('full_name') != SETTINGS_REPOSITORY
                    or repository.get('private') is not False):
                raise CredentialError('audit_settings_repository_mismatch')
            return collector(token)
        if public:
            if any(row.get('private') is not False for row in reply['repositories']):
                raise CredentialError('audit_app_token_visibility_mismatch')
            selection = json.dumps(sorted(scope.repository_ids), separators=(',', ':')).encode('ascii')
            return collector(token, [*argv, '--selected-installation'], scope.owner,
                             selection_digest=hashlib.sha256(selection).hexdigest())
        if security:
            return collector(token, env['GITHUB_REPOSITORY'])
        return collector(token, argv, scope.owner)
    finally:
        try:
            api.request('DELETE', '/installation/token', token, 204)
        except AppHTTPError:
            raise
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
