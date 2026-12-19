import gzip
import hashlib
import io
import tarfile
import unittest
from unittest.mock import patch

from decision_asset_preflight import ARCHIVE, DOWNLOAD_URL
import decision_runtime_archive as runtime


def elf(machine=62):
    # Minimal synthetic ELF identification/header, never executable.
    raw = bytearray(64)
    raw[:6] = b'\x7fELF\x02\x01'
    raw[18:20] = machine.to_bytes(2, 'little')
    return bytes(raw)


def archive(extra=(), server=None, library=None):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as tar:
        def add(name, kind, data=b'', target=''):
            entry = tarfile.TarInfo(name)
            entry.type = kind
            entry.mode = 0o755
            entry.linkname = target
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data) if data else None)
        add('bundle', tarfile.DIRTYPE)
        add('bundle/llama-server', tarfile.REGTYPE, elf() if server is None else server)
        add('bundle/libllama.so.0', tarfile.REGTYPE, elf() if library is None else library)
        add('bundle/libllama.so', tarfile.SYMTYPE, target='libllama.so.0')
        for row in extra:
            add(*row)
    return gzip.compress(stream.getvalue(), mtime=0)


class DecisionRuntimeArchiveTests(unittest.TestCase):
    def verify(self, raw):
        with patch.object(runtime, 'ARCHIVE_BYTES', len(raw)), patch.object(
                runtime, 'load_pins', return_value={ARCHIVE: hashlib.sha256(raw).hexdigest()}):
            return runtime.verify_archive(raw)

    def test_pinned_archive_inventory_and_no_execution(self):
        result = self.verify(archive())
        self.assertTrue(result['archive_bytes_verified'])
        self.assertTrue(result['archive_inventory_verified'])
        self.assertEqual(result['regular_files'], 2)
        self.assertEqual(result['symlinks'], 1)
        self.assertEqual(result['server_member'], 'bundle/llama-server')
        self.assertEqual(result['server_sha256'], hashlib.sha256(elf()).hexdigest())
        for flag in ('archive_extracted', 'runtime_executed', 'runtime_qualified',
                     'inference_authorized', 'admission_authorized', 'promotion_authorized',
                     'write_authorized'):
            self.assertIs(result[flag], False)

    def test_archive_dependency_inventory_uses_verified_bytes(self):
        from test_decision_runtime_elf import fixture

        raw = archive(server=fixture(needed='libllama.so', version='FIXTURE_1.0'),
                      library=fixture())
        with patch.object(runtime, 'ARCHIVE_BYTES', len(raw)), patch.object(
                runtime, 'load_pins', return_value={ARCHIVE: hashlib.sha256(raw).hexdigest()}):
            result = runtime.verify_archive(raw, with_dependencies=True)
            deps = result['dependency_inventory']
            self.assertTrue(deps['declared_dependency_inventory_verified'])
            self.assertEqual(deps['elf_files'], 2)
            self.assertEqual(deps['elf_records']['bundle/llama-server']['bundled_name_candidates'],
                             {'libllama.so': 'bundle/libllama.so.0'})
            self.assertFalse(deps['dependency_closure_verified'])
            self.assertFalse(result['runtime_executed'])

        raw = archive()  # deliberately incomplete ELF program headers
        with patch.object(runtime, 'ARCHIVE_BYTES', len(raw)), patch.object(
                runtime, 'load_pins', return_value={ARCHIVE: hashlib.sha256(raw).hexdigest()}):
            with self.assertRaisesRegex(runtime.ArchiveError, 'elf_dependency_inventory_unverified'):
                runtime.verify_archive(raw, with_dependencies=True)

    def test_wrong_size_or_digest_rejected_before_parsing(self):
        raw = archive()
        with patch.object(runtime, 'ARCHIVE_BYTES', len(raw)), patch.object(
                runtime, 'load_pins', return_value={ARCHIVE: '0' * 64}):
            with self.assertRaises(runtime.ArchiveError):
                runtime.verify_archive(raw)
        with patch.object(runtime, 'ARCHIVE_BYTES', len(raw) + 1):
            with self.assertRaises(runtime.ArchiveError):
                runtime.verify_archive(raw)

    def test_unsafe_members_refused(self):
        for row in (('../outside', tarfile.REGTYPE, b'x', ''),
                    ('/absolute', tarfile.REGTYPE, b'x', ''),
                    ('bundle/LLAMA-SERVER', tarfile.REGTYPE, b'x', ''),
                    ('bundle/llama-server/child', tarfile.REGTYPE, b'x', ''),
                    ('bundle/escape', tarfile.SYMTYPE, b'', '../outside'),
                    ('bundle/dangling', tarfile.SYMTYPE, b'', 'missing'),
                    ('bundle/cycle', tarfile.SYMTYPE, b'', 'cycle'),
                    ('bundle/hard', tarfile.LNKTYPE, b'', 'bundle/llama-server'),
                    ('bundle/fifo', tarfile.FIFOTYPE, b'', '')):
            with self.subTest(name=row[0]), self.assertRaises(runtime.ArchiveError):
                self.verify(archive([row]))

    def test_invalid_gzip_budget_and_server_architecture(self):
        with self.assertRaises(runtime.ArchiveError):
            self.verify(b'not gzip')
        with patch.object(runtime, 'MAX_INFLATED', 512):
            with self.assertRaises(runtime.ArchiveError):
                self.verify(archive())
        with self.assertRaises(runtime.ArchiveError):
            self.verify(archive(server=elf(machine=183)))

    def test_download_url_policy(self):
        runtime.validate_url(DOWNLOAD_URL, initial=True)
        runtime.validate_url('https://release-assets.githubusercontent.com/path?x=y', initial=False)
        for url in ('http://release-assets.githubusercontent.com/path',
                    'https://user@release-assets.githubusercontent.com/path',
                    'https://release-assets.githubusercontent.com:444/path',
                    'https://release-assets.githubusercontent.com.evil.invalid/path',
                    'https://example.invalid/path',
                    'https://github.com/other/path'):
            with self.subTest(url=url), self.assertRaises(runtime.ArchiveError):
                runtime.validate_url(url, initial=False)
        with self.assertRaises(runtime.ArchiveError):
            runtime.validate_url('https://release-assets.githubusercontent.com/path', initial=True)

    def test_read_bounded_bytes_and_close_on_all_paths(self):
        class Response(io.BytesIO):
            def read1(self, size):
                return self.read(size)

        good = Response(b'abc')
        self.assertEqual(runtime.read_exact(good, 3, lambda: 1), b'abc')
        self.assertTrue(good.closed)
        for payload in (b'ab', b'abcd'):
            bad = Response(payload)
            with self.assertRaises(runtime.ArchiveError):
                runtime.read_exact(bad, 3, lambda: 1)
            self.assertTrue(bad.closed)
        timed = Response(b'abc')
        with self.assertRaises(runtime.ArchiveError):
            runtime.read_exact(timed, 3, lambda: 0)
        self.assertTrue(timed.closed)


if __name__ == '__main__':
    unittest.main()
