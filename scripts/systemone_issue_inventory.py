"""Bounded native issue observation; no model, action, or publication of issue text."""

import hashlib
import json
import re
import time
from collections import Counter
from datetime import datetime
from fractions import Fraction

REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
PREFIX = 'repos/' + REPOSITORY
MAX_ITEMS = 200
PAGE_SIZE = 100
MAX_TITLE_BYTES = 1024
MAX_TARGET_BYTES = 16384
MAX_CANDIDATE_BYTES = 4096
MAX_PROVIDER_BODY_BYTES = 262144
MAX_PROVIDER_TITLE_BYTES = 4096
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_SECONDS = 90
CANDIDATE_KINDS = ('exact_content', 'exact_title', 'lexical_title')
STOP = frozenset(('the', 'and', 'for', 'with', 'from', 'this', 'that', 'into', 'issue', 'update'))
METRICS = ('open_items', 'open_issues', 'open_pull_requests', 'canonical_observed',
           'eligible_target_issues', 'oversize_target_issues', 'eligible_candidate_issues',
           'oversize_candidate_issues', 'issues_with_candidates', 'candidate_links')


class InventoryHold(ValueError):
    """Fixed diagnostics; never provider-controlled text."""


def _require(condition, reason):
    if not condition:
        raise InventoryHold(reason)


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _clock(value):
    _require(type(value) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value),
             'invalid_issue_clock')
    return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')


def _count(repo):
    _require(type(repo) is dict and _id(repo.get('id')) and repo['id'] == REPOSITORY_ID
             and repo.get('full_name') == REPOSITORY and repo.get('private') is False
             and repo.get('archived') is False and repo.get('disabled') is False
             and repo.get('default_branch') == 'main', 'repository_identity')
    count = repo.get('open_issues_count')
    _require(type(count) is int and 0 <= count <= MAX_ITEMS, 'inventory_budget')
    return count


def project_issue(row):
    """Private in-memory projection. No text or row identity is in the public report."""
    _require(type(row) is dict and _id(row.get('id')) and _id(row.get('number'))
             and row.get('state') == 'open'
             and row.get('repository_url') == 'https://api.github.com/' + PREFIX
             and row.get('url') == f"https://api.github.com/{PREFIX}/issues/{row['number']}",
             'issue_identity')
    _require(_clock(row.get('created_at')) <= _clock(row.get('updated_at')), 'issue_clock_order')
    base = {k: row[k] for k in ('id', 'number', 'created_at', 'updated_at')}
    if 'pull_request' in row:
        _require(type(row['pull_request']) is dict, 'invalid_pr_marker')
        return {**base, 'is_pr': True}
    title, body = row.get('title'), row.get('body')
    _require(type(title) is str and bool(title.strip()) and 'body' in row
             and (body is None or type(body) is str), 'issue_content_shape')
    body = '' if body is None else body
    title_bytes, body_bytes = title.encode('utf-8'), body.encode('utf-8')
    _require(len(title_bytes) <= MAX_PROVIDER_TITLE_BYTES and len(body_bytes) <= MAX_PROVIDER_BODY_BYTES,
             'issue_content_budget')
    return {**base, 'is_pr': False, 'title': ' '.join(title.casefold().split()),
            'title_sha256': hashlib.sha256(title_bytes).hexdigest(),
            'body_sha256': hashlib.sha256(body_bytes).hexdigest(), 'body_present': bool(body.strip()),
            'target_size_ok': len(title_bytes) <= MAX_TITLE_BYTES and len(body_bytes) <= MAX_TARGET_BYTES,
            'candidate_size_ok': len(title_bytes) <= MAX_TITLE_BYTES and len(body_bytes) <= MAX_CANDIDATE_BYTES}


def _inventory(get, count):
    rows, ids, numbers = [], set(), set()
    # Include the empty sentinel page when the reported count is a full page.
    for page in range(1, MAX_ITEMS // PAGE_SIZE + 2):
        batch = get(PREFIX + '/issues', {'state': 'open', 'sort': 'created', 'direction': 'asc',
                                         'per_page': PAGE_SIZE, 'page': page})
        expected = min(PAGE_SIZE, count - len(rows))
        _require(type(batch) is list and len(batch) == expected, 'incomplete_inventory')
        for item in batch:
            row = project_issue(item)
            _require(row['id'] not in ids and row['number'] not in numbers, 'duplicate_issue_identity')
            rows.append(row)
            ids.add(row['id'])
            numbers.add(row['number'])
        if len(batch) < PAGE_SIZE:
            _require(len(rows) == count, 'incomplete_inventory')
            return sorted(rows, key=lambda row: row['number'])
    raise InventoryHold('inventory_budget')


def _terms(title):
    return set(re.findall(r'[a-z0-9]{2,}', title)) - STOP


def rank_candidates(rows):
    """Rank at most three size-eligible candidates per target; not duplicate truth."""
    issues = sorted((row for row in rows if not row['is_pr']), key=lambda row: row['number'])
    terms = {row['number']: _terms(row['title']) for row in issues}
    result = {}
    for target in issues:
        if not target['target_size_ok']:
            continue
        number = target['number']
        ranked = []
        for candidate in issues:
            other = candidate['number']
            if number == other or not candidate['candidate_size_ok']:
                continue
            common = terms[number] & terms[other]
            union = terms[number] | terms[other]
            similarity = Fraction(len(common), len(union)) if union else Fraction(0)
            if (target['body_present'] and candidate['body_present']
                    and target['title_sha256'] == candidate['title_sha256']
                    and target['body_sha256'] == candidate['body_sha256']):
                kind = 0
            elif target['title'] == candidate['title']:
                kind = 1
            elif len(common) >= 3 and similarity >= Fraction(1, 2):
                kind = 2
            else:
                continue
            ranked.append((kind, -similarity, other))
        result[number] = [(other, CANDIDATE_KINDS[kind])
                          for kind, _, other in sorted(ranked)[:3]]
    return result


def _report(disposition='hold', **extra):
    return {'schema_version': 1, 'scope': 'native_public_issue_observation', 'repository': REPOSITORY,
            'disposition': disposition, 'inventory_complete': disposition == 'native_observation_complete',
            'atomic_snapshot_verified': False, 'classification_complete': False,
            'model_calls': 0, 'max_model_requests': 0, 'inference_authorized': False,
            'write_authorized': False, 'egress_authorized': False, 'close_authorized': False,
            **dict.fromkeys(METRICS), **extra}


def collect(get, *, canonical):
    """Two agreeing observations bracketed by verified repository count reads.

    The caller supplies an independently trusted read adapter and canonical
    tracker mapping. Agreement is a bounded observation, not an atomic provider
    snapshot, semantic duplicate classification, privacy clearance or authority.
    """
    try:
        _require(type(canonical) is dict and set(canonical) == {'scorecard', 'tooling'}
                 and all(_id(v) for v in canonical.values()) and len(set(canonical.values())) == 2,
                 'canonical_mapping')
        count = _count(get(PREFIX, {}))
        first = _inventory(get, count)
        _require(_count(get(PREFIX, {})) == count, 'inventory_changed')
        second = _inventory(get, count)
        _require(_count(get(PREFIX, {})) == count and first == second, 'inventory_changed')
        issues = [row for row in second if not row['is_pr']]
        numbers = {row['number'] for row in issues}
        links = rank_candidates(second)
        counts = Counter(kind for entries in links.values() for _, kind in entries)
        eligible_targets = sum(row['target_size_ok'] for row in issues)
        eligible_candidates = sum(row['candidate_size_ok'] for row in issues)
        return _report('native_observation_complete', open_items=count, open_issues=len(issues),
                       open_pull_requests=count - len(issues),
                       canonical_observed={key: number in numbers for key, number in canonical.items()},
                       eligible_target_issues=eligible_targets, oversize_target_issues=len(issues)-eligible_targets,
                       eligible_candidate_issues=eligible_candidates,
                       oversize_candidate_issues=len(issues)-eligible_candidates,
                       issues_with_candidates=sum(bool(entries) for entries in links.values()),
                       candidate_links={kind: counts[kind] for kind in CANDIDATE_KINDS})
    except InventoryHold as error:
        return _report(reason=str(error))
    except (ValueError, TypeError, KeyError, OSError, UnicodeError, OverflowError, RecursionError):
        return _report(reason='provider_or_context_unavailable')


def main():
    from duplicate_issue_report import _object_without_duplicates
    from inventory_coverage import gh_read
    from tracker_preflight import CANONICAL

    deadline = time.monotonic() + MAX_SECONDS

    def constant(_):
        raise InventoryHold('invalid_provider_json')

    def get(path, query):
        remaining = deadline - time.monotonic()
        _require(remaining > 0, 'observation_deadline')
        raw = gh_read(path, query, MAX_RESPONSE_BYTES, timeout=min(remaining, 20))
        return json.loads(raw, object_pairs_hook=_object_without_duplicates, parse_constant=constant)

    result = collect(get, canonical=CANONICAL)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result['inventory_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
