"""Bounded three-way proposals; no filesystem, Git writes or model execution.

Use native Git first. This fallback combines independently changed JSON object
keys only. Even a deterministic candidate needs an independent behavioral oracle:
keys can have relationships the JSON structure cannot express. Model envelopes
are untrusted data, never evidence of correctness or permission to execute.
"""

import hashlib
import json
import re
from dataclasses import dataclass


MAX_BYTES = 128 * 1024
MAX_PATHS = 64
MAX_DEPTH = 32
MAX_NODES = 16384
INPUTS = ('ancestor', 'head', 'base')
_MISSING = object()
_PROTECTED_DIRS = frozenset({
    'security', 'privacy', 'tests', 'test', 'testdata', 'fixtures', 'evidence',
    'schema', 'schemas', 'contract', 'contracts', 'policy', 'policies',
    'conductor', 'tooling', 'profiles', 'registry',
    'managed-files',
})
_PROTECTED_NAMES = frozenset({
    'agents.md', 'claude.md', 'gemini.md', 'codeowners', 'security.md',
    'pyproject.toml', 'package.json', 'cargo.toml', 'go.mod', 'go.sum',
    'requirements.txt', 'requirements.in', 'setup.py', 'setup.cfg',
    'tox.ini', 'pytest.ini', 'makefile', 'dockerfile', 'jenkinsfile',
})
_MARKER = re.compile(r'(?m)^(?:<{7,}|={7,}|>{7,}|\|{7,})(?:\s|$)')


class RepairRefusal(ValueError):
    """Fixed reason codes, with no input contents in the error message."""


@dataclass(frozen=True)
class _Number:
    # Retain the original decimal token; binary floats can silently erase
    # differences between revisions or round integers during serialization.
    text: str


def _result(*, candidate=None, method=None, reason=None):
    return {'schema_version': 1, 'disposition': 'candidate' if candidate else 'hold',
            'method': method, 'reason': reason, 'candidate': candidate,
            'requires_independent_verification': True,
            'write_authorized': False, 'merge_authorized': False}


def _path(value):
    if (type(value) is not str or not 1 <= len(value) <= 512
            or any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', part)
                   or part in ('.', '..') or part.startswith('-') or part.endswith('.')
                   or re.fullmatch(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])',
                                   part.split('.')[0], re.IGNORECASE)
                   for part in value.split('/'))):
        raise RepairRefusal('invalid_path')
    return value


def _protected(path):
    parts = path.casefold().split('/')
    name = parts[-1]
    return (any(part.startswith('.') or part in _PROTECTED_DIRS for part in parts)
            or name in _PROTECTED_NAMES
            or re.search(r'(?:^|[._-])(?:lock|schema|contract|policy|evidence|test|spec)(?:[._-]|$)', name) is not None
            or name.startswith(('test_', 'requirements-')))


def _allowed(path, allowed_paths):
    _path(path)
    if type(allowed_paths) not in (list, tuple) or not 1 <= len(allowed_paths) <= MAX_PATHS:
        raise RepairRefusal('invalid_allowlist')
    entries = [_path(item) for item in allowed_paths]
    folded = [item.casefold() for item in entries]
    if len(set(folded)) != len(folded):
        raise RepairRefusal('path_collision')
    for a in folded:
        if any(b.startswith(a + '/') for b in folded if b != a):
            raise RepairRefusal('path_collision')
    if path not in entries:
        raise RepairRefusal('path_not_allowed')
    if _protected(path):
        raise RepairRefusal('protected_path')


def _text(raw):
    if raw is None:
        return None
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise RepairRefusal('content_budget')
    try:
        value = raw.decode('utf-8')
    except UnicodeError:
        raise RepairRefusal('invalid_encoding') from None
    if any(ord(char) < 32 and char not in '\t\r\n' or ord(char) == 127 for char in value):
        raise RepairRefusal('binary_content')
    if _MARKER.search(value):
        raise RepairRefusal('conflict_markers')
    return value


def _json(text):
    # Bound nesting before invoking the decoder or any recursive operation.
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in '[{':
            depth += 1
            if depth > MAX_DEPTH:
                raise RepairRefusal('json_depth')
        elif char in ']}':
            depth -= 1

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RepairRefusal('duplicate_json_key')
            result[key] = value
        return result

    def number(token):
        if len(token) > 128:
            raise RepairRefusal('json_number_budget')
        return _Number(token)

    def constant(_):
        raise RepairRefusal('nonfinite_json')

    try:
        value = json.loads(text, object_pairs_hook=unique, parse_int=number,
                           parse_float=number, parse_constant=constant)
    except (json.JSONDecodeError, RecursionError):
        raise RepairRefusal('invalid_json') from None
    count, pending = 0, [value]
    while pending:
        current = pending.pop()
        count += 1
        if count > MAX_NODES:
            raise RepairRefusal('json_node_budget')
        if type(current) is dict:
            pending.extend(current.keys())
            pending.extend(current.values())
        elif type(current) is list:
            pending.extend(current)
        elif type(current) is str and any(0xD800 <= ord(c) <= 0xDFFF for c in current):
            raise RepairRefusal('invalid_unicode')
    return value


def _prepare(*, path, ancestor, head, base, allowed_paths, modes):
    _allowed(path, allowed_paths)
    if (type(modes) not in (list, tuple) or len(modes) != 3
            or any(type(mode) is not str or mode != '100644' for mode in modes)):
        raise RepairRefusal('unsupported_mode')
    source = dict(zip(INPUTS, (ancestor, head, base)))
    texts = {key: _text(raw) for key, raw in source.items()}
    if all(raw is None for raw in source.values()):
        raise RepairRefusal('empty_input')
    # A model cannot override a file-level deletion/modification hold.
    if ancestor is not None and ((head is None and base not in (None, ancestor))
                                 or (base is None and head not in (None, ancestor))):
        raise RepairRefusal('file_delete_modify')
    parsed = {key: _json(text) if path.casefold().endswith('.json') and text is not None else None
              for key, text in texts.items()}
    return source, texts, parsed


def _hash(raw):
    return hashlib.sha256(raw).hexdigest() if raw is not None else None


def _envelope(path, source, content):
    return {'path': path, 'input_sha256': {key: _hash(source[key]) for key in INPUTS},
            'content': content, 'content_sha256': _hash(content.encode('utf-8') if content is not None else None)}


def _merge(ancestor, head, base):
    if head == base:
        return head
    if head == ancestor:
        return base
    if base == ancestor:
        return head
    if all(type(value) is dict for value in (ancestor, head, base)):
        merged = {}
        for key in sorted(ancestor.keys() | head.keys() | base.keys()):
            value = _merge(ancestor.get(key, _MISSING), head.get(key, _MISSING),
                           base.get(key, _MISSING))
            if value is not _MISSING:
                merged[key] = value
        return merged
    if head is _MISSING or base is _MISSING:
        raise RepairRefusal('json_delete_modify')
    if any(type(value) is list for value in (ancestor, head, base)):
        raise RepairRefusal('json_array_conflict')
    raise RepairRefusal('json_value_conflict')


def _encode(value):
    if isinstance(value, _Number):
        return value.text
    if type(value) is dict:
        return '{' + ','.join(json.dumps(key, ensure_ascii=True) + ':' + _encode(value[key])
                              for key in sorted(value)) + '}'
    if type(value) is list:
        return '[' + ','.join(_encode(item) for item in value) + ']'
    return json.dumps(value, ensure_ascii=True, allow_nan=False)


def propose_repair(*, path, ancestor, head, base, allowed_paths,
                   modes=('100644', '100644', '100644')):
    """Return an advisory proposal bound to exact input bytes, or a fixed hold.

    ``base`` is the target branch tip, not the common ``ancestor``. ``None``
    represents absence of a file. The trusted caller must acquire exact Git
    objects and supply their modes; the default is for ordinary text fixtures.
    JSON arrays are atomic. Unknown formats and conflicting leaves abstain.
    No candidate is permission to mutate a repository or execute its contents.
    """
    try:
        source, texts, parsed = _prepare(path=path, ancestor=ancestor, head=head, base=base,
                                         allowed_paths=allowed_paths, modes=modes)
        if head == base:
            content, method = texts['head'], 'identical'
        elif head == ancestor:
            content, method = texts['base'], 'base_only'
        elif base == ancestor:
            content, method = texts['head'], 'head_only'
        else:
            if ancestor is None:
                raise RepairRefusal('file_add_add')
            if not path.casefold().endswith('.json'):
                raise RepairRefusal('semantic_conflict')
            if not all(type(value) is dict for value in parsed.values()):
                raise RepairRefusal('unsupported_json_root')
            merged = _merge(parsed['ancestor'], parsed['head'], parsed['base'])
            content, method = _encode(merged) + '\n', 'json_independent_keys'
            _text(content.encode('utf-8'))
        return _result(candidate=_envelope(path, source, content), method=method)
    except RepairRefusal as error:
        return _result(reason=str(error))


def validate_candidate(candidate, *, path, ancestor, head, base, allowed_paths,
                       modes=('100644', '100644', '100644')):
    """Validate an untrusted decoded proposal envelope, never its correctness.

    The caller independently supplies the original inputs and allowlist. Digest
    equality establishes byte binding only. A plausible but harmful candidate
    may pass this boundary and must fail an independent behavioral/security
    verifier. No model-supplied claims, commands or additional files are accepted.
    """
    try:
        source, _, _ = _prepare(path=path, ancestor=ancestor, head=head, base=base,
                                allowed_paths=allowed_paths, modes=modes)
        if (type(candidate) is not dict
                or set(candidate) != {'path', 'input_sha256', 'content', 'content_sha256'}):
            raise RepairRefusal('invalid_candidate_shape')
        if (candidate['path'] != path or type(candidate['input_sha256']) is not dict
                or candidate['input_sha256'] != {key: _hash(source[key]) for key in INPUTS}):
            raise RepairRefusal('input_binding_mismatch')
        content = candidate['content']
        if content is not None and type(content) is not str:
            raise RepairRefusal('invalid_candidate_content')
        if content is not None and len(content) > MAX_BYTES:
            raise RepairRefusal('content_budget')
        try:
            raw = content.encode('utf-8') if content is not None else None
        except UnicodeError:
            raise RepairRefusal('invalid_encoding') from None
        _text(raw)
        if candidate['content_sha256'] != _hash(raw):
            raise RepairRefusal('content_binding_mismatch')
        if content is not None and path.casefold().endswith('.json'):
            _json(content)
        return _result(candidate=_envelope(path, source, content), method='untrusted_proposal')
    except RepairRefusal as error:
        return _result(reason=str(error))
