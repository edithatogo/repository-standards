"""Pure, read-only validation of untrusted local PR review proposals.

The caller must independently supply head-side hunks for the exact PR identity:
{path: [(first_line, tuple_of_lines_without_LF), ...]}. No Git acquisition,
identity authentication, DLP, materiality decision or publication is performed.
"""
import json
from functools import lru_cache
from pathlib import Path

import fastjsonschema

MAX_RESPONSE_BYTES = 65536


class ReviewError(ValueError):
    """Fixed reason code; never include untrusted response text."""


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReviewError('invalid_review_json')
        result[key] = value
    return result


def _reject_number(_):
    raise ReviewError('invalid_review_json')


@lru_cache(maxsize=1)
def _validator():
    path = Path(__file__).resolve().parents[1] / 'schemas/local-ai-pr-review.schema.json'
    return fastjsonschema.compile(json.loads(path.read_text(encoding='utf-8')))


def validate_review(raw, *, role, head_hunks):
    """Return an anchored proposal, never an approval or a verified defect."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_RESPONSE_BYTES:
        raise ReviewError('invalid_review_size')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique,
                           parse_constant=_reject_number, parse_float=_reject_number)
    except (ValueError, RecursionError):
        raise ReviewError('invalid_review_json') from None
    try:
        _validator()(value)
    except fastjsonschema.JsonSchemaException:
        raise ReviewError('invalid_review_schema') from None
    if type(value['schema_version']) is not int or value['role'] != role:
        raise ReviewError('invalid_review_identity')
    if not isinstance(head_hunks, dict):
        raise ReviewError('invalid_head_context')
    for finding in value['findings']:
        try:
            for field in finding.values():
                if isinstance(field, str):
                    field.encode('utf-8')
        except UnicodeError:
            raise ReviewError('invalid_review_text') from None
        path = finding['path']
        if (any(part in ('', '.', '..') for part in path.split('/'))
                or any(ord(c) < 32 or ord(c) == 127 or c in '\\:' for c in path)):
            raise ReviewError('invalid_review_path')
        start, end = finding['start_line'], finding['end_line']
        if (type(start) is not int or type(end) is not int or start > end
                or finding['expected_text'] == finding['replacement_text']):
            raise ReviewError('invalid_review_range_or_replacement')
        matches = []
        hunks = head_hunks.get(path, ())
        if not isinstance(hunks, (list, tuple)):
            raise ReviewError('invalid_head_context')
        for hunk in hunks:
            if not isinstance(hunk, (list, tuple)) or len(hunk) != 2:
                raise ReviewError('invalid_head_context')
            first, lines = hunk
            if (type(first) is not int or first < 1 or not isinstance(lines, tuple)
                    or any(not isinstance(line, str) or '\n' in line for line in lines)):
                raise ReviewError('invalid_head_context')
            if first <= start <= end < first + len(lines):
                matches.append('\n'.join(lines[start - first:end - first + 1]))
        if len(matches) != 1 or matches[0] != finding['expected_text']:
            raise ReviewError('unverified_review_anchor')
    return value
