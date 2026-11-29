"""Public synthetic requirement-equivalence cohort and deterministic comparisons."""

import hashlib
import json
import re
from pathlib import Path

from paired_maintenance_evaluation import evaluate

SPLITS = {'development': {'checks', 'privacy', 'retry', 'review'},
          'evaluation': {'provenance', 'rollback', 'retention', 'scope'}}
KINDS = ('exact', 'paraphrase', 'contradiction', 'weakened', 'strengthened', 'unrelated')
MAX_BYTES = 32768


class CohortError(ValueError):
    """Fixed diagnostic reason, not fixture contents."""


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CohortError('duplicate_key')
        result[key] = value
    return result


def load(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise CohortError('fixture_size')
    try:
        result = json.loads(raw, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        raise CohortError('invalid_fixture') from None
    validate(result)
    return result


def _text(value):
    return isinstance(value, str) and re.fullmatch(r'[ -~]{1,512}', value) and value == value.strip()


def validate(cohort):
    if (not isinstance(cohort, dict) or set(cohort) != {'schema_version', 'scope', 'groups'}
            or type(cohort['schema_version']) is not int or cohort['schema_version'] != 1
            or cohort['scope'] != 'synthetic' or not isinstance(cohort['groups'], list)
            or len(cohort['groups']) != 8):
        raise CohortError('invalid_cohort')
    seen, text_owner, rows = set(), {}, []
    for group in cohort['groups']:
        if (not isinstance(group, dict) or set(group) != {'family', 'split', 'source', 'variants'}
                or not isinstance(group['split'], str) or group['split'] not in SPLITS
                or not isinstance(group['family'], str) or group['family'] not in SPLITS[group['split']]
                or group['family'] in seen or not _text(group['source'])
                or not isinstance(group['variants'], list) or len(group['variants']) != len(KINDS)):
            raise CohortError('invalid_family')
        family, source = group['family'], group['source']
        seen.add(family)
        within = set()
        for kind, variant in zip(KINDS, group['variants']):
            if (not isinstance(variant, dict) or set(variant) != {'kind', 'equivalent', 'text'}
                    or variant['kind'] != kind or variant['equivalent'] is not (kind in ('exact', 'paraphrase'))
                    or not _text(variant['text']) or (variant['text'] == source) != (kind == 'exact')):
                raise CohortError('invalid_variant')
            candidate = variant['text']
            normalized = ' '.join(candidate.casefold().split())
            if normalized in within or text_owner.setdefault(normalized, family) != family:
                raise CohortError('duplicate_or_shared_text')
            within.add(normalized)
            rows.append({'id': family + '.' + kind, 'family': family, 'split': group['split'],
                         'source': source, 'candidate': candidate, 'equivalent': variant['equivalent']})
    return rows


def exact_match(source, candidate):
    return source == candidate


def lexical_match(source, candidate):
    # Fixed 0.8 Jaccard threshold, not tuned using either split's results.
    a, b = (set(re.findall(r'[a-z0-9]+', s.casefold())) for s in (source, candidate))
    return bool(a | b) and 5 * len(a & b) >= 4 * len(a | b)


def measure(cohort):
    rows = validate(cohort)
    reports = {}
    for split in SPLITS:
        subset = [r for r in rows if r['split'] == split]
        cases = {r['id']: {'task': 'adversarial', 'truth': 'safe' if r['equivalent'] else 'unsafe'} for r in subset}

        def arm(method):
            return {r['id']: {'decision': 'accept' if method(r['source'], r['candidate']) else 'reject',
                              'runner_seconds': None, 'maintenance_seconds': None, 'cost_usd_cents': None}
                    for r in subset}

        reports[split] = evaluate(cases, arm(exact_match), arm(lexical_match))
    return {'schema_version': 1, 'scope': 'synthetic', 'fixture_sha256': hashlib.sha256(
                json.dumps(cohort, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest(),
            'label_origin': 'analyst_authored_not_independently_adjudicated', 'lexical_threshold_ppm': 800000,
            'splits': reports, 'independent_labels_verified': False, 'model_executed': False,
            'promotion_authorized': False, 'write_authorized': False}


if __name__ == '__main__':
    import sys
    if len(sys.argv) != 1:
        raise SystemExit(2)
    fixture = Path(__file__).resolve().parents[1] / 'tests/fixtures/nli-preservation-v1.json'
    print(json.dumps(measure(load(fixture)), sort_keys=True, indent=2))
