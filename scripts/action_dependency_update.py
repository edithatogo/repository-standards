"""Inspect exact Actions pin deltas without executing workflow or action code."""

import argparse
import hashlib
import json
import re
from pathlib import Path

import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

MAX_BYTES = 256 * 1024
MAX_EVENTS = 20000
MAX_DEPTH = 40
MAX_USES = 1000
PIN = re.compile(r'([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)@([0-9a-f]{40})')
VERSION_COMMENT = re.compile(r'[ \t]+#[ \t]+(v[0-9]+(?:\.[0-9]+){0,2})[ \t]*')


class ReviewError(ValueError):
    """Fixed diagnostic, never raw YAML."""


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def _map(node):
    if not isinstance(node, MappingNode):
        raise ReviewError('unsupported_mapping')
    result = {}
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.value == '<<' or key.value in result:
            raise ReviewError('ambiguous_mapping')
        result[key.value] = value
    return result


def _validate(node):
    if isinstance(node, MappingNode):
        for value in _map(node).values():
            _validate(value)
    elif isinstance(node, SequenceNode):
        for value in node.value:
            _validate(value)
    elif not isinstance(node, ScalarNode):
        raise ReviewError('unsupported_yaml_node')


def _parse(raw, expected):
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES
            or not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{40}', expected)
            or blob(raw) != expected):
        raise ReviewError('unverified_file_bytes')
    try:
        text = raw.decode('utf-8')
        if '<changed-pin-field>' in text:
            raise ReviewError('reserved_marker')
        depth = 0
        for count, event in enumerate(yaml.parse(text, Loader=yaml.BaseLoader), 1):
            if (count > MAX_EVENTS or getattr(event, 'anchor', None) is not None
                    or getattr(event, 'tag', None) is not None
                    or isinstance(event, yaml.events.AliasEvent)):
                raise ReviewError('unsupported_yaml_or_budget')
            if isinstance(event, yaml.events.DocumentStartEvent) and (event.version or event.tags):
                raise ReviewError('unsupported_yaml_directive')
            if isinstance(event, (yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
                depth += 1
            elif isinstance(event, (yaml.events.MappingEndEvent, yaml.events.SequenceEndEvent)):
                depth -= 1
            if depth > MAX_DEPTH:
                raise ReviewError('yaml_depth_budget')
        root = yaml.compose(text, Loader=yaml.BaseLoader)
        _validate(root)
        return text, _map(root)
    except (UnicodeError, yaml.YAMLError, RecursionError):
        raise ReviewError('invalid_yaml') from None


def _safe_path(value):
    return all(part not in ('', '.', '..') for part in value.split('/'))


def _slots(text, doc):
    result, unsupported = {}, 0

    def use(path, node):
        nonlocal unsupported
        if not isinstance(node, ScalarNode) or len(result) + unsupported >= MAX_USES:
            raise ReviewError('invalid_uses_or_budget')
        value = node.value
        if (re.fullmatch(r'\./[A-Za-z0-9_./-]+', value) and _safe_path(value[2:])):
            return
        match = PIN.fullmatch(value)
        start, end = node.start_mark.index, node.end_mark.index
        if (not match or not _safe_path(match[1]) or node.style is not None
                or node.start_mark.line != node.end_mark.line or text[start:end] != value):
            unsupported += 1
            return
        line_end = text.find('\n', end)
        suffix = text[end:len(text) if line_end < 0 else line_end].removesuffix('\r')
        comment = VERSION_COMMENT.fullmatch(suffix)
        result[path] = (match[1], match[2], (end - 40, end),
                        (end + comment.start(1), end + comment.end(1)) if comment else None)

    def steps(prefix, node):
        if not isinstance(node, SequenceNode):
            raise ReviewError('unsupported_steps')
        for i, step in enumerate(node.value):
            mapping = _map(step)
            if 'uses' in mapping:
                if 'run' in mapping:
                    raise ReviewError('ambiguous_step')
                use((*prefix, i), mapping['uses'])

    if 'jobs' in doc and 'runs' not in doc:
        for job, node in _map(doc['jobs']).items():
            mapping = _map(node)
            if 'uses' in mapping:
                if 'steps' in mapping:
                    raise ReviewError('ambiguous_job')
                use(('jobs', job, 'uses'), mapping['uses'])
            if 'steps' in mapping:
                steps(('jobs', job, 'steps'), mapping['steps'])
    elif 'runs' in doc and 'jobs' not in doc:
        mapping = _map(doc['runs'])
        if (not isinstance(mapping.get('using'), ScalarNode)
                or mapping['using'].value != 'composite' or 'steps' not in mapping):
            raise ReviewError('unsupported_action_kind')
        steps(('runs', 'steps'), mapping['steps'])
    else:
        raise ReviewError('unsupported_document_kind')
    return result, unsupported


def _mask(text, spans):
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + '<changed-pin-field>' + text[end:]
    return text


def inspect(before, after, *, before_blob, after_blob):
    old, a = _parse(before, before_blob)
    new, b = _parse(after, after_blob)
    left, unsupported_a = _slots(old, a)
    right, unsupported_b = _slots(new, b)
    old_spans, new_spans, updates = [], [], 0
    for path in left.keys() & right.keys():
        x, y = left[path], right[path]
        if x[0] == y[0] and x[1] != y[1]:
            updates += 1
            old_spans.append(x[2])
            new_spans.append(y[2])
            if x[3] is not None and y[3] is not None:
                old_spans.append(x[3])
                new_spans.append(y[3])
    changed_elsewhere = _mask(old, old_spans) != _mask(new, new_spans)
    holds = []
    if changed_elsewhere:
        holds.append('non_pin_text_change')
    if unsupported_a or unsupported_b:
        holds.append('unsupported_action_reference')
    if not updates:
        holds.append('no_literal_pin_update')
    return {'schema_version': 1, 'mode': 'plan_only', 'kind': 'actions_pin_delta',
            'before_blob': before_blob, 'after_blob': after_blob,
            'supplied_blob_bytes_match': True, 'pin_updates': updates,
            'unsupported_before': unsupported_a, 'unsupported_after': unsupported_b,
            'pin_only_text_delta': updates > 0 and not changed_elsewhere,
            'holds': sorted(holds), 'disposition': 'hold' if holds else 'inspect_action_delta',
            'source_provenance_verified': False, 'action_provenance_verified': False,
            'compatibility_verified': False, 'automerge_eligible': False, 'write_authorized': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ('before', 'after'):
        parser.add_argument('--' + side, type=Path, required=True)
        parser.add_argument('--' + side + '-blob', required=True)
    args = parser.parse_args()
    try:
        def read(path):
            with path.open('rb') as stream:
                return stream.read(MAX_BYTES + 1)
        print(json.dumps(inspect(read(args.before), read(args.after), before_blob=args.before_blob,
                                 after_blob=args.after_blob), sort_keys=True, indent=2))
        return 0
    except (ReviewError, OSError):
        print(json.dumps({'status': 'held_invalid_input', 'automerge_eligible': False, 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
