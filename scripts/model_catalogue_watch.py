"""Bounded anonymous Hub metadata discovery; never admits or executes models."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

from model_candidate_review import ROLE_METRICS

QUERIES = {'embedding': 'embedding', 'reranking': 'reranker',
           'decision': 'decision', 'nli': 'nli', 'coding': 'coder',
           'language': 'instruct', 'reasoning': 'reasoning', 'graph': 'graph',
           'world': 'world-model', 'vision': 'vision-language',
           'verification': 'verifier', 'ci_diagnosis': 'log-classification',
           'privacy_detection': 'gliner', 'security_review': 'code-security'}
# Curated public comparators, not qualified candidates or production champions.
SEEDS = {
    'nli_experimental': ('cross-encoder/nli-MiniLM2-L6-H768', ('nli',),
                         'c847a3c0e1cad93a5343183ef183f3044e3fc7c2'),
    'embedding_qwen': ('Qwen/Qwen3-Embedding-0.6B', ('embedding',), None),
    'reranker_qwen': ('Qwen/Qwen3-Reranker-0.6B', ('reranking',), None),
    'modernbert_nli': ('tasksource/ModernBERT-base-nli', ('nli', 'ci_diagnosis'), None),
    'coder_qwen': ('Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF', ('coding',), None),
    'liquid_decision': ('LiquidAI/d1-2B', ('decision',), None),
    'bison_decision': ('baselabs/bison-1', ('decision',), None),
    'joey_decision': ('baselabs/joey-1', ('decision',), None),
    'mammoth_decision': ('baselabs/mammoth-1', ('decision',),
                         '858aab610d4d124315ebf72d2f36c5e7341f758f'),
    'elephant_decision': ('baselabs/elephant-1', ('decision',),
                          '2e80345f1e41b2c1eaff8ae2538c0ac657210c44'),
    'nemotron_decision': ('nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16', ('decision',),
                          '23d5cfcfa6df559b92b1d4be81c7d980055f829e'),
    'liquid_instruction': ('LiquidAI/LFM2.5-1.2B-Instruct', ('decision', 'language', 'ci_diagnosis'), None),
    'liquid_reasoning': ('LiquidAI/LFM2.5-1.2B-Thinking-GGUF', ('reasoning', 'verification'), None),
    'gliner': ('urchade/gliner_multi-v2.1', ('privacy_detection',), None),
    'guard_qwen': ('Qwen/Qwen3Guard-Stream-0.6B', ('security_review',), None),
    'multimodal_qwen': ('Qwen/Qwen3.5-2B', ('language', 'coding', 'vision'), None),
}
FORMATS = ('gguf', 'onnx', 'safetensors')
PERMISSIVE_HINTS = ('apache-2.0', 'mit', 'bsd-2-clause', 'bsd-3-clause')
ORDERS = ('createdAt', 'lastModified', 'trendingScore')
LIMIT = 10
MAX_BYTES = 512 * 1024
FIELDS = ('sha', 'private', 'gated', 'disabled', 'tags', 'createdAt', 'lastModified', 'safetensors', 'pipeline_tag')
MODEL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,95})?')

# The Hub began storing creation dates on 2022-03-02; legacy records can
# carry these observed backfill instants even when the last commit predates them.
LEGACY_CREATION = frozenset(('2022-03-02T23:29:04+00:00', '2022-03-02T23:29:05+00:00'))
FAILURE_CODES = frozenset(('duplicate_key', 'invalid_timestamp', 'invalid_size',
                           'invalid_json', 'invalid_page', 'invalid_item', 'invalid_identity',
                           'unknown_access', 'invalid_tags', 'invalid_chronology',
                           'unsupported_query', 'transport_unavailable', 'unexpected_status',
                           'seed_identity_mismatch'))


class CatalogueError(ValueError):
    def __init__(self, code):
        self.code = code if isinstance(code, str) and code in FAILURE_CODES else 'unclassified_failure'
        super().__init__(self.code)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CatalogueError('duplicate_key')
        result[key] = value
    return result


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z', value):
        raise CatalogueError('invalid_timestamp')
    try:
        return datetime.fromisoformat(value[:-1] + '+00:00').isoformat()
    except ValueError:
        raise CatalogueError('invalid_timestamp') from None


def _parse_observations(data, *, expected_id=None):
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise CatalogueError('invalid_size')
    try:
        items = json.loads(data, object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise CatalogueError('invalid_json') from None
    if expected_id is not None:
        if not isinstance(items, dict) or items.get('id') != expected_id:
            raise CatalogueError('seed_identity_mismatch')
        items = [items]
    if not isinstance(items, list) or len(items) > LIMIT:
        raise CatalogueError('invalid_page')
    seen = set()
    observations = []
    for item in items:
        if not isinstance(item, dict):
            raise CatalogueError('invalid_item')
        name, sha = item.get('id'), item.get('sha')
        if (not isinstance(name, str) or not MODEL_ID.fullmatch(name)
                or any(x.endswith(('.', '-')) or '..' in x or '--' in x for x in name.split('/'))
                or not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}', sha)
                or name.casefold() in seen):
            raise CatalogueError('invalid_identity')
        seen.add(name.casefold())
        private, gated, disabled = (item.get(k) for k in ('private', 'gated', 'disabled'))
        if type(private) is not bool or type(disabled) is not bool or not (type(gated) is bool or gated in ('auto', 'manual')):
            raise CatalogueError('unknown_access')
        access = (private, gated, disabled)
        if private or gated or disabled:
            observations.append((name.casefold(), access, None))
            continue
        tags = item.get('tags')
        if not isinstance(tags, list) or len(tags) > 1000 or any(not isinstance(t, str) for t in tags):
            raise CatalogueError('invalid_tags')
        licenses = sorted({t[8:] for t in tags if re.fullmatch(r'license:[a-zA-Z0-9][a-zA-Z0-9.+-]{0,63}', t)})
        created, modified = timestamp(item.get('createdAt')), timestamp(item.get('lastModified'))
        legacy = created in LEGACY_CREATION
        inverted = not legacy and datetime.fromisoformat(created) > datetime.fromisoformat(modified)
        candidate = {'id': name, 'revision': sha,
                     'created_at': None if (legacy or inverted) else created,
                     'reported_created_at': created,
                     'creation_date_status': ('legacy_backfill_possible' if legacy
                                              else 'inverted_chronology' if inverted
                                              else 'provider_reported'),
                     'last_modified': modified, 'declared_licenses': licenses,
                     'status': 'unqualified'}
        candidate.update(screening_hints(item, tags, licenses, inverted_chronology=inverted))
        observations.append((name.casefold(), access, candidate))
    return observations


def parse_page(data):
    return [item for _, _, item in _parse_observations(data) if item is not None]


def screening_hints(item, tags, licenses, *, inverted_chronology=False):
    formats = [fmt for fmt in FORMATS if fmt in tags]
    sizes = item.get('safetensors')
    count = sizes.get('total') if isinstance(sizes, dict) else None
    count = count if type(count) is int and 0 < count < 10**15 else None
    pipeline = item.get('pipeline_tag')
    pipeline = pipeline if isinstance(pipeline, str) and re.fullmatch(r'[a-z0-9-]{1,60}', pipeline) else None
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
    if inverted_chronology:
        holds.append('chronology_review')
    return {'format_hints': formats, 'parameter_count_hint': count,
            'pipeline_tag': pipeline, 'screening_holds': holds}


def catalogue(fetch, *, fetch_exact=None):
    if set(QUERIES) != set(ROLE_METRICS):
        raise ValueError('role_taxonomy_mismatch')
    roles, seeds = {}, {}
    access_states, affected_roles, revisions = {}, {}, {}
    local_candidates = {role: {} for role in QUERIES}
    metadata_conflicts, seen_metadata = set(), {}

    def record(role, observations):
        for key, access, item in observations:
            access_states.setdefault(key, set()).add(access)
            affected_roles.setdefault(key, set()).add(role)
            if item is None:
                continue
            revisions.setdefault(key, set()).add(item['revision'])
            if key in seen_metadata and seen_metadata[key] != item:
                metadata_conflicts.add(key)
            seen_metadata[key] = item
            local_candidates[role][key] = item

    for role, query in QUERIES.items():
        modes, failures = {}, {}
        for order in ORDERS:
            try:
                observations = _parse_observations(fetch(query, order))
            except CatalogueError as exc:
                modes[order], failures[order] = 'unavailable', exc.code
                continue
            except (ValueError, OSError, RecursionError):
                modes[order], failures[order] = 'unavailable', 'unclassified_failure'
                continue
            modes[order] = 'observed'
            record(role, observations)
        complete = all(v == 'observed' for v in modes.values())
        roles[role] = {'queries': modes, 'failure_reasons': failures, 'query': query,
                       'status': 'observed' if complete else 'partial', 'benchmark_state': 'not_run'}

    for label, (model_id, seed_roles, pin) in SEEDS.items():
        state = {'status': 'not_attempted', 'expected_revision': pin}
        seeds[label] = state
        if fetch_exact is None:
            continue
        try:
            observations = _parse_observations(fetch_exact(model_id), expected_id=model_id)
        except CatalogueError as exc:
            state.update(status='unavailable', failure_reason=exc.code)
            continue
        except (ValueError, OSError, RecursionError):
            state.update(status='unavailable', failure_reason='unclassified_failure')
            continue
        for role in seed_roles:
            record(role, observations)
        candidate = observations[0][2]
        if candidate is None:
            state['status'] = 'access_excluded'
        else:
            revision = candidate['revision']
            state.update(status='observed' if pin is None else 'same_revision' if pin == revision else 'revision_changed',
                         observed_revision=revision)

    # Reconcile identities across roles and exact observations, not just one search.
    conflicts = {key: 'metadata_conflict' for key in metadata_conflicts}
    conflicts.update({key: 'revision_conflict' for key, values in revisions.items() if len(values) > 1})
    conflicts.update({key: 'access_conflict' for key, values in access_states.items() if len(values) > 1})
    for key, reason in conflicts.items():
        for role in affected_roles[key]:
            if roles[role]['status'] != 'access_conflict':
                roles[role]['status'] = reason
        for label, (model_id, _, _) in SEEDS.items():
            if model_id.casefold() == key:
                seeds[label]['status'] = reason
                seeds[label].pop('observed_revision', None)
    complete_seed_states = ('observed', 'same_revision', 'revision_changed', 'access_excluded')
    for role, result in roles.items():
        result['seed_sources'] = {label: seeds[label]['status'] for label, (_, seed_roles, _) in SEEDS.items()
                                  if role in seed_roles}
        result['all_sources_observed'] = (result['status'] == 'observed'
                                          and all(state in complete_seed_states
                                                  for state in result['seed_sources'].values()))
        result['candidates'] = ([] if result['status'].endswith('_conflict')
                                else sorted(local_candidates[role].values(), key=lambda i: i['id']))
    searches_complete = all(r['status'] == 'observed' for r in roles.values())
    seeds_complete = all(r['status'] in complete_seed_states for r in seeds.values())
    return {'schema_version': 3, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'all_queries_observed': searches_complete, 'all_seed_observations_complete': seeds_complete,
            'all_sources_observed': searches_complete and seeds_complete,
            'catalogue_complete': False, 'inference_authorized': False, 'write_authorized': False,
            'promotion_authorized': False, 'roles': roles, 'seed_observations': seeds}


def fetch_page(query, order):
    if query not in QUERIES.values() or order not in ORDERS:
        raise CatalogueError('unsupported_query')
    params = [('search', query), ('sort', order), ('direction', '-1'), ('limit', str(LIMIT))]
    params.extend(('expand[]', field) for field in FIELDS)
    return _fetch_url('https://huggingface.co/api/models?' + urlencode(params))


def fetch_seed(model_id):
    if model_id not in {entry[0] for entry in SEEDS.values()}:
        raise CatalogueError('unsupported_query')
    params = [('expand[]', field) for field in FIELDS]
    return _fetch_url('https://huggingface.co/api/models/' + model_id + '?' + urlencode(params))


def _fetch_url(url):
    from bounded_process import ProcessError, run_bounded
    try:
        output = run_bounded(['/usr/bin/curl', '--disable', '--silent', '--fail', '--proto', '=https',
                              '--retry', '2', '--retry-delay', '1', '--retry-max-time', '14',
                              '--connect-timeout', '5', '--max-time', '12', '--max-filesize', str(MAX_BYTES),
                              '--write-out', '\n%{http_code}', url],
                             env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
                             limit=MAX_BYTES + 4, timeout=15)
    except ProcessError:
        raise CatalogueError('transport_unavailable') from None
    body, separator, status = output.rpartition(b'\n')
    if not separator or status != b'200':
        raise CatalogueError('unexpected_status')
    return body


if __name__ == '__main__':
    report = catalogue(fetch_page, fetch_exact=fetch_seed)
    print(json.dumps(report, sort_keys=True, indent=2))
    raise SystemExit(0 if report['all_sources_observed'] else 1)
