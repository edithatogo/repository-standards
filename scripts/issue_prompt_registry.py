"""Versioned issue-prompt experiments beside the unchanged historical compiler.

Render logical inputs only. Native tokenization, execution, calibration,
empirical evidence and qualification retain their existing owners and gates.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re

from models_lang_decisions.contract import ContractError, decode_object, validate_request

import issue_prompt_panels as historical

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 65536
SECTIONS = ('tasks', 'wording', 'renderers', 'states', 'calibrations', 'policies')
REFERENCES = {'task_id': 'tasks', 'wording_ids': 'wording', 'renderer_ids': 'renderers',
              'state_id': 'states', 'calibration_id': 'calibrations', 'policy_id': 'policies'}
VARIANT_FIELDS = set(('id version sha256 task_id wording_ids renderer_ids state_id calibration_id '
                      'policy_id historical_panels hypothesis provenance status conditions blocked_reason '
                      'qualification_status evaluation_status evidence stage abstention_contract').split())


class PromptRegistryError(ValueError):
    """Bounded reason code without input text."""


def _need(condition, reason):
    if not condition:
        raise PromptRegistryError(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()


def variant_digest(registry, panel):
    """Bind semantic references and implementation; evidence is independently appendable."""
    variant = registry['variants'][panel]
    definition = {key: value for key, value in variant.items()
                  if key not in {'sha256', 'evidence', 'evaluation_status', 'qualification_status'}}
    components = {}
    for field, section in REFERENCES.items():
        ids = definition[field] if field.endswith('_ids') else [definition[field]]
        components[section] = {key: registry[section][key] for key in ids}
    return _sha(_canonical({'definition': definition, 'components': components,
                            'implementation': registry['implementation'],
                            'historical_source': registry['historical_source'],
                            'model_families': registry['model_families']}))


def validate_registry(registry):
    expected = set(SECTIONS) | {'schema_version', 'registry_id', 'version', 'execution_enabled',
                                'implementation', 'historical_source', 'variants', 'model_families'}
    _need(type(registry) is dict and set(registry) == expected, 'registry_fields')
    _need(registry['schema_version'] == 1 and type(registry['schema_version']) is int
          and registry['registry_id'] == 'maintenance-prompts-v2' and registry['version'] == '2.0.0',
          'registry_version')
    _need(registry['execution_enabled'] is False, 'registry_authority')
    implementation = registry['implementation']
    _need(implementation == {'path': 'scripts/issue_prompt_registry.py',
                             'sha256': _sha(Path(__file__).read_bytes())}, 'implementation_identity')
    source = registry['historical_source']
    _need(type(source) is dict and source.get('compiler_sha256') == _sha(Path(historical.__file__).read_bytes())
          and source.get('collection_sha256') == historical.COLLECTION_SHA256
          and source.get('consumer_revision') == historical.SOURCE_REVISION, 'historical_identity')
    _need(type(source.get('requests')) is dict and len(source['requests']) == 10
          and all(type(value) is str and re.fullmatch('[a-f0-9]{64}', value)
                  for value in source['requests'].values()), 'historical_requests')
    for section in SECTIONS:
        _need(type(registry[section]) is dict and registry[section], 'registry_components')
    variants = registry['variants']
    _need(type(variants) is dict and set(variants) == {f'P{i:02}' for i in range(16)}, 'panel_inventory')
    for panel, variant in variants.items():
        _need(type(variant) is dict and set(variant) == VARIANT_FIELDS, 'variant_fields')
        _need(variant['id'] == registry['registry_id'] + '/' + panel
              and variant['version'] == '2.0.0', 'variant_identity')
        _need(variant['status'] in ('implemented_logical', 'deferred')
              and type(variant['conditions']) is list and bool(variant['conditions'])
              and all(type(value) is str and value for value in variant['conditions'])
              and len(set(variant['conditions'])) == len(variant['conditions']), 'variant_status')
        _need(variant['qualification_status'] == 'unqualified'
              and variant['evaluation_status'] in ('not_evaluated', 'development_evidence_available')
              and type(variant['evidence']) is list, 'variant_evidence')
        _need(bool(variant['blocked_reason']) == (variant['status'] == 'deferred')
              and type(variant['hypothesis']) is str and bool(variant['hypothesis'])
              and type(variant['provenance']) is list and bool(variant['provenance']), 'variant_provenance')
        try:
            expected_digest = variant_digest(registry, panel)
        except (KeyError, TypeError, ValueError):
            raise PromptRegistryError('variant_reference') from None
        _need(variant['sha256'] == expected_digest, 'variant_digest')
    families = registry['model_families']
    _need(type(families) is dict and families, 'model_inventory')
    for family in families.values():
        _need(type(family) is dict and set(family) == {'renderer_id', 'status', 'reason'}
              and (family['renderer_id'] is None or family['renderer_id'] in registry['renderers'])
              and family['status'] in ('logical_rendering_only', 'adapter_required'), 'model_compatibility')
    return registry


def load_registry(path=ROOT / 'profiles/issue-prompt-registry-v2.json'):
    try:
        raw = Path(path).read_bytes()
        registry = decode_object(raw, 1048576)
    except (OSError, ContractError):
        raise PromptRegistryError('registry_file') from None
    return validate_registry(registry)


def _source(raw):
    _need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'source_size')
    try:
        request = decode_object(raw, MAX_BYTES)
        validate_request(request)
        _need(type(request['state']) is str, 'state_representation')
        state = decode_object(request['state'].encode(), MAX_BYTES)
    except (ContractError, UnicodeError):
        raise PromptRegistryError('source_request') from None
    _need(set(state) == {'title', 'body', 'candidates'}
          and type(state['title']) is str and type(state['body']) is str
          and type(state['candidates']) is list and len(state['candidates']) <= 64, 'issue_state')
    _need(all(type(candidate) is dict and type(candidate.get('title')) is str
              and type(candidate.get('body')) is str for candidate in state['candidates']), 'candidate_state')
    return request, state


def _category(request, wording, *, instructions=False, definitions=False):
    question = request['questions'].get('category')
    _need(type(question) is dict and question.get('type') == 'choice'
          and set(question['criteria']) <= set(wording['definitions']), 'category_domain')
    if instructions:
        question['instructions'] = wording['category']['instructions']
    if definitions:
        question['criteria'] = {key: wording['definitions'][key] for key in question['criteria']}


def _completeness(request, prompts, *, required=True):
    questions = request['questions']
    applicable = {'complete_' + category: instruction for category, instruction in prompts.items()
                  if 'complete_' + category in questions}
    _need(bool(applicable) or not required, 'completeness_questions_missing')
    _need(all(questions[name]['type'] == 'noul' for name in applicable), 'completeness_primitive')
    for name, instruction in applicable.items():
        questions[name]['instructions'] = instruction
    return applicable


def _plain_state(state):
    lines = ['Current issue title:', state['title'], 'Current issue body:', state['body'], 'Candidate issues:']
    for index, candidate in enumerate(state['candidates']):
        lines.extend([f'Candidate {index} title:', candidate['title'],
                      f'Candidate {index} body:', candidate['body']])
        extra = {key: value for key, value in candidate.items() if key not in ('title', 'body')}
        if extra:
            lines.extend(['Candidate metadata:', historical.wire(extra)])
    return '\n'.join(lines)


def _requests(registry, panel, condition, request, state, seed):
    wording = registry['wording']
    questions = request['questions']
    if panel == 'P01':
        _category(request, wording, instructions=condition != 'definitions', definitions=condition != 'instructions')
    elif panel == 'P02':
        _category(request, wording)
        category = copy.deepcopy(questions['category'])
        category['criteria'].pop('unknown', None)
        request['questions'] = {'category_applicable': {'type': 'noul',
                                                       'instructions': wording['applicability']['instructions']},
                               'category': category}
    elif panel == 'P03':
        _completeness(request, wording['completeness'])
        if condition == 'components':
            for category, criteria in wording['components'].items():
                if questions.pop('complete_' + category, None) is not None:
                    for index, criterion in enumerate(criteria):
                        questions[f'evidence_{category}_{index}'] = {'type': 'noul', 'instructions':
                            f'For the {category} request, is the following information explicitly present in the current issue: '
                            + criterion + '? Assess stated evidence; do not require implementation to have occurred.'}
    elif panel == 'P04':
        request['state'] = (_plain_state(state) if condition == 'plain_text' else
                            json.dumps(state, ensure_ascii=False, indent=2) if condition == 'pretty_json' else
                            historical.wire(state))
    elif panel == 'P05':
        _category(request, wording)
        criteria = questions['category']['criteria']
        keys = sorted(criteria, key=lambda key: (_sha(_canonical([seed, key])), key))
        questions['category']['criteria'] = {key: criteria[key] for key in keys}
    elif panel == 'P13':
        for name in _completeness(request, wording['completeness']):
            questions[name]['instructions'] += ' ' + wording['evidence']['instructions']
    elif panel == 'P14':
        if condition == 'instruction_paraphrase':
            _category(request, wording)
            questions['category']['instructions'] = wording['paraphrase']['instructions']
        else:
            request['state'] = json.dumps(state, ensure_ascii=False, indent=4)
    elif panel == 'P15':
        _category(request, wording, instructions=True, definitions=True)
        _completeness(request, wording['completeness'], required=False)
        if condition == 'concise_rubric':
            questions['category']['instructions'] = wording['concise']['instructions']
            questions['category']['criteria'] = {
                key: wording['concise']['definitions'][key] for key in questions['category']['criteria']}
            _completeness(request, wording['concise']['completeness'], required=False)
    if panel == 'P12' or (panel == 'P06' and condition == 'isolated'):
        rows = []
        for name, question in questions.items():
            item = {**request, 'questions': {name: question}}
            if panel == 'P12' and condition == 'current_only' and not name.startswith('duplicate_'):
                item['state'] = historical.wire({**state, 'candidates': []})
            rows.append((name, item))
        return rows
    return [('', request)]


def render_variant(registry, panel, source_request_utf8, *, model_family='liquid_decision', condition=None, seed=20261230):
    """Bind one logical ablation, preserving source state and separate native semantics.

    P00 is byte-preserving; historical identity is reported only for an exact
    retained request hash. Other source inputs remain caller-supplied cases.
    Token counts are unknown until the existing native runtime observes them.
    """
    validate_registry(registry)
    _need(type(panel) is str and panel in registry['variants'], 'panel_unknown')
    variant = registry['variants'][panel]
    _need(variant['status'] == 'implemented_logical', 'panel_deferred:' + panel)
    condition = variant['conditions'][0] if condition is None else condition
    _need(type(condition) is str and condition in variant['conditions'], 'condition_unknown')
    _need(type(seed) is int and 0 <= seed < 2 ** 32, 'seed_invalid')
    _need(type(model_family) is str, 'model_family_unknown')
    family = registry['model_families'].get(model_family)
    _need(family is not None, 'model_family_unknown')
    _need(family['status'] == 'logical_rendering_only', 'renderer_not_qualified')
    renderer_id = family['renderer_id']
    _need(renderer_id in variant['renderer_ids'], 'model_family_incompatible')
    renderer = registry['renderers'][renderer_id]
    source, state = _source(source_request_utf8)
    request = copy.deepcopy(source)
    rows = []
    if panel == 'P08':
        template = registry['wording']['reranker']['body_format']
        instruction = registry['wording']['reranker']['instructions'][condition]
        for index, candidate in enumerate(state['candidates']):
            query = {key: state[key] for key in ('title', 'body')}
            document = {key: candidate[key] for key in ('title', 'body')}
            body = template.format(instruction=instruction,
                                   query=json.dumps(query, sort_keys=True, separators=(',', ':'), ensure_ascii=True),
                                   document=json.dumps(document, sort_keys=True, separators=(',', ':'), ensure_ascii=True))
            rows.append((str(index), body, []))
    else:
        for unit, item in _requests(registry, panel, condition, request, state, seed):
            try:
                validate_request(item)
            except ContractError:
                raise PromptRegistryError('rendered_request') from None
            if renderer_id == 'generative_discrete':
                raw = historical.generative(item, 'G01')['prompt']
            else:
                raw = source_request_utf8.decode('utf-8') if panel == 'P00' else historical.wire(item)
            rows.append((unit, raw, list(item['questions'])))
    output = []
    for unit, raw, names in rows:
        encoded = raw.encode('utf-8')
        _need(0 < len(encoded) <= MAX_BYTES, 'rendered_size')
        output.append({'unit_id': unit, 'logical_input_utf8': raw, 'logical_input_sha256': _sha(encoded),
                       'question_ids': names, 'input_bytes': len(encoded), 'input_tokens': None})
    source_digest = _sha(source_request_utf8)
    historical_match = source_digest in registry['historical_source']['requests'].values()
    return {'schema_version': 1, 'variant_id': variant['id'], 'variant_version': variant['version'],
            'variant_sha256': variant['sha256'], 'condition': condition, 'seed': seed if panel == 'P05' else None,
            'source_request_sha256': source_digest,
            'historical_request_match': historical_match,
            'historical_wire_reproduced': historical_match and panel == 'P00' and renderer_id == 'liquid_native',
            'model_family': model_family, 'renderer_id': renderer_id, 'score_kind': renderer['score_kind'],
            'rendering_stage': 'logical_input_only', 'rows': output,
            'calibration_id': variant['calibration_id'], 'policy_id': variant['policy_id'],
            'abstention_contract': variant['abstention_contract'], 'qualification_status': 'unqualified',
            **dict.fromkeys(('native_tokens_verified', 'model_executed', 'execution_authorized',
                             'promotion_authorized', 'policy_applied', 'write_authorized'), False)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', type=Path, default=ROOT / 'profiles/issue-prompt-registry-v2.json')
    parser.add_argument('--request', type=Path)
    parser.add_argument('--panel')
    parser.add_argument('--condition')
    parser.add_argument('--model-family', default='liquid_decision')
    parser.add_argument('--seed', type=int, default=20261230)
    args = parser.parse_args(argv)
    try:
        registry = load_registry(args.registry)
        if args.request is None:
            result = {'registry_id': registry['registry_id'], 'version': registry['version'],
                      'validated_variants': len(registry['variants']), 'execution_authorized': False}
        else:
            _need(args.request.is_file() and args.request.stat().st_size <= MAX_BYTES, 'source_file')
            result = render_variant(registry, args.panel, args.request.read_bytes(), condition=args.condition,
                                    model_family=args.model_family, seed=args.seed)
    except (PromptRegistryError, OSError) as error:
        print(json.dumps({'status': 'invalid', 'reason': str(error) if isinstance(error, PromptRegistryError)
                         else 'unreadable_input'}))
        return 2
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
