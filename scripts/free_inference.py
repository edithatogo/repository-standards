"""Hosted free-model discovery and synthetic fallback planning; no inference authority."""
import json
import re
from decimal import Decimal, InvalidOperation

ROUTERS = {'openrouter': 'openrouter/free', 'kilo': 'kilo-auto/free'}
BASE_URLS = {'openrouter': 'https://openrouter.ai/api/v1',
             'kilo': 'https://ai-gateway.kilo.ai/api/v1'}
MAX_BYTES = 8 * 1024 * 1024
FREE_ID = re.compile(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,150}:free')


class Unavailable(ValueError):
    """Fixed synthetic transport failure; never include provider response text."""


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_catalogue_key')
        result[key] = value
    return result


def zero(value):
    if type(value) not in (str, int, Decimal) or len(str(value)) > 64:
        return False
    try:
        return Decimal(value).is_zero()
    except InvalidOperation:
        return False


def free_candidates(raw, min_context):
    """Return unqualified text-chat candidates from a current metadata snapshot."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('invalid_catalogue_size')
    if type(min_context) is not int or min_context < 1:
        raise ValueError('invalid_context_budget')
    try:
        data = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal)
    except (UnicodeError, RecursionError, InvalidOperation):
        raise ValueError('invalid_catalogue') from None
    if not isinstance(data, dict) or not isinstance(data.get('data'), list):
        raise ValueError('invalid_catalogue_shape')
    seen, candidates = set(), []
    for row in data['data']:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('invalid_catalogue_row')
        model = row['id']
        if model in seen:
            raise ValueError('duplicate_model')
        seen.add(model)
        price, context, architecture = (row.get(k) for k in ('pricing', 'context_length', 'architecture'))
        if (not FREE_ID.fullmatch(model) or not isinstance(price, dict)
                or not {'prompt', 'completion'} <= price.keys() or not all(map(zero, price.values()))
                or type(context) is not int or context < min_context or not isinstance(architecture, dict)
                or not isinstance(architecture.get('input_modalities'), list)
                or 'text' not in architecture['input_modalities']
                or architecture.get('output_modalities') != ['text']):
            continue
        candidates.append(model)
    return tuple(sorted(candidates))


def fetch_catalogue(provider):
    """Anonymous public metadata GET only, using the existing bounded transport."""
    from bounded_process import ProcessError, run_bounded
    if provider not in BASE_URLS:
        raise ValueError('unknown_provider')
    try:
        output = run_bounded(['/usr/bin/curl', '--disable', '--silent', '--fail', '--proto', '=https',
                              '--connect-timeout', '5', '--max-time', '12', '--max-filesize', str(MAX_BYTES),
                              '--write-out', '\n%{http_code}', BASE_URLS[provider] + '/models'],
                             env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, limit=MAX_BYTES + 4, timeout=15)
    except ProcessError:
        raise Unavailable() from None
    body, separator, status = output.rpartition(b'\n')
    if not separator or status != b'200':
        raise Unavailable()
    return body


def route_plan(catalogues, qualified, *, scope, trial_allowed=False, local_ready=False, min_context=4096):
    """Plan only; inputs do not attest admission, egress or runtime eligibility."""
    routes = []
    if scope == 'synthetic' and trial_allowed is True:
        routes.extend(ROUTERS.items())
        for provider in ROUTERS:
            try:
                current = free_candidates(catalogues.get(provider, b''), min_context)
            except ValueError:
                continue
            # ponytail: one reviewed explicit candidate per provider; no retry storm.
            for model in qualified.get(provider, ()):
                if model in current:
                    routes.append((provider, model))
                    break
    if local_ready is True:
        routes.append(('runner-local', None))
    return tuple(routes)


def simulate(routes, infer, validate):
    """Exercise the chain with synthetic stubs and independent validation only."""
    attempts = []
    for route in routes:
        try:
            proposal = infer(route)
        except Unavailable:
            attempts.append((route[0], 'unavailable'))
            continue
        if proposal is not None and validate(proposal) is True:
            attempts.append((route[0], 'validated'))
            return proposal, tuple(attempts)
        attempts.append((route[0], 'rejected'))
    return None, tuple(attempts)
