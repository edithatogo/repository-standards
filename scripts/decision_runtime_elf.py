"""Static ELF64 x86-64 dependency inventory; no loader or code execution."""

import re
import struct

MAX_ELF_BYTES = 256 * 1024 * 1024
MAX_PROGRAM_HEADERS = 256
MAX_DYNAMIC_ENTRIES = 4096
MAX_STRINGS = 16 * 1024 * 1024
MAX_VERSIONS = 4096
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._+\-]{0,254}')
ORIGIN = re.compile(r'\$(?:ORIGIN|\{ORIGIN\})(?:/[A-Za-z0-9._+\-]+)*')


class ElfError(ValueError):
    """Fixed diagnostic; never reflect arbitrary ELF string contents."""


def _need(condition):
    if not condition:
        raise ElfError('elf_dependency_inventory_unverified')


def _unpack(fmt, data, offset):
    size = struct.calcsize(fmt)
    _need(type(offset) is int and 0 <= offset <= len(data) - size)
    return struct.unpack_from(fmt, data, offset)


def inspect_elf(raw):
    """Inspect file-backed program headers, dynamic entries and version needs.

    Does not resolve an ELF loader search path, symbol, plugin or ABI.
    """
    _need(type(raw) is bytes and 64 <= len(raw) <= MAX_ELF_BYTES)
    ident, kind, machine, version, _, phoff, _, _, ehsize, phsize, phnum, _, _, _ = _unpack(
        '<16sHHIQQQIHHHHHH', raw, 0)
    _need(ident[:7] == b'\x7fELF\x02\x01\x01' and kind in (2, 3) and machine == 62
          and version == 1 and ehsize == 64 and phsize == 56
          and 1 <= phnum <= MAX_PROGRAM_HEADERS and 64 <= phoff <= len(raw) - phsize * phnum)
    loads, dynamic, interpreters = [], [], []
    for i in range(phnum):
        ptype, _, offset, address, _, filesz, memsz, _ = _unpack('<IIQQQQQQ', raw, phoff + i * phsize)
        _need(offset <= len(raw) and filesz <= len(raw) - offset)
        if ptype == 1:
            _need(filesz <= memsz)
            loads.append((address, offset, filesz))
        elif ptype == 2:
            dynamic.append((address, offset, filesz))
        elif ptype == 3:
            interpreters.append((offset, filesz))
    _need(loads and len(dynamic) <= 1 and len(interpreters) <= 1)

    def map_file(address, count):
        _need(type(count) is int and count > 0)
        matches = {offset + address - base for base, offset, size in loads
                   if base <= address and address - base <= size - count}
        _need(len(matches) == 1)
        return matches.pop()

    interpreter = None
    if interpreters:
        off, size = interpreters[0]
        _need(0 < size <= 256)
        value = raw[off:off + size]
        _need(value in (b'/lib64/ld-linux-x86-64.so.2\0',
                        b'/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2\0'))
        interpreter = value[:-1].decode('ascii')
    result = {'interpreter': interpreter, 'dynamic': bool(dynamic), 'needed': [],
              'soname': None, 'runpath': [], 'rpath': [], 'non_origin_search_path': False,
              'version_needs': {}}
    if not dynamic:
        _need(interpreter is None)
        return result

    address, offset, size = dynamic[0]
    _need(16 <= size <= 16 * MAX_DYNAMIC_ENTRIES and size % 16 == 0
          and map_file(address, size) == offset)
    single = {5, 10, 14, 15, 29, 0x6ffffffe, 0x6fffffff}
    values, needed = {}, []
    for i in range(size // 16):
        tag, value = _unpack('<qQ', raw, offset + i * 16)
        if tag == 0:
            break
        if tag == 1:
            needed.append(value)
        elif tag in single:
            _need(tag not in values)
            values[tag] = value
    else:
        raise ElfError('elf_dependency_inventory_unverified')
    _need({5, 10} <= values.keys() and 0 < values[10] <= MAX_STRINGS)
    start = map_file(values[5], values[10])
    strings = raw[start:start + values[10]]

    def text(index, *, name=True):
        _need(0 <= index < len(strings))
        stop = strings.find(b'\0', index, min(len(strings), index + 1025))
        _need(stop >= index)
        try:
            value = strings[index:stop].decode('ascii')
        except UnicodeError:
            raise ElfError('elf_dependency_inventory_unverified') from None
        _need(NAME.fullmatch(value) if name else all(32 < ord(c) < 127 for c in value))
        return value

    libraries = [text(index) for index in needed]
    _need(len(set(libraries)) == len(libraries) <= 256)
    result['needed'] = sorted(libraries)
    if 14 in values:
        result['soname'] = text(values[14])
    for tag, key in ((15, 'rpath'), (29, 'runpath')):
        if tag in values:
            paths = text(values[tag], name=False).split(':')
            _need(len(paths) <= 64)
            for path in paths:
                if ORIGIN.fullmatch(path) and not any(part in ('.', '..') for part in path.split('/')[1:]):
                    result[key].append(path)
                else:
                    # No raw absolute/build path or cwd-based search entry in receipts.
                    result['non_origin_search_path'] = True
    verneed, vernum = 0x6ffffffe, 0x6fffffff
    _need((verneed in values) == (vernum in values))
    if verneed in values:
        count = values[vernum]
        _need(1 <= count <= 256)
        current, total = values[verneed], 0
        requirements = {}
        for i in range(count):
            revision, naux, nameoff, auxoff, nextoff = _unpack('<HHIII', raw, map_file(current, 16))
            _need(revision == 1 and 1 <= naux <= MAX_VERSIONS - total and auxoff >= 16)
            library = text(nameoff)
            _need(library in libraries and library not in requirements)
            aux = current + auxoff
            versions = []
            for j in range(naux):
                _, _, _, versionoff, step = _unpack('<IHHII', raw, map_file(aux, 16))
                versions.append(text(versionoff))
                _need(step >= 16 if j + 1 < naux else step == 0)
                aux += step
            _need(len(set(versions)) == len(versions))
            requirements[library] = sorted(versions)
            total += naux
            _need(nextoff >= 16 if i + 1 < count else nextoff == 0)
            if nextoff:
                _need(current + nextoff >= aux + 16)
            current += nextoff
        result['version_needs'] = requirements
    return result


def dependency_inventory(entries, records, server):
    """Same-directory ELF names only: candidates, not loader resolution.

    Archive path/link validation must already have succeeded. External
    versions are requirements for later inspection of the pinned base image.
    """
    _need(type(records) is dict and 0 < len(records) <= 512 and server in records
          and all(name in entries and entries[name]['type'] == 'regular' for name in records))
    report, external = {}, set()
    versions = {}
    for name, record in records.items():
        parent = name.rpartition('/')[0]
        candidates = {}
        for library in record['needed']:
            target = f'{parent}/{library}' if parent else library
            visited = set()
            while target in entries and entries[target]['type'] == 'symlink':
                _need(target not in visited and len(visited) < 512)
                visited.add(target)
                target = entries[target]['target']
            if target in records:
                candidates[library] = target
            else:
                external.add(library)
                versions.setdefault(library, set()).update(record['version_needs'].get(library, ()))
        report[name] = dict(record, bundled_name_candidates=candidates)
    return {'elf_files': len(records), 'elf_records': report, 'external_libraries': sorted(external),
            'external_version_requirements': {key: sorted(values) for key, values in versions.items()},
            'declared_dependency_inventory_verified': True, 'dependency_closure_verified': False,
            'runtime_qualified': False, 'inference_authorized': False}
