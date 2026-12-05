"""Bounded, pinned CPU runtime archive observation. Never extract or execute."""

import argparse
import gzip
import hashlib
import io
import json
import re
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

from decision_asset_preflight import ARCHIVE, AUTHORITY, DOWNLOAD_URL, load_pins
from nli_asset_snapshot import _make_opener
from decision_runtime_elf import ElfError, inspect_elf, dependency_inventory

ARCHIVE_BYTES = 22686210
MAX_INFLATED = 256 * 1024 * 1024
MAX_MEMBERS = 512
CHUNK = 65536
CDN_HOSTS = frozenset(('release-assets.githubusercontent.com', 'objects.githubusercontent.com'))


class ArchiveError(ValueError):
    """Fixed public reason, no response bodies, paths or credentials."""


def _require(condition, reason='archive_inventory_unverified'):
    if not condition:
        raise ArchiveError(reason)


def validate_url(value, *, initial):
    try:
        _require(type(value) is str and 0 < len(value) <= 8192
                 and all(32 < ord(c) < 127 for c in value), 'unsafe_release_url')
        parsed = urllib.parse.urlsplit(value)
        _require(parsed.scheme == 'https' and parsed.username is None and parsed.password is None
                 and parsed.port in (None, 443) and not parsed.fragment
                 and parsed.path.startswith('/')
                 and (value == DOWNLOAD_URL if initial else parsed.hostname in CDN_HOSTS),
                 'unsafe_release_url')
    except ValueError:
        raise ArchiveError('unsafe_release_url') from None


def read_exact(response, size, remaining):
    result = bytearray()
    try:
        _require(type(size) is int and 0 < size <= ARCHIVE_BYTES, 'archive_size')
        while True:
            _require(remaining() > 0, 'archive_deadline')
            chunk = response.read1(min(CHUNK, size - len(result) + 1))
            _require(remaining() > 0, 'archive_deadline')
            _require(type(chunk) is bytes, 'archive_stream')
            if not chunk:
                break
            result.extend(chunk)
            _require(len(result) <= size, 'archive_size')
        _require(len(result) == size, 'archive_size')
        return bytes(result)
    except ArchiveError:
        raise
    except (OSError, ValueError):
        raise ArchiveError('archive_unavailable') from None
    finally:
        response.close()


def download_archive():
    """One fixed anonymous GET and bounded validated CDN redirects, no credentials."""
    opener = _make_opener()
    deadline = time.monotonic() + 100

    def remaining():
        return deadline - time.monotonic()

    url = DOWNLOAD_URL
    for attempt in range(4):
        validate_url(url, initial=attempt == 0)
        _require(remaining() > 0, 'archive_deadline')
        request = urllib.request.Request(url, headers={
            'Accept-Encoding': 'identity', 'User-Agent': 'repository-standards-runtime-qualification/1',
        }, method='GET')
        try:
            response = opener.open(request, timeout=min(15, remaining()))
        except urllib.error.HTTPError as error:
            response = error
        except (OSError, ValueError):
            raise ArchiveError('archive_unavailable') from None
        try:
            _require(remaining() > 0, 'archive_deadline')
            if response.status in (301, 302, 303, 307, 308):
                locations = response.headers.get_all('Location', [])
                _require(attempt < 3 and len(locations) == 1
                         and 0 < len(locations[0]) <= 8192
                         and all(32 < ord(c) < 127 for c in locations[0]),
                         'archive_redirect')
                url = urllib.parse.urljoin(url, locations[0])
                validate_url(url, initial=False)
                continue
            _require(response.status == 200, 'archive_status')
            encodings = response.headers.get_all('Content-Encoding', [])
            _require(not encodings or encodings == ['identity'], 'archive_encoding')
            _require(response.headers.get('Content-Range') is None, 'archive_partial')
            lengths = response.headers.get_all('Content-Length', [])
            _require(not lengths or (len(lengths) == 1 and lengths[0] == str(ARCHIVE_BYTES)),
                     'archive_size')
            return read_exact(response, ARCHIVE_BYTES, remaining)
        finally:
            response.close()
    raise ArchiveError('archive_redirect')


def _member_name(value):
    _require(type(value) is str and 0 < len(value) <= 256)
    if value.startswith('./'):
        value = value[2:]
    if value.endswith('/'):
        value = value[:-1]
    _require(value and all(re.fullmatch(r'[A-Za-z0-9._+-]+', part)
                           and part not in ('.', '..') for part in value.split('/')))
    return value


def _inspect(inflated, *, with_dependencies=False):
    entries, folded, prefixes, elf_records = {}, set(), {}, {}
    servers = []
    root_seen = False
    with tarfile.open(fileobj=io.BytesIO(inflated), mode='r:') as tar:
        for count, member in enumerate(tar, 1):
            _require(count <= MAX_MEMBERS and member.sparse is None
                     and not any(key.startswith('GNU.sparse') for key in member.pax_headers)
                     and not member.mode & 0o6000)
            if member.name in ('.', './'):
                _require(member.isdir() and not root_seen and member.size == 0)
                root_seen = True
                continue
            name = _member_name(member.name)
            _require(name.casefold() not in folded)
            folded.add(name.casefold())
            parts = name.split('/')
            for i in range(1, len(parts) + 1):
                prefix = '/'.join(parts[:i])
                _require(prefixes.setdefault(prefix.casefold(), prefix) == prefix)
            if member.isdir():
                _require(member.size == 0)
                entries[name] = {'type': 'directory'}
            elif member.issym():
                _require(member.size == 0)
                target = _member_name(member.linkname)
                # Only a same-directory link to another declared member.
                _require('/' not in target)
                parent = name.rpartition('/')[0]
                entries[name] = {'type': 'symlink', 'target': f'{parent}/{target}' if parent else target}
            elif member.type in (tarfile.REGTYPE, tarfile.AREGTYPE):
                _require(type(member.size) is int and 0 <= member.size <= MAX_INFLATED)
                digest = hashlib.sha256()
                total, first = 0, b''
                with tar.extractfile(member) as stream:
                    while chunk := stream.read(CHUNK):
                        if total == 0:
                            first = chunk[:64]
                        total += len(chunk)
                        _require(total <= member.size)
                        digest.update(chunk)
                _require(total == member.size)
                entries[name] = {'type': 'regular', 'bytes': total, 'sha256': digest.hexdigest(),
                                 'executable': bool(member.mode & 0o111)}
                if with_dependencies and first.startswith(b'\x7fELF'):
                    with tar.extractfile(member) as stream:
                        elf_bytes = stream.read(member.size + 1)
                    _require(len(elf_bytes) == member.size)
                    elf_records[name] = inspect_elf(elf_bytes)
                if parts[-1] == 'llama-server':
                    _require(len(first) >= 20 and first[:6] == b'\x7fELF\x02\x01'
                             and int.from_bytes(first[18:20], 'little') == 62
                             and entries[name]['executable'])
                    servers.append(name)
            else:
                raise ArchiveError('archive_inventory_unverified')
    _require(len(servers) == 1)
    for name, row in entries.items():
        parts = name.split('/')
        for i in range(1, len(parts)):
            parent = '/'.join(parts[:i])
            _require(parent not in entries or entries[parent]['type'] == 'directory')
        if row['type'] == 'symlink':
            seen = {name}
            target = row['target']
            while True:
                _require(target in entries and target not in seen)
                seen.add(target)
                if entries[target]['type'] != 'symlink':
                    _require(entries[target]['type'] == 'regular')
                    break
                target = entries[target]['target']
    regular = [row for row in entries.values() if row['type'] == 'regular']
    symlinks = sum(row['type'] == 'symlink' for row in entries.values())
    server = servers[0]
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    report = {'regular_files': len(regular), 'symlinks': symlinks,
            'regular_file_bytes': sum(row['bytes'] for row in regular),
            'server_member': server, 'server_sha256': entries[server]['sha256'],
            'inventory_sha256': digest}
    if with_dependencies:
        report['dependency_inventory'] = dependency_inventory(entries, elf_records, server)
    return report


def verify_archive(raw, *, with_dependencies=False):
    """Verify exact compressed bytes and inspect a bounded in-memory inventory."""
    try:
        _require(type(raw) is bytes and len(raw) == ARCHIVE_BYTES, 'archive_size')
        digest = hashlib.sha256(raw).hexdigest()
        _require(digest == load_pins()[ARCHIVE], 'archive_digest')
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            inflated = stream.read(MAX_INFLATED + 1)
        _require(0 < len(inflated) <= MAX_INFLATED, 'archive_inflated_budget')
        inventory = _inspect(inflated, with_dependencies=with_dependencies)
        return {'schema_version': 1, 'scope': 'public_runtime_archive_only',
                'runtime_tag': 'b11960', 'archive': ARCHIVE, 'archive_bytes': len(raw),
                'archive_sha256': digest, 'archive_bytes_verified': True,
                'archive_inventory_verified': True, **inventory,
                'archive_extracted': False, 'runtime_executed': False,
                'runtime_qualified': False, 'model_weights_downloaded': False,
                'model_executed': False, 'provenance_authenticated': False,
                'licence_approved': False, **AUTHORITY}
    except ArchiveError:
        raise
    except ElfError:
        raise ArchiveError('elf_dependency_inventory_unverified') from None
    except (OSError, ValueError, TypeError, EOFError, tarfile.TarError, KeyError, AttributeError, OverflowError):
        raise ArchiveError('archive_inventory_unverified') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.revision):
        raise SystemExit(2)
    downloaded = False
    try:
        raw = download_archive()
        downloaded = True
        report = verify_archive(raw, with_dependencies=True)
    except ArchiveError as error:
        report = {'schema_version': 1, 'scope': 'public_runtime_archive_only',
                  'reason': str(error), 'archive_bytes_verified': False,
                  'archive_inventory_verified': False, 'archive_extracted': False,
                  'runtime_executed': False, 'runtime_qualified': False,
                  'model_weights_downloaded': False, 'model_executed': False,
                  'provenance_authenticated': False, 'licence_approved': False, **AUTHORITY}
    report.update(source_revision=args.revision, archive_downloaded=downloaded)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['archive_inventory_verified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
