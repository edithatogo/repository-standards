#!/usr/bin/env python3
"""Public Hugging Face catalogue observations; never model downloads or inference."""

import argparse
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime


LIMIT = 8
MAX_BYTES = 512 * 1024
SORTS = ('createdAt', 'downloads')
FIELDS = ('sha', 'private', 'gated', 'disabled', 'tags', 'createdAt',
          'lastModified', 'pipeline_tag', 'safetensors')
PERMISSIVE_HINTS = ('apache-2.0', 'mit', 'bsd-2-clause', 'bsd-3-clause')
FORMATS = ('onnx', 'gguf', 'safetensors')
NLI_ID = 'cross-encoder/nli-MiniLM2-L6-H768'
NLI_PIN = 'c847a3c0e1cad93a5343183ef183f3044e3fc7c2'
# Search terms are discovery heuristics, not capability labels. Baselines are
# comparators, not claims that every downstream implementation is deployed.
ROLES = {
    'embedding': ('embedding', ('Qwen/Qwen3-Embedding-0.6B', 'jinaai/jina-embeddings-v5-text-small'),
                  'lexical retrieval', 'Recall@k and nDCG on frozen repository context queries'),
    'reranking': ('reranker', ('Qwen/Qwen3-Reranker-0.6B', 'BAAI/bge-reranker-v2-m3',
                              'jinaai/jina-reranker-v3.5'),
                  'lexical ordering', 'paired ranking relevance and required-context recall'),
    'nli': ('nli', (NLI_ID, 'tasksource/ModernBERT-base-nli'),
            'exact text and typed requirement comparison', 'held-out negation, scope and preservation labels'),
    'decision_routing': ('function-calling', ('LiquidAI/LFM2.5-1.2B-Instruct', 'Qwen/Qwen3.5-2B'),
                         'typed policy rules', 'independent routing labels, abstention and invalid schema refusal'),
    'ci_diagnosis': ('log-classification', ('tasksource/ModernBERT-base-nli', 'LiquidAI/LFM2.5-1.2B-Instruct'),
                     'deterministic CI failure rules', 'held-out failure classes, false retry and missed repair'),
    'code_repair': ('coder', ('Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF', 'Qwen/Qwen3.5-4B'),
                    'native Git and scripted repair', 'synthetic conflict tests and independent semantic preservation'),
    'reasoning_verification': ('thinking', ('LiquidAI/LFM2.5-1.2B-Thinking-GGUF', 'Qwen/Qwen3.5-4B'),
                               'independent deterministic oracle', 'counterexamples, missed violations and false acceptances'),
    'privacy_detection': ('gliner', ('urchade/gliner_multi-v2.1',),
                          'Presidio pattern and checksum recognizers', 'synthetic PII spans, false negatives and false positives'),
    'security_review': ('guard', ('Qwen/Qwen3Guard-Stream-0.6B', 'Qwen/Qwen3.5-4B'),
                        'security scanners and policy rules', 'adversarial unsafe changes and injection counterexamples'),
    'visual_validation': ('vision-language', ('Qwen/Qwen3.5-2B',),
                           'deterministic layout and rendering checks', 'optional synthetic rendering defect labels'),
}
SEARCHES = {row[0] for row in ROLES.values()}
SEEDS = {seed for row in ROLES.values() for seed in row[1]}


class CatalogError(ValueError):
    """Fixed reason, never provider text."""


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _timestamp(value):
    if not _matches(value, r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z'):
        return None
    try:
        return datetime.fromisoformat(value).isoformat(timespec='microseconds').replace('+00:00', 'Z')
    except ValueError:
        return None


def request_url(kind, value):
    query = [('expand', field) for field in FIELDS]
    base = 'https://huggingface.co/api/models'
    if kind == 'seed' and isinstance(value, str) and value in SEEDS:
        base += '/' + value
    elif (kind == 'search' and isinstance(value, tuple) and len(value) == 2
          and value[0] in SEARCHES and value[1] in SORTS):
        query += [('search', value[0]), ('sort', value[1]), ('direction', '-1'),
                  ('limit', str(LIMIT)), ('gated', 'false')]
    else:
        raise CatalogError('invalid_catalog_request')
    return base + '?' + urllib.parse.urlencode(query)


def normalize(row):
    if not isinstance(row, dict):
        raise CatalogError('invalid_model_metadata')
    model, sha = row.get('id'), row.get('sha')
    if (not _matches(model, r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}')
            or not _matches(sha, r'[0-9a-f]{40}')
            or any(row.get(k) is not False for k in ('private', 'gated', 'disabled'))):
        raise CatalogError('unverified_public_identity')
    tags = row.get('tags')
    if not isinstance(tags, list) or len(tags) > 512 or not all(isinstance(t, str) for t in tags):
        raise CatalogError('invalid_model_tags')
    licenses = sorted({t[8:] for t in tags if _matches(t, r'license:[a-z0-9.-]{1,60}')})
    formats = sorted(f for f in FORMATS if f in tags)
    sizes = row.get('safetensors')
    count = sizes.get('total') if isinstance(sizes, dict) else None
    count = count if type(count) is int and 0 < count < 10**15 else None
    task = row.get('pipeline_tag')
    holds = []
    if len(licenses) != 1 or licenses[0] not in PERMISSIVE_HINTS:
        holds.append('license_review')
    if 'custom_code' in tags:
        holds.append('custom_code_review')
    if not formats:
        holds.append('format_unobserved')
    if count is None:
        holds.append('size_unobserved')
    elif count > 8_000_000_000:
        holds.append('outside_initial_cpu_parameter_budget')
    return {'model_id': model, 'revision': sha, 'license_tags': licenses, 'formats': formats,
            'parameter_count_hint': count, 'pipeline_tag': task if _matches(task, r'[a-z0-9-]{1,60}') else None,
            'created_at': _timestamp(row.get('createdAt')), 'modified_at': _timestamp(row.get('lastModified')),
            'holds': holds, 'admission': 'held' if holds else 'requires_review'}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CatalogError('provider_redirect_refused')


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CatalogError('duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise CatalogError('invalid_json')


def read_catalog(kind, value):
    """No credentials, proxies, redirects, arbitrary URLs, card text or weights."""
    url = request_url(kind, value)
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        with opener.open(urllib.request.Request(url, headers={'Accept': 'application/json'}), timeout=10) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise CatalogError('provider_response_budget')
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except CatalogError:
        raise
    except (OSError, urllib.error.URLError, ValueError, RecursionError):
        raise CatalogError('provider_unavailable') from None


def _acquire(get, kind, value):
    result = get(kind, value)
    if kind == 'seed':
        row = normalize(result)
        if row['model_id'] != value:
            raise CatalogError('seed_identity_mismatch')
        return [row]
    if not isinstance(result, list) or len(result) > LIMIT:
        raise CatalogError('invalid_catalog_page')
    rows = [normalize(row) for row in result]
    if len({r['model_id'] for r in rows}) != len(rows):
        raise CatalogError('duplicate_catalog_identity')
    return rows


def catalog(get, *, revision, observed_at):
    """One bounded observation, not an exhaustive search or measured ranking."""
    if not _matches(revision, r'[0-9a-f]{40}') or not _timestamp(observed_at):
        raise CatalogError('invalid_report_context')
    observations = {}
    for kind, values in (('seed', sorted(SEEDS)),
                         ('search', sorted((q, s) for q in SEARCHES for s in SORTS))):
        for value in values:
            try:
                observations[kind, value] = _acquire(get, kind, value), 'observed'
            except CatalogError as error:
                observations[kind, value] = [], str(error) if str(error) in (
                    'provider_unavailable', 'provider_redirect_refused', 'provider_response_budget',
                    'duplicate_json_key', 'invalid_json', 'seed_identity_mismatch', 'invalid_catalog_page',
                    'duplicate_catalog_identity', 'invalid_model_metadata', 'unverified_public_identity',
                    'invalid_model_tags') else 'observation_failed'
    roles = {}
    for role, (query, seeds, baseline, benchmark) in ROLES.items():
        rows, conflicts, sources = {}, set(), []
        for kind, values in (('seed', seeds), ('search', tuple((query, s) for s in SORTS))):
            for value in values:
                batch, state = observations[kind, value]
                sources.append({'kind': kind, 'target': value, 'state': state, 'returned': len(batch)})
                for row in batch:
                    identity = row['model_id']
                    if identity in rows and rows[identity] != row:
                        conflicts.add(identity)
                    rows[identity] = row
        for identity in conflicts:
            del rows[identity]
        result = {'baseline': baseline, 'benchmark': benchmark, 'incumbent_state': 'deterministic_only',
                  'candidate_order': 'identity_only_not_quality_rank', 'sources': sources,
                  'query_coverage_complete': not conflicts and all(s['state'] == 'observed' for s in sources),
                  'conflicting_metadata_count': len(conflicts),
                  'candidates': [rows[k] for k in sorted(rows)], 'benchmark_state': 'not_run'}
        if role == 'visual_validation':
            result['incumbent_state'] = 'optional_not_deployed'
        if role == 'nli':
            observed = rows.get(NLI_ID)
            result.update(incumbent_state='experimental_held', incumbent_id=NLI_ID,
                          incumbent_revision=NLI_PIN,
                          incumbent_catalog_state=('unavailable' if observed is None else
                              'same_revision' if observed['revision'] == NLI_PIN else 'revision_changed'))
        roles[role] = result
    return {'schema_version': 1, 'source_revision': revision, 'observed_at': observed_at,
            'scope': 'bounded_public_metadata', 'roles': roles,
            'query_coverage_complete': all(r['query_coverage_complete'] for r in roles.values()),
            'global_catalog_complete': False, 'benchmarks_executed': False,
            'promotion_authorized': False, 'write_authorized': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args(argv)
    now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    report = catalog(read_catalog, revision=args.revision, observed_at=now)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['query_coverage_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
