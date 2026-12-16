"""Bounded metadata-only comparator queues, never a model-quality ranking."""

from datetime import datetime

from free_inference import FREE_ID, ROUTERS

# First-party/specialist comparisons already justified by public model cards.
EXTRA_LOCAL = {
    'embedding': ('ibm-granite/granite-embedding-97m-multilingual-r2',),
    'reranking': ('BAAI/bge-reranker-v2-m3',),
    'privacy_detection': ('fastino/gliner2-privacy-filter-PII-multi',),
}
# Search results are only leads, not evidence of suitability for a role.
PIPELINES = {
    'embedding': ('feature-extraction', 'sentence-similarity'),
    'reranking': ('text-ranking',),
    'coding': ('text-generation',),
    'language': ('text-generation',),
    'nli': ('zero-shot-classification',),
    'privacy_detection': ('token-classification',),
    'vision': ('image-text-to-text',),
}
LIGHTNING = 'nvidia/nemotron-3.5-lightning:free'
ERNIE = 'baidu/ernie-5.5-flash-preview:free'
ULTRA = 'nvidia/nemotron-3-ultra-550b-a55b:free'
LIQUID = 'liquid/lfm-3-1.7b:free'
HOSTED_COMPARATORS = {
    'coding': (LIGHTNING, ERNIE, ULTRA),
    'reasoning': (LIGHTNING, ERNIE, ULTRA),
    'ci_diagnosis': (LIQUID, LIGHTNING),
    'decision': (LIQUID, LIGHTNING),
    'language': (LIQUID, ERNIE),
}


def local_review_queue(role, rows, seeds, observations):
    """Called only after catalogue rows and seed identities have been validated."""
    by_id = {row['id']: row for row in rows}
    curated, unobserved = [], []
    seen = set()

    def item(row, source, status):
        return {key: row[key] for key in ('id', 'revision', 'parameter_count_hint', 'format_hints',
                                          'screening_holds', 'pipeline_tag')} | {
            'source': source, 'status': status}

    for label, (name, assigned, pin) in seeds.items():
        if role not in assigned:
            continue
        seen.add(name)
        if name not in by_id:
            unobserved.append({'id': name, 'status': observations[label]['status']})
            continue
        row = by_id[name]
        status = ('hold_revision_changed' if pin is not None and row['revision'] != pin
                  else 'hold_screening' if row['screening_holds'] else 'hold_missing_admission')
        curated.append(item(row, 'curated_seed', status) | {'seed_state': observations[label]['status']})
    for name in EXTRA_LOCAL.get(role, ()):
        if name not in seen and name in by_id:
            row = by_id[name]
            status = 'hold_screening' if row['screening_holds'] else 'hold_missing_admission'
            curated.append(item(row, 'specialist_comparator', status))
        elif name not in seen:
            unobserved.append({'id': name, 'status': 'not_observed'})
        seen.add(name)
    # ponytail: a single inexpensive review lead per role, not a benchmark rank.
    leads = [row for row in rows if row['id'] not in seen and '/' in row['id'] and not row['screening_holds']
             and row['pipeline_tag'] in PIPELINES.get(role, ())
             and type(row['parameter_count_hint']) is int]
    lead = min(leads, key=lambda r: (r['parameter_count_hint'], r['id']), default=None)
    # The reviewed seed/extra lists already bound this queue. Retain every declared
    # comparator so later trial additions and missing observations stay visible.
    return {'comparators': curated, 'unobserved_comparators': unobserved, 'discovery_lead': item(lead, 'discovery', 'hold_role_review') if lead else None,
            'quality_ranked': False, 'evaluation_authorized': False}


def free_router_review(data, *, started, uploaded, roles):
    """Validate producer-v1 free metadata; actual signature verification is external."""
    def require(condition):
        if not condition:
            raise ValueError('invalid_free_catalogue')

    def shape(obj, keys):
        return isinstance(obj, dict) and set(obj) == set(keys)

    require(shape(data, ('schema_version', 'observed_at', 'all_catalogues_eligible', 'inference_authorized', 'providers'))
            and type(data['schema_version']) is int and data['schema_version'] == 1
            and type(data['all_catalogues_eligible']) is bool and data['inference_authorized'] is False
            and shape(data['providers'], ROUTERS))
    try:
        observed = datetime.fromisoformat(data['observed_at'])
        require(observed.tzinfo is not None and started <= observed
                and observed.replace(microsecond=0) <= uploaded)
    except (ValueError, TypeError):
        raise ValueError('invalid_free_catalogue') from None
    providers, available = {}, {}
    classified = {name for names in HOSTED_COMPARATORS.values() for name in names}
    for provider in ROUTERS:
        row = data['providers'][provider]
        require(isinstance(row, dict))
        state = row.get('status')
        if state in ('unavailable', 'invalid_catalogue'):
            require(shape(row, ('status',)))
            providers[provider] = {'status': state}
            available[provider] = set()
            continue
        require(state == 'observed' and shape(row, ('status', 'model_count', 'virtual_router_price_zero', 'free_candidates')))
        count, price, names = row['model_count'], row['virtual_router_price_zero'], row['free_candidates']
        require(type(count) is int and 0 <= count <= 100_000
                and (price is None or type(price) is bool)
                and isinstance(names, list) and len(names) <= min(count, 1024)
                and all(isinstance(name, str) and FREE_ID.fullmatch(name) for name in names)
                and names == sorted(set(names)))
        available[provider] = set(names)
        unclassified = sorted(available[provider] - classified)
        providers[provider] = {'status': state, 'model_count': count, 'virtual_router_price_zero': price,
                               'free_candidate_count': len(names), 'unclassified_count': len(unclassified),
                               'unclassified_candidates': unclassified[:5]}
    eligible = all(providers[p]['status'] == 'observed' and providers[p]['virtual_router_price_zero'] is True
                   and bool(available[p]) for p in ROUTERS)
    require(data['all_catalogues_eligible'] is eligible)
    role_comparators = {}
    # The other roles remain local/native only in this synthetic comparison plan.
    for role in roles:
        role_comparators[role] = [{'id': name, 'advertised_free_on': [p for p in ROUTERS if name in available[p]],
                                  'status': 'hold_missing_admission'}
                                 for name in HOSTED_COMPARATORS.get(role, ()) if any(name in ids for ids in available.values())]
    return {'status': 'observed' if eligible else 'partial_or_ineligible', 'observed_at': data['observed_at'],
            'providers': providers, 'role_comparators': role_comparators, 'quality_ranked': False,
            'inference_authorized': False, 'evaluation_authorized': False, 'promotion_authorized': False,
            'write_authorized': False}
