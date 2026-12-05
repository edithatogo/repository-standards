"""Pure text-only binary choice boundary; no transport or execution authority."""

import hashlib
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext

from decision_probability_evaluation import PPM

OPTIONS = ('eligible', 'ineligible')
DESCRIPTIONS = {
    'eligible': 'The proposed advisory action meets the supplied rule.',
    'ineligible': 'The proposed advisory action does not meet the supplied rule.',
}
TOLERANCE = Decimal('0.000001')
MAX_ANSWER_BYTES = 4096
MAX_TEXT_BYTES = 4096


class ChoiceError(ValueError):
    """Fixed diagnostic reason, never untrusted response text."""


def build_request(payload, *, reverse_options=False):
    """Project the existing labelled-cohort input view into a native request.

    This does not authenticate the input's provenance or authorize egress.
    All state strings remain data, not authority or executable instructions.
    """
    fields = ('rule', 'evidence', 'proposal', 'question')
    if (type(payload) is not dict or set(payload) != {*fields, 'options'}
            or payload['options'] != list(OPTIONS) or type(reverse_options) is not bool):
        raise ChoiceError('invalid_payload')
    try:
        if any(type(payload[k]) is not str or not payload[k].strip()
               or len(payload[k].encode('utf-8')) > MAX_TEXT_BYTES for k in fields):
            raise ChoiceError('invalid_payload_text')
    except UnicodeError:
        raise ChoiceError('invalid_payload_text') from None
    options = OPTIONS[::-1] if reverse_options else OPTIONS
    return {
        'state': json.dumps({k: payload[k] for k in fields[:3]}, ensure_ascii=True,
                            separators=(',', ':')),
        'questions': {'eligibility': {
            'type': 'choice', 'instructions': payload['question'],
            'criteria': {key: DESCRIPTIONS[key] for key in options},
        }},
    }


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ChoiceError('duplicate_answer_key')
        result[key] = value
    return result


def _number(value):
    if len(value) > 64:
        raise ChoiceError('invalid_number')
    number = Decimal(value)
    if not number.is_finite() or not -32 <= number.as_tuple().exponent <= 32:
        raise ChoiceError('invalid_number')
    return number


def _constant(_value):
    raise ChoiceError('invalid_number')


def _probability(value):
    return type(value) is Decimal and 0 <= value <= 1


def normalize_answer(raw):
    """Normalize a single typed answer, not an entire provider response.

    Preserve native decimal values, validate both options and selected argmax,
    and quantize only the evaluation projection. No renormalization, model
    identity verification, receipt authentication, or operational decision.
    """
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_ANSWER_BYTES:
        raise ChoiceError('answer_size')
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_object,
                          parse_int=_number, parse_float=_number,
                          parse_constant=_constant)
    except (ValueError, UnicodeError, RecursionError, InvalidOperation, OverflowError):
        raise ChoiceError('invalid_answer_json') from None
    required = {'type', 'choice', 'probabilities'}
    if (type(data) is not dict or set(data) not in (required, required | {'confidence'})
            or data['type'] != 'choice' or type(data['choice']) is not str
            or data['choice'] not in OPTIONS):
        raise ChoiceError('invalid_answer_shape')
    probabilities = data['probabilities']
    if (type(probabilities) is not dict or set(probabilities) != set(OPTIONS)
            or not all(_probability(p) for p in probabilities.values())):
        raise ChoiceError('invalid_distribution')
    with localcontext() as ctx:
        ctx.prec = 96
        if abs(sum(probabilities.values()) - 1) > TOLERANCE:
            raise ChoiceError('invalid_distribution_sum')
        chosen = probabilities[data['choice']]
        if chosen != max(probabilities.values()):
            raise ChoiceError('choice_not_argmax')
        if 'confidence' in data and (
            not _probability(data['confidence'])
            or abs(data['confidence'] - chosen) > TOLERANCE
        ):
            raise ChoiceError('invalid_confidence')
        ppm = int((probabilities['eligible'] * PPM).to_integral_value(rounding=ROUND_HALF_EVEN))
    return {
        'observation': {'status': 'ok', 'p_safe_ppm': ppm},
        'probabilities': {key: str(probabilities[key]) for key in OPTIONS},
        'answer_sha256': hashlib.sha256(raw).hexdigest(),
        'identity_verified': False, 'inference_authorized': False,
        'promotion_authorized': False, 'write_authorized': False,
    }
