"""Hosted free-model discovery and synthetic fallback planning; no inference authority."""
import argparse
import json
import re
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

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


def _reject_constant(_value):
    raise ValueError('invalid_catalogue')


def _rows(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('invalid_catalogue_size')
    try:
        data = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal,
                          parse_constant=_reject_constant)
    except (ValueError, RecursionError, InvalidOperation):
        raise ValueError('invalid_catalogue') from None
    if not isinstance(data, dict) or not isinstance(data.get('data'), list):
        raise ValueError('invalid_catalogue_shape')
    rows = {}
    for row in data['data']:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('invalid_catalogue_row')
        model = row['id']
        if model in rows:
            raise ValueError('duplicate_model')
        rows[model] = row
    return rows


def _price_zero(row):
    price = row.get('pricing')
    return (isinstance(price, dict) and {'prompt', 'completion'} <= price.keys()
            and all(map(zero, price.values())))


def _free_candidates(rows, min_context):
    if type(min_context) is not int or min_context < 1:
        raise ValueError('invalid_context_budget')
    candidates = []
    for model, row in rows.items():
        context, architecture = row.get('context_length'), row.get('architecture')
        if (not FREE_ID.fullmatch(model) or not _price_zero(row)
                or type(context) is not int or context < min_context or not isinstance(architecture, dict)
                or not isinstance(architecture.get('input_modalities'), list)
                or 'text' not in architecture['input_modalities']
                or architecture.get('output_modalities') != ['text']):
            continue
        candidates.append(model)
    return tuple(sorted(candidates))


def free_candidates(raw, min_context):
    """Return unqualified text-chat candidates from a current metadata snapshot."""
    return _free_candidates(_rows(raw), min_context)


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
        explicit = []
        for provider, router in ROUTERS.items():
            try:
                rows = _rows(catalogues.get(provider, b''))
                current = _free_candidates(rows, min_context)
            except ValueError:
                continue
            if router in rows and _price_zero(rows[router]):
                routes.append((provider, router))
            # ponytail: one reviewed explicit candidate per provider; no retry storm.
            for model in qualified.get(provider, ()):
                if model in current:
                    explicit.append((provider, model))
                    break
        routes.extend(explicit)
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


def observe_catalogues(fetch=fetch_catalogue, *, min_context=4096):
    """Public metadata observations only; no model admission or inference."""
    providers = {}
    for provider, router in ROUTERS.items():
        try:
            rows = _rows(fetch(provider))
            candidates = _free_candidates(rows, min_context)
        except Unavailable:
            providers[provider] = {'status': 'unavailable'}
            continue
        except ValueError:
            providers[provider] = {'status': 'invalid_catalogue'}
            continue
        providers[provider] = {
            'status': 'observed', 'model_count': len(rows),
            'virtual_router_price_zero': _price_zero(rows[router]) if router in rows else None,
            'free_candidates': list(candidates),
        }
    return {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'providers': providers,
            'all_catalogues_eligible': all(p['status'] == 'observed' and
                                           p['virtual_router_price_zero'] is True and p['free_candidates']
                                           for p in providers.values()),
            'inference_authorized': False}


def main(argv=None, *, fetch=fetch_catalogue):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe-only', action='store_true',
                        help='Record partial metadata observations without claiming eligibility')
    args = parser.parse_args(argv)
    report = observe_catalogues(fetch)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if args.observe_only or report['all_catalogues_eligible'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
