"""Fixed Git smart-HTTP transaction for the F03 synthetic refs only.

The high-level push client drops a no-op base guard and can reject a stale
lease locally. Send both old/new pairs to receive-pack instead. Git objects
already exist and have been read back by the canary. No pack of user data,
refspecs, hooks, configurable URL, alternate credential or retry path.
"""

import base64
import hashlib
import http.client
import re
import socket
import ssl
import time
import urllib.error
import urllib.request

import merge_conflict_github as github


_URL = 'https://github.com/edithatogo/repository-standards.git/'
_SERVICE = b'001f# service=git-receive-pack\n0000'
_CAPABILITIES = b'report-status side-band-64k quiet atomic object-format=sha1'
_SPOKES = b'report-status-v2 side-band-64k quiet atomic object-format=sha1'
_ZERO = '0' * 40
_REF = re.compile(r'refs/heads/automation/conflict-canary/[1-9][0-9]{0,19}-[1-9][0-9]{0,19}-[0-9a-f]{32}/(head|base)')
_HEADER = b'PACK' + (2).to_bytes(4) + (0).to_bytes(4)
_EMPTY = _HEADER + hashlib.sha1(_HEADER, usedforsecurity=False).digest()


class ProtocolError(github.TransportError):
    """Fixed vocabulary only; no raw packets, server messages or unrelated refs."""

    def __init__(self, phase, code, trace):
        super().__init__(code, trace.get('observed_http_status'), **trace)
        self.diagnostic = {'phase': phase, 'reason': code}
        self.rejected = False
        self.cleanup_only = False


class Mismatch(ProtocolError):
    """All writes were refused, with one exact stale precondition."""

    def __init__(self, role, trace):
        super().__init__('report', 'git_expected_oid_mismatch', trace)
        self.diagnostic['stale_ref'] = role
        self.rejected = True


def _require(condition, reason='git_packet_invalid'):
    if not condition:
        raise github.TransportError(reason)


def _packets(data):
    """A single, complete, flush-terminated stream (no delimiters or tails)."""
    offset = 0
    while True:
        header = data[offset:offset + 4]
        _require(re.fullmatch(b'[0-9a-f]{4}', header))
        size = int(header, 16)
        if size == 0:
            _require(offset + 4 == len(data))
            return
        _require(4 < size <= 65520 and offset + size <= len(data))
        yield data[offset + 4:offset + size]
        offset += size


def _advertised(data, before):
    _require(data.startswith(_SERVICE), 'git_discovery_invalid')
    refs = {}
    direct = False
    for index, row in enumerate(_packets(data[len(_SERVICE):])):
        row = row.removesuffix(b'\n')
        if index == 0:
            row, sep, capabilities = row.partition(b'\0')
            caps = capabilities.split()
            # Use send-pack's framed v2 report on Spokes. Its command
            # statuses, not human-readable progress, must identify the stale
            # lease. Negotiate before POST, never by retry.
            agents = [c for c in caps if c.startswith(b'agent=')]
            _require(len(agents) <= 1, 'git_discovery_invalid')
            direct = bool(agents and re.fullmatch(rb'agent=github/spokes-receive-pack-[0-9a-f]{40}', agents[0]))
            requested = _SPOKES if direct else _CAPABILITIES
            _require(sep and set(requested.split() + [b'delete-refs']) <= set(caps)
                     and [c for c in caps if c.startswith(b'object-format=')] == [b'object-format=sha1'],
                     'git_capability_unavailable')
        _require(re.fullmatch(rb'[0-9a-f]{40} [^\x00-\x20]+', row) and row[41:] not in refs,
                 'git_discovery_invalid')
        refs[row[41:]] = row[:40]
    _require(b'refs/heads/main' in refs and all(
        refs.get(name.encode()) == (sha.encode() if sha else None) for name, sha in before.items()),
        'git_advertised_refs_changed')
    return direct


def commands(rows, before, *, direct=False):
    """Encode only the canary's validated pairs. Never derive a lease from discovery."""
    _require(len(rows) == len(before) == 2 and {r['name'] for r in rows} == set(before)
             and all(_REF.fullmatch(name) for name in before)
             and len({name.rpartition('/')[0] for name in before}) == 1, 'git_ref_scope')
    body = bytearray()
    for row in rows:
        old, new = row['beforeOid'], row['afterOid']
        _require(row['force'] is False and re.fullmatch('[0-9a-f]{40}', old)
                 and re.fullmatch('[0-9a-f]{40}', new) and not old == new == _ZERO, 'git_command_invalid')
        data = f"{old} {new} {row['name']}".encode('ascii')
        if not body:
            data += b'\0 ' + (_SPOKES if direct else _CAPABILITIES)
        body.extend(f'{len(data) + 4:04x}'.encode() + data)
    # gitprotocol-pack requires an empty pack for existing objects, none for deletion.
    return bytes(body) + b'0000' + (_EMPTY if any(r['afterOid'] != _ZERO for r in rows) else b'')


def check_status(data, rows, before, trace, *, direct=False):
    """Verify report-status, not a client exit code or unstructured stderr."""
    _require(trace.get('observed_http_status') == 200, 'git_report_unconfirmed')
    lines, side = bytearray(), bytearray()
    for packet in _packets(data):
        _require(packet[0] in (1, 2), 'git_channel_invalid')
        if packet[0] == 1:
            lines.extend(packet[1:])
        elif not direct:
            # Stock Git reports lock errors here. Spokes progress is
            # never input to either qualification or cleanup decisions.
            side.extend(packet[1:])
    # A complete nested report is required even if a frame splits a length
    # header. Reject v2 option lines: neither ref nor OID may be rewritten.
    report = [line.removesuffix(b'\n') + b'\n' for line in _packets(bytes(lines))]
    _require(not any(b'\n' in line[:-1] or b'\0' in line for line in report), 'git_report_invalid')
    _require(len(report) == len(rows) + 1 and report[0] == b'unpack ok\n', 'git_report_invalid')
    if direct:
        _require(trace.get('github_request_id'), 'git_report_unconfirmed')
    statuses = report[1:]
    if sorted(statuses) == sorted(b'ok ' + name.encode() + b'\n' for name in before):
        return True

    try:
        _classify_rejection(rows, before, statuses, side, trace, direct)
    except Mismatch:
        raise
    except github.TransportError as error:
        # Shape only, after refusal. No free text, raw packets or credit
        # for mere presence of a ref or OID in an unknown diagnostic.
        failure = ProtocolError('report', str(error), trace)
        if direct:
            failure.diagnostic['protocol'] = 'spokes_v2'
        failure.rejected = all(any(line.startswith(b'ng ' + name.encode() + b' ')
                                   for line in statuses) for name in before)
        # A mixed response can establish ownership ONLY for cleanup when
        # each changed ref is explicitly acknowledged and the other command
        # is our unchanged guard. Never infer success from a missing status.
        failure.cleanup_only = (not side and all(
            b'ok ' + row['name'].encode() + b'\n' in statuses
            if row['afterOid'] != row['beforeOid'] else
            b'ng ' + row['name'].encode() + b' atomic transaction failed\n' in statuses
            for row in rows))
        failure.diagnostic['statuses'] = [
            'atomic_ng' if line.startswith(b'ng ') and line.endswith(b' atomic transaction failed\n')
            else 'failed_ng' if line.startswith(b'ng ') and line.endswith(b' failed\n')
            else 'lock_ng' if line.startswith(b'ng ') and b' cannot lock ref ' in line
            else 'other_ng' if line.startswith(b'ng ') else 'ok' if line.startswith(b'ok ') else 'other'
            for line in statuses]
        reasons = [line.split(b' ', 2)[-1] for line in statuses]
        if not direct:
            reasons.append(side)
        failure.diagnostic['mismatch_fields'] = [
            key for row in rows if before[row['name']] and row['beforeOid'] not in (_ZERO, before[row['name']])
            for key, value in (('ref', row['name']), ('current', before[row['name']]), ('expected', row['beforeOid']))
            if any(value.encode() in reason for reason in reasons)]
        raise failure from None


def _direct_rejection(rows, before, statuses, name, reason, trace):
    """Only a direct, per-ref lock error can identify the stale command."""
    _require(len(rows) == len(before) == 2, 'git_unconfirmed_mismatch')
    _require(b'ng ' + name.encode() + b' ' + reason + b'\n' in statuses, 'git_mismatch_unproven')
    _require({r['name'] for r in rows} == set(before), 'git_report_invalid')
    other, = (r for r in rows if r['name'] != name)
    ref = other['name']
    _require(other['beforeOid'] == before[ref], 'git_companion_not_current')
    prefix = b'ng ' + ref.encode() + b' '
    # A current, unchanged base guard can report OK: it requested no write.
    # Never accept OK for the stale ref or for a real write. In particular,
    # the stale-base probe must reject the separate, otherwise valid head move.
    if b'ok ' + ref.encode() + b'\n' in statuses:
        _require(ref.endswith('/base') and name.endswith('/head')
                 and other['afterOid'] == before[ref], 'git_unexpected_success')
        companion = 'current_guard_ok'
    else:
        allowed = {b'failed': 'failed_ng', b'atomic push failed': 'push_ng',
                   b'atomic transaction failed': 'atomic_ng', reason: 'mismatch_ng'}
        companion = next((kind for text, kind in allowed.items() if prefix + text + b'\n' in statuses), None)
        _require(companion, 'git_unclassified_status')
    error = Mismatch(name.rsplit('/', 1)[1], trace)
    error.diagnostic.update(protocol='spokes_v2', companion=companion)
    raise error


def _classify_rejection(rows, before, statuses, side, trace, direct):
    # Stock Git sends the exact lock error on channel 2 and an atomic ng
    # for each ref. A server can instead put the reason in its ng line.
    # Neither a bare atomic failure nor a message without report-status counts.
    stale = [r for r in rows if before[r['name']] and r['beforeOid'] not in (_ZERO, before[r['name']])]
    _require(len(stale) == 1, 'git_unclassified_refusal')
    name, expected = stale[0]['name'], stale[0]['beforeOid']
    reason = f"cannot lock ref '{name}': is at {before[name]} but expected {expected}".encode()
    if direct:
        # In v2 only channel 1 is authoritative. In particular a lock
        # diagnostic on channel 2 cannot upgrade a generic command failure.
        return _direct_rejection(rows, before, statuses, name, reason, trace)
    detailed = side.removesuffix(b'\n') == b'error: ' + reason
    _require(not side or detailed, 'git_unclassified_sideband')
    for ref in before:
        prefix = b'ng ' + ref.encode() + b' '
        if prefix + b'atomic transaction failed\n' in statuses:
            continue
        _require(prefix + reason + b'\n' in statuses, 'git_unclassified_status')
        if ref == name:
            detailed = True
    _require(detailed, 'git_mismatch_unproven')
    raise Mismatch(name.rsplit('/', 1)[1], trace)


def _exchange(api, data=None):
    """One fixed-origin request through the existing no-redirect opener and budget."""
    # Never borrow a ReadOnlyAPI or policy-guarded App subclass's opener.
    _require(type(api) is github.API, 'git_credential_scope')
    read = data is None
    path = 'info/refs?service=git-receive-pack' if read else 'git-receive-pack'
    mime = 'application/x-git-receive-pack-'
    expected = mime + ('advertisement' if read else 'result')
    auth = base64.b64encode(('x-access-token:' + api.token).encode()).decode('ascii')
    headers = {'Authorization': 'Basic ' + auth, 'Accept': expected, 'User-Agent': 'git/standards-canary',
               'Cache-Control': 'no-cache'}
    if not read:
        headers['Content-Type'] = mime + 'request'
    request = urllib.request.Request(_URL + path, data=data, headers=headers, method='GET' if read else 'POST')
    _require(api.calls < github.MAX_REQUESTS and time.monotonic() < api.deadline, 'api_budget')
    api.calls += 1
    trace = {}
    limit = github.MAX_RESPONSE if read else 65536
    try:
        with api.opener.open(request, timeout=min(30, max(1, api.deadline - time.monotonic()))) as response:
            trace = github._response_trace(response)
            if trace['observed_http_status'] != 200 or response.headers.get_all('Content-Type') != [expected]:
                raise ProtocolError('discovery' if read else 'report', 'git_service_unavailable', trace)
            raw = response.read(limit + 1)
            api.bytes += len(raw)
            if len(raw) > limit or api.bytes > github.MAX_TRANSFER:
                raise ProtocolError('discovery' if read else 'report', 'api_bytes_budget', trace)
            return raw, trace
    except urllib.error.HTTPError as error:
        trace = github._response_trace(error)
        code = 'api_unavailable'
        try:
            # The read job never posts Git commands. Generic 403s, rate limits
            # and a missing native trace are not a Git write-denial proof.
            if read and trace['observed_http_status'] == 403 and trace['github_request_id']:
                raw = error.read(512)
                api.bytes += len(raw)
                if api.bytes <= github.MAX_TRANSFER and raw.removesuffix(b'\n') in (
                        b'Write access to repository not granted.',
                        b'Permission to edithatogo/repository-standards.git denied to github-actions[bot].'):
                    code = 'git_write_forbidden'
        except (OSError, http.client.HTTPException):
            pass
        finally:
            error.close()
        raise ProtocolError('discovery' if read else 'post', code, trace) from None
    except ProtocolError:
        raise
    except github.TransportError:
        # The no-redirect opener can raise before returning a response.
        # On a POST the server may already have changed both refs.
        raise ProtocolError('discovery' if read else 'post', 'git_redirect_refused', trace) from None
    except (OSError, http.client.HTTPException) as error:
        cause = error.reason if isinstance(error, urllib.error.URLError) else error
        if isinstance(cause, (ConnectionRefusedError, socket.gaierror, ssl.SSLCertVerificationError)):
            raise ProtocolError('connect', 'git_connection_refused', trace) from None
        raise ProtocolError('discovery' if read else 'post', 'api_transport_unavailable', trace) from None


def discovery_denial(api):
    """Check the same service and authentication as the writer, GET only."""
    try:
        _, trace = _exchange(api)
    except github.TransportError as error:
        return {'refused': str(error) == 'git_write_forbidden',
                'observed_http_status': error.observed_http_status, 'github_request_id': error.github_request_id}
    return {'refused': False, **trace}


def push(api, rows, before, *, deadline, cleanup):
    advert, trace = _exchange(api)
    try:
        direct = _advertised(advert, before)
        body = commands(rows, before, direct=direct)
    except github.TransportError as error:
        raise ProtocolError('discovery', str(error), trace) from None
    _require(cleanup or (api.calls < 140 and time.monotonic() < deadline), 'canary_work_budget')
    data, trace = _exchange(api, body)
    try:
        return check_status(data, rows, before, trace, direct=direct)
    except ProtocolError:
        raise
    except github.TransportError as error:
        raise ProtocolError('report', str(error), trace) from None
