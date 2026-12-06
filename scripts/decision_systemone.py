"""Offline, bounded System One common-primitive contract; no transport or authority."""

import hashlib
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, localcontext

PREFERRED_MODEL = 'd1.3-ultra'
MODELS = frozenset((PREFERRED_MODEL, 'd1.2-ultra', 'd1.2', 'd1.1', 'd1:3b'))
MAX_STATE_BYTES = 65536
MAX_BYTES = 131072
MAX_QUESTIONS = 32
MAX_INPUT_TOKENS = 32768
PPM = 1000000
TOLERANCE = Decimal('0.000001')
NAME = re.compile(r'[A-Za-z0-9_.-]{1,100}\Z')


class DecisionError(ValueError):
    """Fixed reason, never untrusted content."""


def require(condition, reason):
    if not condition:
        raise DecisionError(reason)


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, 'duplicate_key')
        out[key] = value
    return out


def _number(value):
    require(len(value) <= 64, 'invalid_number')
    result = Decimal(value)
    require(result.is_finite() and -32 <= result.as_tuple().exponent <= 32,
            'invalid_number')
    return result


def _decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'invalid_size')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_int=_number, parse_float=_number, parse_constant=_number)
    except (ValueError, UnicodeError, InvalidOperation, RecursionError, OverflowError):
        raise DecisionError('invalid_json') from None


def _text(value, limit=4096):
    try:
        return type(value) is str and bool(value.strip()) and len(value.encode('utf-8')) <= limit
    except UnicodeError:
        return False


def _name(value):
    return type(value) is str and NAME.fullmatch(value) is not None


def _validate(model, state, questions):
    require(type(model) is str and model in MODELS, 'unsupported_model')
    require(_text(state, MAX_STATE_BYTES), 'invalid_state')
    require(type(questions) is dict and 1 <= len(questions) <= MAX_QUESTIONS, 'invalid_questions')
    for key, q in questions.items():
        require(_name(key) and type(q) is dict, 'invalid_question')
        require(set(q) in ({'type', 'instructions'}, {'type', 'instructions', 'criteria'})
                and _text(q.get('instructions')), 'invalid_question')
        kind, criteria = q['type'], q.get('criteria')
        if kind == 'noul':
            require('criteria' not in q or (type(criteria) is dict and set(criteria) == {'true', 'false'}
                    and all(_text(v) for v in criteria.values())), 'invalid_noul_criteria')
        elif kind == 'choice':
            require(type(criteria) is dict and 2 <= len(criteria) <= 26 and
                    all(_name(k) and _text(v) for k, v in criteria.items()), 'invalid_choice_criteria')
        elif kind == 'score':
            require(type(criteria) is list and 2 <= len(criteria) <= 10 and
                    all(_text(v) for v in criteria) and len(set(criteria)) == len(criteria),
                    'invalid_score_criteria')
        else:
            raise DecisionError('unsupported_primitive')


def build_request(state, questions, *, model=PREFERRED_MODEL):
    """Caller must supply trusted questions separately from untrusted text state."""
    _validate(model, state, questions)
    raw = json.dumps({'model': model, 'state': state, 'questions': questions},
                     ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    require(len(raw) <= MAX_BYTES, 'invalid_size')
    return raw


def _prob(value):
    return type(value) is Decimal and 0 <= value <= 1


def _distribution(value, keys):
    require(type(value) is dict and set(value) == set(keys) and
            all(_prob(v) for v in value.values()), 'invalid_distribution')
    require(abs(sum(value.values()) - 1) <= TOLERANCE, 'invalid_distribution_sum')
    return value


def _answer(q, a):
    kind = q['type']
    require(type(a) is dict and a.get('type') == kind, 'answer_type_mismatch')
    if kind == 'noul':
        require(set(a) == {'type', 'noul'} and _prob(a['noul']), 'invalid_noul')
        p = {'true': a['noul'], 'false': 1 - a['noul']}
    elif kind == 'choice':
        fields = {'type', 'choice', 'probabilities'}
        require(set(a) in (fields, fields | {'confidence'}), 'invalid_choice')
        p = _distribution(a['probabilities'], q['criteria'])
        require(type(a['choice']) is str and a['choice'] in p and
                p[a['choice']] == max(p.values()), 'choice_not_argmax')
    else:
        fields = {'type', 'score', 'legend', 'probabilities'}
        require(set(a) in (fields, fields | {'confidence'}), 'invalid_score')
        legend = {str(i): label for i, label in enumerate(q['criteria'])}
        require(a['legend'] == legend, 'score_legend_mismatch')
        p = _distribution(a['probabilities'], legend)
        expected = sum(Decimal(k) * v for k, v in p.items())
        require(type(a['score']) is Decimal and 0 <= a['score'] <= len(legend) - 1 and
                abs(a['score'] - expected) <= TOLERANCE, 'score_mismatch')
    if 'confidence' in a:
        require(_prob(a['confidence']), 'invalid_confidence')
    winners = [k for k, v in p.items() if v == max(p.values())]
    return {'type': kind, 'winner': winners[0] if len(winners) == 1 else None,
            'probabilities': {k: str(v) for k, v in p.items()},
            'probabilities_ppm': {k: int((v * PPM).to_integral_value(rounding=ROUND_FLOOR))
                                  for k, v in p.items()}}


def normalize_response(raw, request):
    """Strict common envelope; real provider capability/identity remains unverified."""
    req = _decode(request)
    require(type(req) is dict and set(req) == {'model', 'state', 'questions'}, 'invalid_request')
    _validate(req['model'], req['state'], req['questions'])
    data = _decode(raw)
    require(type(data) is dict and set(data) == {'model', 'answers', 'usage'} and
            data['model'] == req['model'], 'invalid_response_envelope')
    answers, usage = data['answers'], data['usage']
    require(type(answers) is dict and set(answers) == set(req['questions']), 'answer_inventory')
    require(type(usage) is dict and set(usage) == {'input_tokens', 'output_tokens'}, 'invalid_usage')
    n, out = usage['input_tokens'], usage['output_tokens']
    require(type(n) is Decimal and n == n.to_integral_value() and 0 < n <= MAX_INPUT_TOKENS and
            type(out) is Decimal and out == 0, 'invalid_usage')
    with localcontext() as ctx:
        ctx.prec = 96
        normalized = {k: _answer(q, answers[k]) for k, q in req['questions'].items()}
    return {'schema_version': 1, 'scope': 'offline_contract', 'model': req['model'],
            'answers': normalized, 'input_tokens': int(n), 'output_tokens': 0,
            'request_sha256': hashlib.sha256(request).hexdigest(),
            'response_sha256': hashlib.sha256(raw).hexdigest(),
            'identity_verified': False, 'inference_authorized': False,
            'promotion_authorized': False, 'write_authorized': False}
