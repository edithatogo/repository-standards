"""Acquire, verify and release one fixed anonymous MiniLM snapshot.

The operator supplies an existing, exclusively owned temporary parent outside
the checkout. The snapshot is private, exclusive and ephemeral. A receipt proves
local byte comparisons, not runtime compatibility, rights or admission. Network
inactivity timeouts and read-boundary deadline checks complement the workflow's
required external wall-clock timeout; they are not a hard process deadline.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import ssl
import stat
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import integration_model_benchmark as verifier
import nli_asset_preflight as preflight


ROOT = Path(__file__).resolve().parents[1]
MODEL_ID = verifier.MODEL_ID
MODEL_REVISION = verifier.MODEL_REVISION
ASSET_PATHS = ('config.json', 'tokenizer.json', 'onnx/model_quint8_avx2.onnx')
TOTAL_ASSET_BYTES = 86_382_956
NETWORK_TIMEOUT = 15
MAX_DURATION_SECONDS = 240
MAX_REDIRECTS = 3
MAX_URL_BYTES = 8192
CHUNK_BYTES = 64 * 1024
MAX_SOURCE_BYTES = 1024 * 1024
ASSET_HOSTS = frozenset({'huggingface.co', 'us.aws.cdn.hf.co', 'cas-bridge.xethub.hf.co'})
SOURCE_FILES = ('scripts/nli_asset_snapshot.py', 'scripts/nli_asset_preflight.py',
                'scripts/integration_model_benchmark.py', 'tooling/integration-model.sha256',
                'tooling/nli-asset-pointers.sha256', '.github/workflows/nli-asset-preflight.yml')
AUTHORITY = {name + '_authorized': False for name in
             ('download', 'inference', 'admission', 'promotion', 'write', 'merge')}
_TRUE_FLAGS = ('metadata_verified', 'assets_downloaded', 'assets_verified', 'snapshot_released')
_FALSE_FLAGS = ('model_retained', 'model_executed', 'runtime_qualified', 'licence_approved',
                'provenance_authenticated')


class SnapshotError(ValueError):
    """Fixed public diagnostic; no URL, provider body or local path."""


def _require(condition, reason):
    if not condition:
        raise SnapshotError(reason)


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hex(value, length):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{' + str(length) + '}', value) is not None


def _path(value):
    try:
        text = os.fspath(value)
        _require(type(text) is str and 0 < len(text.encode('utf-8')) <= 4096
                 and text.startswith('/') and not any(ord(char) < 32 or ord(char) == 127 for char in text)
                 and not any(part in ('', '.', '..') for part in text.split('/')[1:]), 'invalid_local_path')
        return Path(text)
    except (TypeError, UnicodeError):
        raise SnapshotError('invalid_local_path') from None


def _read_source(path):
    descriptor = None
    try:
        path = _path(path)
        descriptor = verifier._open_asset_directory(path.parent)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=descriptor), 'rb') as stream:
            before = os.fstat(stream.fileno())
            _require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= MAX_SOURCE_BYTES,
                     'source_unavailable')
            raw = stream.read(MAX_SOURCE_BYTES + 1)
            _require(len(raw) == before.st_size and verifier._asset_identity(before)
                     == verifier._asset_identity(os.fstat(stream.fileno())), 'source_changed')
            return raw
    except (OSError, AttributeError, NotImplementedError):
        raise SnapshotError('source_unavailable') from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def source_hashes():
    """Hash actual imported implementations and the canonical local contracts."""
    paths = dict(zip(SOURCE_FILES, (Path(__file__).absolute(), Path(preflight.__file__).absolute(),
                                   Path(verifier.__file__).absolute(), verifier.ASSET_MANIFEST,
                                   Path(preflight.__file__).resolve().parents[1] / SOURCE_FILES[4],
                                   ROOT / SOURCE_FILES[5])))
    return {name: _sha(_read_source(path)) for name, path in paths.items()}


def expected_files():
    """The three exact files, with SHA-256 supplied only by the reviewed manifest."""
    try:
        assets = verifier.parse_manifest(_read_source(verifier.ASSET_MANIFEST).decode('utf-8'))
        expected = preflight.CANDIDATES['minilm']
        _require(expected['id'] == MODEL_ID and expected['revision'] == MODEL_REVISION,
                 'fixed_model_identity_mismatch')
        result = [{'path': path, 'snapshot_name': path.rsplit('/', 1)[-1],
                   'bytes': expected['files'][path][0], 'sha256': assets[path.rsplit('/', 1)[-1]]}
                  for path in ASSET_PATHS]
        _require([item['bytes'] for item in result] == [993, 3558900, 82823063]
                 and sum(item['bytes'] for item in result) == TOTAL_ASSET_BYTES
                 and result[-1]['sha256'] == expected['files'][ASSET_PATHS[-1]][2], 'asset_manifest_mismatch')
        return result
    except SnapshotError:
        raise
    except (KeyError, TypeError, ValueError):
        raise SnapshotError('asset_manifest_mismatch') from None


def asset_url(path):
    _require(path in ASSET_PATHS, 'unexpected_asset_path')
    return f'https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{path}'


def _metadata_urls():
    api = f'https://huggingface.co/api/models/{MODEL_ID}'
    query = urllib.parse.urlencode([('expand[]', field) for field in ('sha', 'private', 'gated', 'disabled', 'tags')])
    return {f'{api}/revision/{MODEL_REVISION}?{query}',
            f'{api}/tree/{MODEL_REVISION}?recursive=true&expand=false',
            f'https://huggingface.co/{MODEL_ID}/raw/{MODEL_REVISION}/README.md',
            f'https://huggingface.co/{MODEL_ID}/raw/{MODEL_REVISION}/config.json'}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def _make_opener():
    # No environment proxies, cookies, auth/password managers, netrc or default
    # URL credentials. Every request/redirect is validated before it is opened.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect(),
                                       urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def _url(value, *, asset):
    try:
        _require(type(value) is str and 0 < len(value.encode('utf-8')) <= MAX_URL_BYTES
                 and not any(ord(char) <= 32 or ord(char) == 127 for char in value), 'unsafe_redirect')
        parsed = urllib.parse.urlsplit(value)
        _require(parsed.scheme == 'https' and parsed.hostname in (ASSET_HOSTS if asset else {'huggingface.co'})
                 and parsed.username is None and parsed.password is None and parsed.port in (None, 443)
                 and not parsed.fragment and parsed.path.startswith('/'), 'unsafe_redirect')
    except (ValueError, UnicodeError):
        raise SnapshotError('unsafe_redirect') from None


class _Transport:
    def __init__(self):
        self.opener = _make_opener()
        self.deadline = time.monotonic() + MAX_DURATION_SECONDS

    def remaining(self):
        remaining = self.deadline - time.monotonic()
        _require(remaining > 0, 'network_deadline')
        return remaining

    def response(self, initial, *, asset, limit, exact):
        allowed = {asset_url(path) for path in ASSET_PATHS} if asset else _metadata_urls()
        _require(initial in allowed, 'unexpected_source')
        url = initial
        for attempt in range(MAX_REDIRECTS + 1):
            _url(url, asset=asset)
            request = urllib.request.Request(url, headers={'Accept-Encoding': 'identity',
                                              'User-Agent': 'repository-standards-asset-qualification/1'}, method='GET')
            try:
                response = self.opener.open(request, timeout=min(NETWORK_TIMEOUT, self.remaining()))
            except urllib.error.HTTPError as error:
                response = error
            except Exception:
                raise SnapshotError('network_unavailable') from None
            try:
                self.remaining()
                status = response.status
                _require(type(status) is int, 'unexpected_status')
                if status in (301, 302, 303, 307, 308):
                    locations = response.headers.get_all('Location', [])
                    _require(attempt < MAX_REDIRECTS and len(locations) == 1
                             and type(locations[0]) is str and 0 < len(locations[0]) <= MAX_URL_BYTES,
                             'redirect_budget_or_location')
                    _require(not any(ord(char) <= 32 or ord(char) == 127 for char in locations[0]), 'unsafe_redirect')
                    url = urllib.parse.urljoin(url, locations[0])
                    _url(url, asset=asset)
                    continue
                _require(status == 200, 'unexpected_status')
                encodings = response.headers.get_all('Content-Encoding', [])
                _require(not encodings or encodings == ['identity'], 'encoded_response')
                _require(response.headers.get('Content-Range') is None, 'partial_response')
                lengths = response.headers.get_all('Content-Length', [])
                if lengths:
                    _require(len(lengths) == 1 and re.fullmatch(r'[0-9]{1,10}', lengths[0]) is not None,
                             'invalid_content_length')
                    length = int(lengths[0])
                    _require(0 < length <= limit and (not exact or length == limit), 'asset_size_mismatch')
                return response
            except BaseException:
                response.close()
                raise
            finally:
                if response.status in (301, 302, 303, 307, 308):
                    response.close()
        raise SnapshotError('redirect_budget_or_location')

    def chunks(self, response, limit):
        total = 0
        try:
            while True:
                self.remaining()
                try:
                    chunk = response.read1(min(CHUNK_BYTES, limit - total + 1))
                except Exception:
                    raise SnapshotError('network_unavailable') from None
                self.remaining()
                _require(type(chunk) is bytes, 'invalid_response_stream')
                if not chunk:
                    break
                total += len(chunk)
                _require(total <= limit, 'asset_size_mismatch')
                yield chunk
        finally:
            response.close()

    def get_metadata(self, url, limit):
        _require(type(limit) is int and 0 < limit <= preflight.MAX_METADATA, 'metadata_budget')
        response = self.response(url, asset=False, limit=limit, exact=False)
        return b''.join(self.chunks(response, limit))


def _parent(value):
    parent = _path(value)
    _require(not parent.is_relative_to(ROOT), 'temporary_parent_inside_source')
    try:
        descriptor = verifier._open_asset_directory(parent)
        info = os.fstat(descriptor)
        if info.st_uid != os.geteuid() or info.st_mode & 0o022:
            os.close(descriptor)
            raise SnapshotError('private_temporary_parent_required')
        return parent, descriptor
    except (OSError, AttributeError, NotImplementedError):
        raise SnapshotError('temporary_parent_unavailable') from None


def _new_snapshot(parent_descriptor):
    for _ in range(3):
        name = 'nli-asset-' + secrets.token_hex(12)
        try:
            os.mkdir(name, mode=0o700, dir_fd=parent_descriptor)
        except FileExistsError:
            continue
        # Return the created name before any fallible open/chmod operation so
        # the caller can clean up an empty directory after an early failure.
        return name
    raise SnapshotError('snapshot_name_collision')


def _download(transport, descriptor, item, created):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        output = os.open(item['snapshot_name'], flags, 0o600, dir_fd=descriptor)
    except OSError:
        raise SnapshotError('exclusive_asset_creation_failed') from None
    created.append(item['snapshot_name'])
    digest, size = hashlib.sha256(), 0
    with os.fdopen(output, 'wb') as stream:
        response = transport.response(asset_url(item['path']), asset=True, limit=item['bytes'], exact=True)
        for chunk in transport.chunks(response, item['bytes']):
            stream.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    _require(size == item['bytes'], 'asset_size_mismatch')
    _require(digest.hexdigest() == item['sha256'], 'asset_digest_mismatch')


def _release(parent_descriptor, name, descriptor, created):
    try:
        current = os.stat(name, dir_fd=parent_descriptor, follow_symlinks=False)
        _require(stat.S_ISDIR(current.st_mode), 'snapshot_cleanup_failed')
        if descriptor is not None:
            original = os.fstat(descriptor)
            _require((current.st_dev, current.st_ino) == (original.st_dev, original.st_ino), 'snapshot_cleanup_failed')
        else:
            _require(not created, 'snapshot_cleanup_failed')
        for filename in created:
            os.unlink(filename, dir_fd=descriptor)
        os.rmdir(name, dir_fd=parent_descriptor)
    except (OSError, SnapshotError):
        return False
    return True


def _receipt(revision):
    return {'schema_version': 1, 'mode': 'nli_asset_snapshot', 'disposition': 'failed',
            'reason': None, 'source_revision': revision if _hex(revision, 40) else None,
            'model_id': MODEL_ID, 'model_revision': MODEL_REVISION,
            'asset_manifest_sha256': None, 'source_files_sha256': {}, 'metadata_receipt_sha256': None,
            'files': [], 'total_asset_bytes': 0, 'metadata_verified': False, 'assets_downloaded': False,
            'assets_verified': False, 'snapshot_released': True, 'model_retained': False,
            'model_executed': False, 'runtime_qualified': False, 'licence_approved': False,
            'provenance_authenticated': False, 'authority': dict(AUTHORITY)}


def validate_receipt(value, *, revision, source_files_sha256):
    """Strict documentary consistency only; archive/native authentication is separate."""
    expected_shape = set(_receipt(revision))
    _require(_hex(revision, 40) and type(source_files_sha256) is dict
             and set(source_files_sha256) == set(SOURCE_FILES)
             and all(_hex(item, 64) for item in source_files_sha256.values()), 'invalid_expected_binding')
    _require(type(value) is dict and set(value) == expected_shape, 'invalid_snapshot_receipt')
    _require(type(value['schema_version']) is int and value['schema_version'] == 1
             and value['mode'] == 'nli_asset_snapshot' and value['disposition'] == 'verified_and_released'
             and value['reason'] is None and value['source_revision'] == revision
             and value['model_id'] == MODEL_ID and value['model_revision'] == MODEL_REVISION
             and value['source_files_sha256'] == source_files_sha256
             and value['asset_manifest_sha256'] == source_files_sha256['tooling/integration-model.sha256']
             and _hex(value['metadata_receipt_sha256'], 64)
             and all(value[key] is True for key in _TRUE_FLAGS)
             and all(value[key] is False for key in _FALSE_FLAGS)
             and type(value['authority']) is dict and set(value['authority']) == set(AUTHORITY)
             and all(value['authority'][key] is False for key in AUTHORITY)
             and type(value['total_asset_bytes']) is int and value['total_asset_bytes'] == TOTAL_ASSET_BYTES,
             'invalid_snapshot_receipt')
    try:
        _require(canonical_json(value['files']) == canonical_json(expected_files()), 'invalid_snapshot_files')
    except (TypeError, ValueError):
        raise SnapshotError('invalid_snapshot_files') from None


def run(*, revision, temp_parent, _consume_verified=None):
    """Acquire and release; a trusted in-process consumer may use the live snapshot.

    No CLI option selects a consumer, command, asset or retention mode. The sole
    production consumer is the fixed isolated load canary. It must return only
    after its container is removed; acquisition itself imports no model runtime.
    This receipt describes asset verification, not the consumer's qualification.
    """
    result = _receipt(revision)
    parent_descriptor, descriptor, name = None, None, None
    created = []
    try:
        _require(_hex(revision, 40), 'invalid_source_revision')
        parent, parent_descriptor = _parent(temp_parent)
        sources = source_hashes()
        result.update(source_files_sha256=sources,
                      asset_manifest_sha256=sources['tooling/integration-model.sha256'])
        files = expected_files()
        transport = _Transport()
        try:
            metadata = preflight.fetch_candidate(preflight.CANDIDATES['minilm'], transport.get_metadata)
        except Exception:
            raise SnapshotError('preflight_failed') from None
        _require(metadata['small_file_sha256']['config.json'] == files[0]['sha256'], 'preflight_manifest_mismatch')
        result.update(metadata_verified=True, metadata_receipt_sha256=_sha(canonical_json(metadata)))
        name = _new_snapshot(parent_descriptor)
        result.update(snapshot_released=False, model_retained=True)
        descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_descriptor)
        os.fchmod(descriptor, 0o700)
        for item in files:
            _download(transport, descriptor, item, created)
        result['assets_downloaded'] = True
        try:
            verified = verifier.verify_assets(parent / name)
        except Exception:
            raise SnapshotError('asset_verification_failed') from None
        _require(verified == {item['snapshot_name']: item['sha256'] for item in files}, 'asset_verification_failed')
        result['assets_verified'] = True
        if _consume_verified is not None:
            _consume_verified(parent / name)
            _require(verifier.verify_assets(parent / name) == verified, 'asset_changed_after_consumer')
        _require(source_hashes() == sources, 'source_changed')
        result.update(disposition='verified_and_released', files=files, total_asset_bytes=TOTAL_ASSET_BYTES)
    except SnapshotError as error:
        result['reason'] = str(error)
    except Exception:
        result['reason'] = 'asset_snapshot_failed'
    finally:
        if name is not None:
            released = _release(parent_descriptor, name, descriptor, created)
            result.update(snapshot_released=released, model_retained=not released)
            if not released:
                result.update(disposition='failed', reason='snapshot_cleanup_failed')
            if descriptor is not None:
                os.close(descriptor)
        if parent_descriptor is not None:
            os.close(parent_descriptor)
    if result['disposition'] != 'verified_and_released':
        result.update(files=[], total_asset_bytes=0)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--temp-parent', type=Path, required=True)
    arguments = parser.parse_args(argv)
    result = run(revision=arguments.revision, temp_parent=arguments.temp_parent)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0 if result['disposition'] == 'verified_and_released' else 2


if __name__ == '__main__':
    raise SystemExit(main())
