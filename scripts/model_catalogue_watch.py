"""Bounded anonymous Hub metadata discovery; never admits or executes models."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

QUERIES = {'embedding': 'embedding', 'reranking': 'reranker',
           'decision': 'decision', 'nli': 'nli', 'coding': 'coder',
           'language': 'instruct', 'reasoning': 'reasoning', 'graph': 'graph',
           'world': 'world-model', 'vision': 'vision-language',
           'verification': 'verifier'}
ORDERS = ('createdAt', 'lastModified', 'trendingScore')
LIMIT = 10
MAX_BYTES = 512 * 1024
FIELDS = ('sha', 'private', 'gated', 'disabled', 'tags', 'createdAt', 'lastModified')
MODEL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,95})?')

# The Hub began storing creation dates on 2022-03-02; legacy records can
# carry these observed backfill instants even when the last commit predates them.
LEGACY_CREATION = frozenset(('2022-03-02T23:29:04+00:00', '2022-03-02T23:29:05+00:00'))
FAILURE_CODES = frozenset(('duplicate_key', 'invalid_timestamp', 'invalid_size',
                           'invalid_json', 'invalid_page', 'invalid_item', 'invalid_identity',
                           'unknown_access', 'invalid_tags', 'invalid_chronology',
                           'unsupported_query', 'transport_unavailable', 'unexpected_status'))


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


def _parse_observations(data):
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise CatalogueError('invalid_size')
    try:
        items = json.loads(data, object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise CatalogueError('invalid_json') from None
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
        if not legacy and datetime.fromisoformat(created) > datetime.fromisoformat(modified):
            raise CatalogueError('invalid_chronology')
        candidate = {'id': name, 'revision': sha, 'created_at': None if legacy else created,
                     'reported_created_at': created,
                     'creation_date_status': 'legacy_backfill_possible' if legacy else 'provider_reported',
                     'last_modified': modified, 'declared_licenses': licenses,
                     'status': 'unqualified'}
        observations.append((name.casefold(), access, candidate))
    return observations


def parse_page(data):
    return [item for _, _, item in _parse_observations(data) if item is not None]


def catalogue(fetch):
    roles = {}
    access_states, affected_roles = {}, {}
    for role, query in QUERIES.items():
        modes, failures, candidates, conflict = {}, {}, {}, False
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
            for key, access, item in observations:
                access_states.setdefault(key, set()).add(access)
                affected_roles.setdefault(key, set()).add(role)
                if item is None:
                    continue
                if key in candidates and candidates[key] != item:
                    conflict = True
                candidates[key] = item
        complete = all(v == 'observed' for v in modes.values()) and not conflict
        roles[role] = {'queries': modes, 'failure_reasons': failures, 'query': query,
                       'status': 'revision_conflict' if conflict else 'observed' if complete else 'partial',
                       'candidates': [] if conflict else sorted(candidates.values(), key=lambda i: i['id'])}
    # Excluded identities are retained only in memory, never in the report.
    # A changed access state invalidates every role that observed the identity.
    for key, states in access_states.items():
        if len(states) > 1:
            for role in affected_roles[key]:
                roles[role]['status'] = 'access_conflict'
                roles[role]['candidates'] = []
    return {'schema_version': 2, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'all_queries_observed': all(r['status'] == 'observed' for r in roles.values()),
            'catalogue_complete': False, 'inference_authorized': False,
            'promotion_authorized': False, 'roles': roles}


def fetch_page(query, order):
    from bounded_process import ProcessError, run_bounded
    if query not in QUERIES.values() or order not in ORDERS:
        raise CatalogueError('unsupported_query')
    params = [('search', query), ('sort', order), ('direction', '-1'), ('limit', str(LIMIT))]
    params.extend(('expand[]', field) for field in FIELDS)
    url = 'https://huggingface.co/api/models?' + urlencode(params)
    try:
        output = run_bounded(['/usr/bin/curl', '--disable', '--silent', '--fail', '--proto', '=https',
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
    report = catalogue(fetch_page)
    print(json.dumps(report, sort_keys=True, indent=2))
    raise SystemExit(0 if report['all_queries_observed'] else 1)
