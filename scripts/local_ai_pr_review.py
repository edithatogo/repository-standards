"""Pure, read-only validation of untrusted local PR review proposals.

For validate_review the caller must independently supply head-side hunks:
{path: [(first_line, tuple_of_lines_without_LF), ...]}. No Git acquisition,
live identity authentication, DLP or publication is performed. Only the separate
synthetic scorer reconstructs Git objects and compares to a pinned repair.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

import fastjsonschema

from _schema_validation import SchemaError, compile_schema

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
    return compile_schema(json.loads(path.read_text(encoding='utf-8')))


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
    except (fastjsonschema.JsonSchemaException, SchemaError):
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


def _snapshot(snapshot, expected, parent=None):
    """Rebuild a complete tiny regular-file Git tree, never check anything out."""
    from maintenance_delivery import git_tree
    from maintenance_state import oid

    commit, files = snapshot
    if (type(commit) is not bytes or len(commit) > 4096 or oid('commit', commit) != expected
            or type(files) is not dict or not 1 <= len(files) <= 16
            or any(type(blob) is not bytes or len(blob) > 4096 for blob in files.values())):
        raise ReviewError('invalid_fixture_snapshot')
    headers = [f'tree {git_tree([], files)}']
    if parent is not None:
        headers.append(f'parent {parent}')
    ident = 'Fixture <test@example.invalid> 1700000000 +0000'
    headers.extend([f'author {ident}', f'committer {ident}', '', 'fixture', ''])
    if commit != '\n'.join(headers).encode():
        raise ReviewError('invalid_fixture_commit')
    return files


def _substitution(base, head):
    if base.keys() != head.keys():
        raise ReviewError('unsupported_fixture_change')
    path, = [name for name in head if head[name] != base[name]]
    before, after = base[path], head[path]
    if any(not data.endswith(b'\n') or b'\r' in data or b'\0' in data for data in (before, after)):
        raise ReviewError('unsupported_fixture_text')
    old, new = (data.decode('utf-8').split('\n') for data in (before, after))
    line, = [n for n, (a, b) in enumerate(zip(old, new, strict=True), 1) if a != b]
    # Every scored fixture must admit a schema-valid expected_text, even on abstention.
    if not 1 <= len(new[line - 1]) <= 4000:
        raise ReviewError('unsupported_fixture_anchor')
    return path, line, new


def score_fixture(raw, *, base, head, oracle, expected_sha256):
    """Score a saved response to one public synthetic substitution, not a live PR.

    Only raw is model output. The evaluator supplies the independent oracle pin.
    """
    from maintenance_capabilities import digest

    try:
        if (type(oracle) is not dict or digest(oracle) != expected_sha256
                or oracle['role'] not in ('architecture', 'security', 'test_coverage')
                or oracle['coverage_head'] != oracle['head'] or oracle['scan_head'] != oracle['head']):
            raise ReviewError('invalid_fixture_context')
        before = _snapshot(base, oracle['base'])
        after = _snapshot(head, oracle['head'], oracle['base'])
        path, line, lines = _substitution(before, after)
        defect, = oracle['defects']
        if (defect['path'] != path or type(defect['line']) is not int or defect['line'] != line
                or type(defect['known']) is not bool or defect['severity'] not in ('high', 'critical')
                or not re.fullmatch('[0-9a-f]{64}', defect['corrected_sha256'])
                or defect['corrected_sha256'] == digest(after[path])):
            raise ReviewError('invalid_fixture_oracle')
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ReviewError('invalid_review_fixture') from None

    proposal = validate_review(raw, role=oracle['role'], head_hunks={path: [(line, (lines[line - 1],))]})
    novel = suppressed = incorrect = 0
    for finding in proposal['findings']:
        repaired = lines.copy()
        repaired[line - 1] = finding['replacement_text']
        if (finding['severity'] != defect['severity']
                or digest('\n'.join(repaired).encode()) != defect['corrected_sha256']):
            incorrect += 1
        elif defect['known'] or novel:
            suppressed += 1
        else:
            novel = 1
    return dict(scope='synthetic', abstained=proposal['status'] == 'abstain', novel=novel,
                suppressed=suppressed, incorrect=incorrect, missed=int(not (novel or defect['known'])),
                inference_authorized=False, write_authorized=False)
