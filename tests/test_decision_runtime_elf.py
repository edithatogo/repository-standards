import struct
import unittest

from decision_runtime_elf import ElfError, inspect_elf, dependency_inventory


def fixture(*, needed='libc.so.6', runpath='$ORIGIN', version='GLIBC_2.34', machine=62):
    """Synthetic bounded ELF layout; no executable instructions."""
    raw = bytearray(2048)
    base = 0x400000
    strings = bytearray(b'\0')

    def string(value):
        offset = len(strings)
        strings.extend(value.encode('ascii') + b'\0')
        return offset

    library, path, ver, soname = map(string, (needed, runpath, version, 'libfixture.so'))
    interp = b'/lib64/ld-linux-x86-64.so.2\0'
    raw[256:256 + len(interp)] = interp
    ident = b'\x7fELF\x02\x01\x01' + b'\0' * 9
    struct.pack_into('<16sHHIQQQIHHHHHH', raw, 0, ident, 3, machine, 1, 0, 64, 0,
                     0, 64, 56, 3, 0, 0, 0)
    dynamic = [(1, library), (5, base + 1024), (10, len(strings)), (29, path),
               (14, soname), (0x6ffffffe, base + 1536), (0x6fffffff, 1), (0, 0)]
    for i, (tag, value) in enumerate(dynamic):
        struct.pack_into('<qQ', raw, 512 + 16 * i, tag, value)
    for i, (kind, off, size) in enumerate(((1, 0, len(raw)), (2, 512, 16 * len(dynamic)),
                                           (3, 256, len(interp)))):
        struct.pack_into('<IIQQQQQQ', raw, 64 + 56 * i, kind, 4, off, base + off,
                         0, size, size, 1)
    raw[1024:1024 + len(strings)] = strings
    struct.pack_into('<HHIII', raw, 1536, 1, 1, library, 16, 0)
    struct.pack_into('<IHHII', raw, 1552, 0, 0, 2, ver, 0)
    return bytes(raw)


class RuntimeElfTests(unittest.TestCase):
    def test_dynamic_needed_interpreter_and_symbol_version(self):
        result = inspect_elf(fixture())
        self.assertEqual(result['needed'], ['libc.so.6'])
        self.assertEqual(result['interpreter'], '/lib64/ld-linux-x86-64.so.2')
        self.assertEqual(result['soname'], 'libfixture.so')
        self.assertEqual(result['runpath'], ['$ORIGIN'])
        self.assertEqual(result['version_needs'], {'libc.so.6': ['GLIBC_2.34']})
        self.assertFalse(result['non_origin_search_path'])

    def test_invalid_elf_mapping_and_version_chain_are_rejected(self):
        for offset, fmt, value in ((32, '<Q', 4096), (512 + 16 + 8, '<Q', 0xdeadbeef),
                                   (1536 + 8, '<I', 4096), (1552 + 12, '<I', 16),
                                   (512 + 7 * 16, '<q', 1)):
            raw = bytearray(fixture())
            struct.pack_into(fmt, raw, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ElfError):
                inspect_elf(bytes(raw))
        for raw in (fixture(machine=183), fixture(needed='../libevil.so'), b'\x7fELF'):
            with self.assertRaises(ElfError):
                inspect_elf(raw)

    def test_non_origin_search_path_is_held_without_emitting_it(self):
        result = inspect_elf(fixture(runpath='/unreviewed/location:$ORIGIN'))
        self.assertTrue(result['non_origin_search_path'])
        self.assertEqual(result['runpath'], ['$ORIGIN'])
        self.assertNotIn('/unreviewed/location', repr(result))

    def test_inventory_distinguishes_bundled_candidates_and_external_requirements(self):
        server = 'bundle/llama-server'
        lib = 'bundle/libfixture.so.0'
        entries = {server: {'type': 'regular'}, lib: {'type': 'regular'},
                   'bundle/libfixture.so': {'type': 'symlink', 'target': lib}}
        records = {server: inspect_elf(fixture(needed='libfixture.so', version='FIXTURE_1.0')),
                   lib: inspect_elf(fixture())}
        report = dependency_inventory(entries, records, server)
        self.assertEqual(report['elf_files'], 2)
        self.assertEqual(report['elf_records'][server]['bundled_name_candidates'],
                         {'libfixture.so': lib})
        self.assertEqual(report['external_libraries'], ['libc.so.6'])
        self.assertEqual(report['external_version_requirements'], {'libc.so.6': ['GLIBC_2.34']})
        self.assertFalse(report['dependency_closure_verified'])
        self.assertFalse(report['runtime_qualified'])
        self.assertFalse(report['inference_authorized'])

    def test_same_name_non_elf_cannot_satisfy_candidate(self):
        server = 'bundle/llama-server'
        entries = {server: {'type': 'regular'}, 'bundle/libfixture.so': {'type': 'regular'}}
        report = dependency_inventory(entries, {server: inspect_elf(fixture(needed='libfixture.so'))}, server)
        self.assertEqual(report['external_libraries'], ['libfixture.so'])
        self.assertEqual(report['elf_records'][server]['bundled_name_candidates'], {})


if __name__ == '__main__':
    unittest.main()
