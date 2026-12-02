"""Synthetic transport and real descriptor-based verification; never fetch weights."""

import builtins
import copy
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import nli_asset_snapshot as snapshot


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


class Response:
    def __init__(self, raw=b'', *, status=200, headers=None):
        self.status = status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value
        self.stream = io.BytesIO(raw)
        self.read_sizes = []
        self.closed = False

    def read1(self, size):
        self.read_sizes.append(size)
        return self.stream.read(min(size, 17))

    def close(self):
        self.closed = True


class SnapshotFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='nli-snapshot-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.parent = self.root / 'private'
        self.parent.mkdir(mode=0o700)
        self.revision = 'a' * 40
        self.card = b'---\nlicense: apache-2.0\n---\nInvented test card\n'
        self.config = json.dumps({'model_type': 'roberta', 'architectures': ['RobertaForSequenceClassification'],
                                  'id2label': snapshot.preflight.LABELS,
                                  'label2id': {label: int(key) for key, label in snapshot.preflight.LABELS.items()}}).encode()
        self.contents = {'config.json': self.config, 'tokenizer.json': b'{"invented":"tokenizer"}',
                         'onnx/model_quint8_avx2.onnx': b'invented ONNX bytes; never executed'}
        self.files = [{'path': path, 'snapshot_name': path.rsplit('/', 1)[-1], 'bytes': len(raw),
                       'sha256': hashlib.sha256(raw).hexdigest()} for path, raw in self.contents.items()]
        self.manifest = self.root / 'fixture.sha256'
        self.manifest.write_text(''.join(f"{item['sha256']}  {item['snapshot_name']}\n" for item in self.files))
        expected = copy.deepcopy(snapshot.preflight.CANDIDATES['minilm'])
        expected['files'] = {path: (len(raw), git_blob(raw),
                                   hashlib.sha256(raw).hexdigest() if path.endswith('.onnx') else None)
                             for path, raw in {'README.md': self.card, **self.contents}.items()}
        self.expected = expected
        self.meta = {'id': expected['id'], 'sha': expected['revision'], 'private': False,
                     'gated': False, 'disabled': False, 'tags': ['license:apache-2.0', 'onnx']}
        self.tree = []
        for path, (size, oid, lfs) in expected['files'].items():
            item = {'path': path, 'size': size, 'oid': oid, 'type': 'file'}
            if lfs is not None:
                item['lfs'] = {'size': size, 'oid': lfs}
            self.tree.append(item)
        for patcher in (patch.object(snapshot, 'expected_files', return_value=copy.deepcopy(self.files)),
                        patch.object(snapshot, 'TOTAL_ASSET_BYTES', sum(item['bytes'] for item in self.files)),
                        patch.dict(snapshot.preflight.CANDIDATES, {'minilm': expected}),
                        patch.object(snapshot.verifier, 'ASSET_MANIFEST', self.manifest)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.requests, self.responses = [], []
        self.changes = {}
        self.redirects = {}
        self.opener = type('Opener', (), {'open': self.open})()
        patcher = patch.object(snapshot, '_make_opener', return_value=self.opener)
        patcher.start()
        self.addCleanup(patcher.stop)

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        url = request.full_url
        if url in self.redirects:
            result = self.redirects[url]
        elif '/api/models/' in url and '/revision/' in url:
            result = Response(json.dumps(self.meta).encode())
        elif '/api/models/' in url and '/tree/' in url:
            result = Response(json.dumps(self.tree).encode())
        elif '/raw/' in url:
            result = Response(self.card if url.endswith('/README.md') else self.config)
        else:
            path = url.split('/resolve/' + snapshot.MODEL_REVISION + '/', 1)[-1]
            raw = self.changes.get(path, self.contents.get(path, b'unexpected URL'))
            result = raw if isinstance(raw, Response) else Response(raw, headers={'Content-Length': str(len(raw))})
        self.responses.append(result)
        return result

    def run_snapshot(self, **changes):
        return snapshot.run(**{'revision': self.revision, 'temp_parent': self.parent, **changes})

    def test_trusted_consumer_sees_only_verified_live_snapshot_then_cleanup(self):
        seen = []

        def consume(path):
            seen.append(path)
            self.assertEqual(snapshot.verifier.verify_assets(path),
                             {item['snapshot_name']: item['sha256'] for item in self.files})
            self.assertTrue(path.is_dir())

        receipt = self.run_snapshot(_consume_verified=consume)
        self.assertEqual(receipt['disposition'], 'verified_and_released')
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].exists())
        self.assertFalse(receipt['model_executed'])

    def test_failed_consumer_still_releases_snapshot_and_cannot_qualify(self):
        seen = []

        def consume(path):
            seen.append(path)
            raise TimeoutError('private runtime output must not escape')

        receipt = self.run_snapshot(_consume_verified=consume)
        self.assertEqual(receipt['disposition'], 'failed')
        self.assertEqual(receipt['reason'], 'asset_snapshot_failed')
        self.assertTrue(receipt['snapshot_released'])
        self.assertFalse(receipt['model_retained'])
        self.assertFalse(seen[0].exists())

    def test_bad_assets_prevent_consumer_and_mutated_assets_cannot_qualify(self):
        calls = []
        self.changes['tokenizer.json'] = b'altered'
        receipt = self.run_snapshot(_consume_verified=calls.append)
        self.assertEqual(receipt['disposition'], 'failed')
        self.assertEqual(calls, [])
        self.changes.clear()

        def consume(path):
            (path / 'tokenizer.json').write_bytes(b'altered after verification')

        receipt = self.run_snapshot(_consume_verified=consume)
        self.assertEqual(receipt['disposition'], 'failed')
        self.assertTrue(receipt['snapshot_released'])

    def test_consumer_cannot_replace_the_acquisition_sources(self):
        original = snapshot.source_hashes()
        changed = dict(original, **{'scripts/nli_asset_snapshot.py': 'b' * 64})
        with patch.object(snapshot, 'source_hashes', side_effect=[original, changed]):
            receipt = self.run_snapshot(_consume_verified=lambda path: None)
        self.assertEqual(receipt['disposition'], 'failed')
        self.assertEqual(receipt['reason'], 'source_changed')
        self.assertTrue(receipt['snapshot_released'])

    def assert_failed_and_released(self, result):
        self.assertEqual(result['disposition'], 'failed')
        self.assertFalse(result['assets_verified'])
        self.assertTrue(result['snapshot_released'])
        self.assertFalse(result['model_retained'])
        self.assertTrue(all(flag is False for flag in result['authority'].values()))
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_streamed_snapshot_passes_existing_verifier_then_is_released(self):
        inspected = []
        original = snapshot.verifier.verify_assets

        def inspect(path):
            inspected.append(Path(path))
            self.assertEqual(Path(path).stat().st_mode & 0o777, 0o700)
            self.assertEqual({item.name for item in Path(path).iterdir()}, {item['snapshot_name'] for item in self.files})
            for item in self.files:
                local = Path(path) / item['snapshot_name']
                self.assertEqual(local.stat().st_mode & 0o777, 0o600)
                self.assertEqual(local.read_bytes(), self.contents[item['path']])
            return original(path)

        with patch.object(snapshot.verifier, 'verify_assets', side_effect=inspect):
            result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'verified_and_released')
        self.assertEqual(result['files'], self.files)
        self.assertEqual(result['total_asset_bytes'], sum(map(len, self.contents.values())))
        self.assertTrue(result['metadata_verified'])
        self.assertTrue(result['assets_downloaded'])
        self.assertTrue(result['assets_verified'])
        self.assertTrue(result['snapshot_released'])
        self.assertFalse(result['model_retained'])
        self.assertTrue(inspected and all(not path.exists() for path in inspected))
        self.assertEqual(list(self.parent.iterdir()), [])
        self.assertEqual(len(self.requests), 7)
        self.assertTrue(all(response.closed for response in self.responses))
        preflight = snapshot.preflight.inspect_candidate(self.expected, self.meta, self.tree, self.card, self.config)
        self.assertEqual(result['metadata_receipt_sha256'], hashlib.sha256(snapshot.canonical_json(preflight)).hexdigest())
        self.assertEqual(result['asset_manifest_sha256'], hashlib.sha256(self.manifest.read_bytes()).hexdigest())
        snapshot.validate_receipt(result, revision=self.revision, source_files_sha256=snapshot.source_hashes())

    def test_small_file_preflight_must_pass_before_any_large_download(self):
        self.config += b' '
        result = self.run_snapshot()
        self.assert_failed_and_released(result)
        self.assertFalse(result['metadata_verified'])
        self.assertFalse(any('/resolve/' in request.full_url for request, _ in self.requests))

    def test_swapped_truncated_and_oversized_asset_bytes_fail_and_cleanup(self):
        path = 'tokenizer.json'
        original = self.contents[path]
        for bad in (b'x' * len(original), original[:-1], original + b'x'):
            with self.subTest(length=len(bad)):
                self.changes[path] = Response(bad)  # Omitted length forces streamed enforcement.
                result = self.run_snapshot()
                self.assert_failed_and_released(result)
                self.assertEqual(result['files'], [])

    def test_declared_size_status_and_encoded_transfer_fail_before_asset_use(self):
        path = 'tokenizer.json'
        for response in (Response(b'', status=403), Response(b'', status=206),
                         Response(self.contents[path], headers={'Content-Length': '999999999'}),
                         Response(self.contents[path], headers={'Content-Length': str(len(self.contents[path])),
                                                               'Content-Encoding': 'gzip'})):
            with self.subTest(status=response.status, headers=str(response.headers)):
                self.changes[path] = response
                result = self.run_snapshot()
                self.assert_failed_and_released(result)
                self.assertEqual(response.read_sizes, [])

    def test_only_bounded_anonymous_https_redirects_are_followed(self):
        initial = snapshot.asset_url('onnx/model_quint8_avx2.onnx')
        signed = 'https://cas-bridge.xethub.hf.co/public-object?X-Amz-Signature=never-log-this'
        self.redirects[initial] = Response(status=302, headers={'Location': signed})
        self.redirects[signed] = Response(self.contents['onnx/model_quint8_avx2.onnx'])
        result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'verified_and_released')
        self.assertNotIn('never-log-this', json.dumps(result))
        for request, timeout in self.requests:
            self.assertEqual(request.get_method(), 'GET')
            self.assertTrue(0 < timeout <= snapshot.NETWORK_TIMEOUT)
            self.assertFalse({'authorization', 'proxy-authorization', 'cookie'} & {key.lower() for key in request.headers})
            self.assertEqual(request.headers.get('Accept-encoding'), 'identity')

    def test_redirect_host_credentials_protocol_and_count_are_restricted(self):
        initial = snapshot.asset_url('tokenizer.json')
        invalid = ['http://huggingface.co/file', 'https://user:secret@huggingface.co/file',
                   'https://huggingface.co.attacker.invalid/file', 'https://127.0.0.1/file',
                   'https://huggingface.co:444/file', 'https://huggingface.co/file#fragment',
                   'https://huggingface.co/file\r\nAuthorization:secret']
        for location in invalid:
            with self.subTest(location=location):
                self.redirects[initial] = Response(status=302, headers={'Location': location})
                before = len(self.requests)
                result = self.run_snapshot()
                self.assert_failed_and_released(result)
                self.assertFalse(any(request.full_url == location for request, _ in self.requests[before:]))
        self.redirects[initial] = Response(status=302, headers={'Location': initial})
        before = len(self.requests)
        self.assert_failed_and_released(self.run_snapshot())
        self.assertLessEqual(len(self.requests) - before, 4 + 1 + snapshot.MAX_REDIRECTS + 1)

    def test_partial_network_failure_closes_stream_and_releases_snapshot_without_echo(self):
        bad = Response(self.contents['tokenizer.json'])
        bad.read1 = lambda _: (_ for _ in ()).throw(OSError('https://signed.invalid/private-token'))
        self.changes['tokenizer.json'] = bad
        result = self.run_snapshot()
        self.assert_failed_and_released(result)
        self.assertTrue(bad.closed)
        self.assertNotIn('private-token', json.dumps(result))

    def test_parent_must_be_owned_nonwritable_by_others_and_outside_source(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.parent, target_is_directory=True)
        public = self.root / 'public'
        public.mkdir()
        public.chmod(0o777)
        for parent in (alias, public, Path(snapshot.__file__).resolve().parents[1],
                       self.root / 'missing', self.root / '\ud800'):
            with self.subTest(parent=str(parent)):
                result = self.run_snapshot(temp_parent=parent)
                self.assertEqual(result['disposition'], 'failed')
                self.assertFalse(result['model_retained'])
        self.assertEqual(self.requests, [])

    def test_existing_snapshot_name_is_not_overwritten_or_removed(self):
        existing = self.parent / ('nli-asset-' + 'a' * 24)
        existing.mkdir(mode=0o700)
        marker = existing / 'keep.txt'
        marker.write_text('existing private data')
        with patch.object(snapshot.secrets, 'token_hex', return_value='a' * 24):
            result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'failed')
        self.assertEqual(marker.read_text(), 'existing private data')
        self.assertEqual(list(self.parent.iterdir()), [existing])

    def test_creation_open_and_permission_failures_release_empty_directory_and_descriptor(self):
        original_open = os.open
        descriptors = []

        def fail_open(path, *args, **kwargs):
            if type(path) is str and path.startswith('nli-asset-') and len(path) == 34:
                raise PermissionError('private creation failure')
            return original_open(path, *args, **kwargs)

        def fail_mode(descriptor, _mode):
            descriptors.append(descriptor)
            raise PermissionError('private permission failure')

        for operation, failing in (('open', fail_open), ('fchmod', fail_mode)):
            with self.subTest(operation=operation):
                with patch.object(snapshot.os, operation, side_effect=failing):
                    result = self.run_snapshot()
                self.assert_failed_and_released(result)
        for descriptor in descriptors:
            with self.assertRaises(OSError):
                os.fstat(descriptor)

    def test_cleanup_failure_cannot_claim_release_or_success(self):
        with patch.object(snapshot.os, 'unlink', side_effect=PermissionError('private cleanup failure')):
            result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'failed')
        self.assertEqual(result['reason'], 'snapshot_cleanup_failed')
        self.assertFalse(result['snapshot_released'])
        self.assertTrue(result['model_retained'])
        self.assertTrue(list(self.parent.iterdir()))
        self.assertTrue(all(value is False for value in result['authority'].values()))
        self.assertNotIn('private cleanup failure', json.dumps(result))

    def test_cleanup_failure_after_creation_open_error_is_reported_truthfully(self):
        original_open = os.open

        def fail_open(path, *args, **kwargs):
            if type(path) is str and path.startswith('nli-asset-') and len(path) == 34:
                raise PermissionError('private creation failure')
            return original_open(path, *args, **kwargs)

        with patch.object(snapshot.os, 'open', side_effect=fail_open):
            with patch.object(snapshot.os, 'rmdir', side_effect=PermissionError('private cleanup failure')):
                result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'failed')
        self.assertEqual(result['reason'], 'snapshot_cleanup_failed')
        self.assertFalse(result['snapshot_released'])
        self.assertTrue(result['model_retained'])

    def test_deadline_is_rechecked_after_each_stream_read_and_partial_files_released(self):
        clock = [0]
        response = Response(self.contents['tokenizer.json'])
        original_read = response.read1

        def delayed_read(size):
            clock[0] = snapshot.MAX_DURATION_SECONDS + 1
            return original_read(size)

        response.read1 = delayed_read
        self.changes['tokenizer.json'] = response
        with patch.object(snapshot.time, 'monotonic', side_effect=lambda: clock[0]):
            result = self.run_snapshot()
        self.assert_failed_and_released(result)
        self.assertEqual(result['reason'], 'network_deadline')
        self.assertTrue(response.closed)

    def test_existing_verifier_remains_mandatory_and_cannot_be_self_certified(self):
        with patch.object(snapshot.verifier, 'verify_assets', side_effect=ValueError('private verifier text')):
            result = self.run_snapshot()
        self.assert_failed_and_released(result)
        self.assertNotIn('private verifier text', json.dumps(result))

    def test_inference_engines_and_model_loader_are_never_imported(self):
        original = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name.split('.')[0] in {'onnxruntime', 'tokenizers', 'transformers', 'torch', 'semantic_benchmark'}:
                raise AssertionError('model execution dependency imported')
            return original(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=guarded):
            result = self.run_snapshot()
        self.assertEqual(result['disposition'], 'verified_and_released')
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['runtime_qualified'])
        self.assertFalse(result['licence_approved'])
        self.assertFalse(result['provenance_authenticated'])
        self.assertTrue(all(value is False for value in result['authority'].values()))

    def test_success_validator_rejects_changed_identity_sizes_sources_flags_and_unknown_fields(self):
        result = self.run_snapshot()
        for key, value in (('source_revision', 'b' * 40), ('model_revision', 'b' * 40),
                           ('model_id', 'other/model'), ('snapshot_released', False),
                           ('assets_verified', 1), ('model_retained', True), ('unexpected', 'claim')):
            with self.subTest(key=key):
                changed = copy.deepcopy(result)
                changed[key] = value
                with self.assertRaises(snapshot.SnapshotError):
                    snapshot.validate_receipt(changed, revision=self.revision,
                                              source_files_sha256=snapshot.source_hashes())
        for change in ('hash', 'size', 'source', 'authority'):
            changed = copy.deepcopy(result)
            if change == 'hash':
                changed['files'][0]['sha256'] = 'b' * 64
            elif change == 'size':
                changed['files'][0]['bytes'] += 1
            elif change == 'source':
                changed['source_files_sha256'][snapshot.SOURCE_FILES[0]] = 'b' * 64
            else:
                changed['authority']['inference_authorized'] = True
            with self.subTest(change=change), self.assertRaises(snapshot.SnapshotError):
                snapshot.validate_receipt(changed, revision=self.revision,
                                          source_files_sha256=snapshot.source_hashes())

    def test_cli_emits_only_small_receipt_and_fixed_failure_with_false_authorities(self):
        for revision, expected in ((self.revision, 0), ('main-private-value', 2)):
            with self.subTest(revision=revision):
                output = io.StringIO()
                with redirect_stdout(output):
                    status = snapshot.main(['--revision', revision, '--temp-parent', str(self.parent)])
                self.assertEqual(status, expected)
                result = json.loads(output.getvalue())
                self.assertTrue(all(value is False for value in result['authority'].values()))
                self.assertLess(len(output.getvalue()), 16 * 1024)
                self.assertNotIn('main-private-value', output.getvalue())


class SnapshotOriginalContractTests(unittest.TestCase):
    def test_original_three_assets_match_canonical_manifest_and_fixed_total(self):
        files = snapshot.expected_files()
        self.assertEqual([(item['path'], item['bytes']) for item in files],
                         [('config.json', 993), ('tokenizer.json', 3558900),
                          ('onnx/model_quint8_avx2.onnx', 82823063)])
        self.assertEqual(sum(item['bytes'] for item in files), 86382956)
        manifest = snapshot.verifier.parse_manifest(snapshot.verifier.ASSET_MANIFEST.read_text())
        self.assertEqual({item['snapshot_name']: item['sha256'] for item in files}, manifest)
        self.assertEqual(snapshot.MODEL_REVISION, 'c847a3c0e1cad93a5343183ef183f3044e3fc7c2')

    def test_source_closure_hashes_actual_scripts_manifests_and_workflow(self):
        root = Path(snapshot.__file__).resolve().parents[1]
        expected = {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in snapshot.SOURCE_FILES}
        self.assertEqual(snapshot.source_hashes(), expected)
        self.assertEqual(len(expected), 6)

    def test_default_transport_disables_environment_proxies_auth_and_automatic_redirects(self):
        with patch.dict(os.environ, {'HTTPS_PROXY': 'http://user:secret@127.0.0.1:9',
                                    'HTTP_PROXY': 'http://127.0.0.1:9', 'NETRC': '/private/netrc'}):
            opener = snapshot._make_opener()
        self.assertFalse(any('Auth' in type(handler).__name__ or 'Cookie' in type(handler).__name__
                             for handler in opener.handlers))
        handlers = [handler for handler in opener.handlers if isinstance(handler, snapshot.urllib.request.ProxyHandler)]
        self.assertTrue(all(handler.proxies == {} for handler in handlers))
        self.assertFalse(any(type(handler) is snapshot.urllib.request.HTTPRedirectHandler for handler in opener.handlers))


if __name__ == '__main__':
    unittest.main()
