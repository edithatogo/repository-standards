"""Bounded native HTTP exchange rehearsal for the fixed System One probe.

The only runnable route is a caller-provided loopback port with a fabricated
credential. No provider endpoint, real credential, live input, ledger mutation,
retry or dispatch authority is enabled. A future admitted TLS collector must
reuse the bounded exchange under an independently qualified egress boundary.
"""

import hashlib
import http.client
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from bounded_process import ProcessError, ProcessTimeout, run_bounded
from decision_systemone import MAX_BYTES, MAX_INPUT_TOKENS, PREFERRED_MODEL
from systemone_hosted_probe import DIRECT_ENDPOINT, PROVIDER, inspect_observation, probe_request

PATH = urlsplit(DIRECT_ENDPOINT).path
NOW = '2026-12-06T05:00:00Z'
MAX_REPORT = 4096
FIXTURE_AUTH = 'Bearer fixture-only'
FIELDS = ('response_sha256', 'reported_input_tokens', 'reported_output_tokens', 'expected_winners_match')
STATUSES = ('valid_fixture_response', 'invalid_response', 'redirect_refused', 'refused',
            'unavailable', 'transport_unknown', 'timeout_unknown', 'invalid_context')
DENIED = ('model_executed', 'provider_identity_verified', 'inference_authorized',
          'admission_authorized', 'write_authorized', 'retry_authorized',
          'evidence_authenticated', 'reservation_released')


def _report(status, http_status=None, **extra):
    return {'schema_version': 1, 'scope': 'synthetic_loopback_transport',
            'model': PREFERRED_MODEL, 'request_sha256': hashlib.sha256(probe_request()).hexdigest(),
            'transport_status': status, 'http_status': http_status,
            **dict.fromkeys(FIELDS), 'actual_billed_microusd': None,
            **dict.fromkeys(DENIED, False), **extra}


def _port(value):
    return type(value) is int and 1 <= value <= 65535


def _strict_chunked_body(response):
    """Bounded chunk subset: hexadecimal sizes, CRLF, and no extensions/trailers."""
    # HTTPResponse.read() accepts malformed chunk delimiters and incomplete
    # trailer termination on some Python versions. Read the raw body stream
    # after headers instead, and validate every delimiter explicitly.
    stream = response.fp
    if stream is None:
        return None
    body = bytearray()
    for _ in range(4096):
        line = stream.readline(11)
        if re.fullmatch(rb'[0-9A-Fa-f]{1,8}\r\n', line) is None:
            return None
        size = int(line[:-2], 16)
        if size == 0:
            return bytes(body) if body and stream.read(2) == b'\r\n' else None
        if size > MAX_BYTES - len(body):
            return None
        chunk = stream.read(size)
        if len(chunk) != size or stream.read(2) != b'\r\n':
            return None
        body.extend(chunk)
    return None


def _framed_body(response):
    """Accept only bounded JSON, with unambiguous length or chunked framing."""
    def values(name):
        return response.headers.get_all(name, [])

    types = values('Content-Type')
    if (len(types) != 1 or not re.fullmatch(r'application/json(?:\s*;\s*charset\s*=\s*utf-8)?',
                                            types[0].strip(), re.IGNORECASE)):
        return None
    encoding = values('Content-Encoding')
    if encoding and (len(encoding) != 1 or encoding[0].strip().lower() != 'identity'):
        return None
    lengths, transfers = values('Content-Length'), values('Transfer-Encoding')
    if transfers:
        if lengths or len(transfers) != 1 or transfers[0].strip().lower() != 'chunked' or not response.chunked:
            return None
        return _strict_chunked_body(response)
    else:
        if len(lengths) != 1 or re.fullmatch(r'[0-9]{1,8}', lengths[0].strip()) is None:
            return None
        expected = int(lengths[0].strip())
        if not 0 < expected <= MAX_BYTES or response.length != expected:
            return None
    raw = response.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES or expected is not None and len(raw) != expected:
        return None
    return raw


def _exchange(connection):
    """One fixed POST on the supplied fixture connection; never follow Location."""
    status = None
    try:
        request = probe_request()
        connection.request('POST', PATH, body=request, headers={
            'Authorization': FIXTURE_AUTH, 'Content-Type': 'application/json',
            'Accept': 'application/json', 'Accept-Encoding': 'identity', 'Connection': 'close'})
        with connection.getresponse() as response:
            status = response.status
            if 300 <= status < 400:
                return _report('redirect_refused', status)
            if status == 429 or 500 <= status < 600:
                return _report('unavailable', status)
            if 400 <= status < 500:
                return _report('refused', status)
            if status != 200:
                return _report('invalid_response', status)
            raw = _framed_body(response)
            if raw is None:
                return _report('invalid_response', status)
            record = {'provider': PROVIDER, 'endpoint': DIRECT_ENDPOINT, 'model': PREFERRED_MODEL,
                      'request_sha256': hashlib.sha256(request).hexdigest(), 'status': 'response',
                      'response': raw}
            observation = inspect_observation(record, now=NOW)
            if observation['status'] != 'valid_contract_observation':
                return _report('invalid_response', status)
            return _report('valid_fixture_response', status,
                           **{key: observation[key] for key in FIELDS})
    except http.client.IncompleteRead:
        return _report('invalid_response', status)
    except (OSError, http.client.HTTPException):
        return _report('transport_unknown', status)
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return _report('invalid_response', status)
    finally:
        connection.close()


def _worker(port):
    """Only numeric IPv4 loopback; no proxy, DNS-selected host or credential input."""
    if not _port(port):
        return _report('invalid_context')
    return _exchange(http.client.HTTPConnection('127.0.0.1', port, timeout=15))


def _validated(raw):
    """Validate the trusted child's bounded sanitized report before returning it."""
    data = json.loads(raw.decode('ascii'))
    status = data.get('transport_status') if type(data) is dict else None
    if status not in STATUSES or type(status) is not str:
        raise ValueError('worker_report')
    http_status = data.get('http_status')
    if http_status is not None and (type(http_status) is not int or not 100 <= http_status <= 599):
        raise ValueError('worker_report')
    fields = {key: data.get(key) for key in FIELDS}
    if status == 'valid_fixture_response':
        if (http_status != 200 or type(fields['response_sha256']) is not str or
                re.fullmatch(r'[0-9a-f]{64}', fields['response_sha256']) is None or
                type(fields['reported_input_tokens']) is not int or
                not 0 < fields['reported_input_tokens'] <= MAX_INPUT_TOKENS or
                type(fields['reported_output_tokens']) is not int or fields['reported_output_tokens'] != 0 or
                type(fields['expected_winners_match']) is not bool):
            raise ValueError('worker_report')
    elif any(value is not None for value in fields.values()):
        raise ValueError('worker_report')
    expected = _report(status, http_status, **fields)
    if data != expected or any(data[key] is not False for key in DENIED):
        raise ValueError('worker_report')
    return expected


def rehearse_loopback(port, *, timeout=5):
    """Run the fixed fixture once in a scrubbed, deadline-bounded child process."""
    if not _port(port) or type(timeout) not in (int, float) or not 0 < timeout <= 10:
        return _report('invalid_context')
    source = str(Path(__file__).resolve().parent)
    command = ('import json,sys;sys.path.insert(0,sys.argv[1]);'
               'from systemone_http_transport import _worker;'
               'print(json.dumps(_worker(int(sys.argv[2])),allow_nan=False))')
    try:
        raw = run_bounded([sys.executable, '-I', '-S', '-B', '-c', command, source, str(port)],
                          env={}, limit=MAX_REPORT, timeout=timeout)
        return _validated(raw)
    except ProcessTimeout:
        return _report('timeout_unknown')
    except (ProcessError, ValueError, TypeError, KeyError, RecursionError):
        return _report('transport_unknown')
