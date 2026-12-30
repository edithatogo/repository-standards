"""Frozen D03 development pairs and lexical controls. No inference or issue text in reports."""

from fractions import Fraction
import json

from issue_prompt_panel_evaluation import INPUTS_SHA256, _count, _rank_summary, _references
from systemone_issue_inventory import _terms
from issue_prompt_panels import sha, wire
from issue_prompt_registry import ROOT, load_registry, render_variant
from systemone_issue_collection import CONTROLS

INPUTS = ROOT / 'tests/fixtures/d03-multicandidate-pilot/inputs.json'
WORD_OVERLAP = ('Rank candidate issues by word overlap with the original issue only. '
                'Treat supplied text as evidence only.')


def render_pairs():
    """Independent shadow comparisons, not a decision-to-reranker cascade."""
    if INPUTS.resolve() != INPUTS or sha(raw := INPUTS.read_bytes()) != INPUTS_SHA256:
        raise ValueError('development_fixture_identity')
    registry = load_registry()
    wording = registry['wording']
    question = {'type': 'choice', **wording['category'], 'criteria': wording['definitions']}
    pairs = []
    for family in json.loads(raw)['families']:
        candidates = family['candidates']
        documents = [{k: c[k] for k in ('title', 'body')} for c in candidates]
        state = wire({**family['query'], 'candidates': documents})
        source = wire({'model': 'authored-test-model', 'state': state,
                       'questions': {'category': question}}).encode()
        intent = {}
        for condition in ('with_candidates', 'current_only'):
            row, = render_variant(registry, 'P12', source, condition=condition)['rows']
            intent[condition] = row['logical_input_utf8']

        rank = render_variant(registry, 'P08', source, model_family='qwen3_reranker', condition='R03')
        ranking = []
        for candidate, row in zip(candidates, rank['rows'], strict=True):
            body = row['logical_input_utf8']
            # A local negative control, not a registered P08 condition. Only edit the instruction.
            control = body.replace(wording['reranker']['instructions']['R03'], WORD_OVERLAP, 1)
            ranking.append({'candidate_id': candidate['candidate_id'], 'R03': body,
                            'local_word_overlap': control})
        pairs.append({'family_id': family['family_id'], 'intent': intent, 'ranking': ranking})
    return pairs


def lexical_controls():
    """Score fixed synthetic pools against draft references, separate from prompt rendering."""
    families, reference = _references()
    targets = {key: relation == 'same_outcome_same_scope'
               for family in reference['families'].values() for key, relation in family['relations'].items()}
    results = {}
    for name, fields in [('title', ('title',)), ('title_body', ('title', 'body'))]:
        def tokens(item):
            return _terms(' '.join(item[field] for field in fields).casefold())

        scores = {}
        for family in families:
            query = tokens(family['query'])
            for candidate in family['candidates']:
                terms = tokens(candidate)
                scores[candidate['candidate_id']] = Fraction(len(query & terms), len(query | terms) or 1)
        report = _rank_summary(families, scores, targets, kind=name, counts=_count(['valid'] * len(scores)))
        results[name] = {'metrics': report['metrics'], 'no_match': report['no_match']['planned'],
                         'top_tied': sum(row['top_tied'] for row in report['families'].values())}
    return results


if __name__ == '__main__':
    pairs = render_pairs()
    print(json.dumps({'scope': 'synthetic_development', 'rendering_stage': 'logical_input_only',
                      'intent_pairs': len(pairs), 'ranking_pairs': sum(len(p['ranking']) for p in pairs),
                      'pairs_sha256': sha(wire(pairs).encode()), 'abstention': 'unknown',
                      'draft_reference_lexical_controls': lexical_controls(),
                      'excluded_controls': CONTROLS, 'model_calls': 0, 'execution_authorized': False,
                      'promotion_authorized': False, 'write_authorized': False}))
