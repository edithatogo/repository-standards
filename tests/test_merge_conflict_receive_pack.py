"""Exercise the real atomic receive-pack wire protocol on disposable refs only."""

from email.message import Message
from unittest.mock import patch
import io
import json
import tempfile
import unittest
import urllib.error

import merge_conflict_github as github
import merge_conflict_receive_pack as pack
import merge_conflict_remote_transaction as remote
from test_merge_conflict_remote_transaction import NativeProvider


class Receiver(NativeProvider):
    """Local Git is both the atomic server and the independent ref store."""

    def __init__(self, directory):
        super().__init__(directory)
        self.wire = github.API('not-a-credential', opener=self)
        self.wire.request = self.request
        self.wire.graphql_mutation = self.graphql_mutation
        self.posts = []
        self.discoveries = 0

    def graphql_mutation(self, *args):
        raise AssertionError('no GraphQL fallback')

    def open(self, request, timeout):
        assert 0 < timeout <= 30
        assert request.get_header('Authorization').startswith('Basic ')
        prefix = 'https://github.com/edithatogo/repository-standards.git/'
        if request.method == 'GET':
            assert request.full_url == prefix + 'info/refs?service=git-receive-pack'
            assert request.data is None
            self.discoveries += 1
            data = b'001f# service=git-receive-pack\n0000' + self.git(
                'receive-pack', '--stateless-rpc', '--advertise-refs', '.')
            kind = 'advertisement'
        else:
            assert request.method == 'POST' and request.full_url == prefix + 'git-receive-pack'
            assert request.get_header('Content-type') == 'application/x-git-receive-pack-request'
            assert self.discoveries > len(self.posts)
            self.posts.append(request.data)
            data = self.git('receive-pack', '--stateless-rpc', '.', data=request.data)
            kind = 'result'
        return self.response(data, kind)

    @staticmethod
    def response(data, kind):
        response = io.BytesIO(data)
        response.status = 200
        response.headers = Message()
        response.headers['Content-Type'] = 'application/x-git-receive-pack-' + kind
        response.headers['X-GitHub-Request-Id'] = 'ABC:DEF:123:456:789'
        return response


def exercise(api):
    return remote.qualify(api.wire, run_id='572', run_attempt='2', nonce='a' * 32)


class DirectReceiver(Receiver):
    """Project real Git lock failures into framed per-command v2 reports."""

    def open(self, request, timeout):
        if request.method == 'GET':
            raw = super().open(request, timeout).getvalue()
            first, *rest = pack._packets(raw[len(pack._SERVICE):])
            ref, capabilities = first.split(b'\0')
            tokens = [c for c in capabilities.split() if not c.startswith(b'agent=')]
            tokens.append(b'agent=github/spokes-receive-pack-' + b'a' * 40)
            first = ref + b'\0' + b' '.join(tokens) + b'\n'
            return self.response(pack._SERVICE + b''.join(map(packet, [first, *rest])) + b'0000', 'advertisement')

        assert request.method == 'POST'
        self.posts.append(request.data)
        assert b'\0 report-status-v2 side-band-64k quiet atomic object-format=sha1' in request.data
        result = self.git('receive-pack', '--stateless-rpc', '.', data=request.data)
        side = b''.join(p[1:] for p in pack._packets(result) if p[0] == 2)
        if not side:
            return self.response(result, 'result')
        reason = side.removeprefix(b'error: ').rstrip(b'\n')
        assert reason.startswith(b"cannot lock ref '")
        stale = reason.split(b"'")[1]
        assert b'ng ' + stale + b' atomic transaction failed' in result
        statuses = []
        for command in pack._packets(request.data[:-len(pack._EMPTY)]):
            old, new, ref = command.partition(b'\0')[0].split()
            if ref == stale:
                line = b'ng ' + ref + b' ' + reason
            elif old == new:
                line = b'ok ' + ref
            else:
                line = b'ng ' + ref + b' failed'
            statuses.append(packet(line + b'\n'))
        report = self.report(packet(b'unpack ok\n') + b''.join(statuses) + b'0000')
        data = packet(b'\1' + report[:6]) + packet(b'\2progress\n') + packet(b'\1' + report[6:]) + b'0000'
        return self.response(data, 'result')

    def report(self, raw):
        return raw


class DirectTests(unittest.TestCase):
    def test_no_op_guard_is_not_a_write_and_live_head_must_still_be_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            api = DirectReceiver(directory)
            result = exercise(api)
            self.assertTrue(result['remote_ref_transaction_verified'], result)
            self.assertEqual(api.discoveries, len(api.posts))
            self.assertEqual(len(api.posts), 9)
            self.assertEqual(api.posts[1], api.posts[2])
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')
            for number, stale, companion in [(3, 'head', 'current_guard_ok'), (6, 'head', 'current_guard_ok'),
                                              (8, 'base', 'failed_ng')]:
                op = result['operations'][number - 1]
                self.assertEqual(op['outcome'], 'rejected')
                self.assertEqual(op['refusal'], 'git_expected_oid_mismatch')
                self.assertEqual(op['rejection_diagnostic'], dict(phase='report', reason=op['refusal'],
                                 stale_ref=stale, companion=companion, protocol='spokes_v2'))

    def test_guard_success_does_not_confer_ownership_after_competing_move(self):
        class Concurrent(DirectReceiver):
            def report(self, raw):
                if len(self.posts) == 3:
                    guard = tuple(pack._packets(raw))[1].split()[1].decode()
                    self.git('update-ref', guard, self.main)
                return raw

        with tempfile.TemporaryDirectory() as directory:
            api = Concurrent(directory)
            result = exercise(api)
            self.assertFalse(result['passed'])
            self.assertFalse(result['cleanup_verified'])
            self.assertEqual(len(api.posts), 3)
            self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')
            self.assertEqual(api.git('rev-parse', result['fixture_refs'][0]).decode().strip(), api.main)

    def test_an_applied_or_unknown_head_cannot_be_a_stale_base_proof(self):
        for status in (b'ok ', b'ng '):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                class Partial(DirectReceiver):
                    def report(self, raw):
                        if len(self.posts) == 8:
                            unpack, base, head = pack._packets(raw)
                            ref = head.split()[1]
                            if status == b'ok ':
                                target = self.posts[-1].split(ref)[0].split()[-1]
                                self.git('update-ref', ref.decode(), target.decode())
                            other = status + ref + (b'\n' if status == b'ok ' else b' private-data\n')
                            raw = packet(unpack) + packet(base) + packet(other) + b'0000'
                        return raw
                api = Partial(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertNotIn('private-data', json.dumps(result))
                if status == b'ok ':
                    self.assertEqual(len(api.posts), 8)
                    self.assertFalse(result['cleanup_verified'])
                    self.assertIn(result['fixture_commits']['stale_base_target'].encode(), api.git('show-ref'))
                else:
                    self.assertEqual(result['failure'], 'stale_base_rejected_atomically')
                    self.assertTrue(result['cleanup_verified'])


class AtomicTests(unittest.TestCase):
    def test_complete_native_transaction_and_exact_mismatch_proofs(self):
        with tempfile.TemporaryDirectory() as directory:
            api = Receiver(directory)
            result = exercise(api)
            self.assertTrue(result['remote_ref_transaction_verified'], result)
            self.assertEqual(result['transport'], 'git_receive_pack_atomic')
            self.assertEqual(len(api.posts), 9)
            self.assertEqual(api.discoveries, 9)
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')
            self.assertTrue(result['cleanup_verified'])
            self.assertFalse(result['write_authorized'])
            self.assertFalse(result['remote_app_writer_verified'])
            self.assertFalse(result['operations'][3]['response_acknowledged'])
            for op, body in zip(result['operations'], api.posts, strict=True):
                self.assertIn(b'\0 report-status side-band-64k quiet atomic object-format=sha1', body)
                self.assertNotIn(b'refs/heads/main', body)
                for row in op['ref_updates']:
                    self.assertIs(row['force'], False)
                    self.assertIn(f"{row['beforeOid']} {row['afterOid']} {row['name']}".encode(), body)
            for index, role in ((2, 'head'), (5, 'head'), (7, 'base')):
                op = result['operations'][index]
                self.assertEqual(op['outcome'], 'rejected')
                self.assertEqual(op['refusal'], 'git_expected_oid_mismatch')
                self.assertEqual(op['rejection_diagnostic']['stale_ref'], role)
                self.assertEqual(op['observed_http_status'], 200)
                self.assertEqual(op['github_request_id'], 'ABC:DEF:123:456:789')
            self.assertNotIn(api.wire.token, json.dumps(result))

    def test_generic_refusal_each_stale_position_cannot_pass_or_retry(self):
        for number in (3, 6, 8):
            with self.subTest(request=number), tempfile.TemporaryDirectory() as directory:
                class MissingProof(Receiver):
                    def response(self, data, kind):
                        if kind == 'result' and len(self.posts) == number:
                            data = data.replace(b'cannot lock ref', b'private-details')
                        return super().response(data, kind)
                api = MissingProof(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertEqual(len(api.posts), number + 1)  # cleanup only
                self.assertEqual(result['operations'][number-1]['outcome'], 'rejected')
                self.assertTrue(result['cleanup_verified'])
                refusal = result['operations'][number-1]
                self.assertEqual(refusal['observed_http_status'], 200)
                self.assertEqual(refusal['github_request_id'], 'ABC:DEF:123:456:789')
                diagnostic = refusal['rejection_diagnostic']
                self.assertEqual(diagnostic['phase'], 'report')
                self.assertEqual(diagnostic['statuses'], ['atomic_ng', 'atomic_ng'])
                self.assertEqual(diagnostic['mismatch_fields'], ['ref', 'current', 'expected'])
                self.assertNotIn('private-details', json.dumps(result))

    def test_unconfirmed_post_holds_even_if_readback_matches_without_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            class LostAck(Receiver):
                def response(self, data, kind):
                    if kind == 'result':
                        if len(self.posts) == 2:
                            raise TimeoutError('private-details')
                    return super().response(data, kind)
            api = LostAck(directory)
            result = exercise(api)
            self.assertEqual(result['failure'], 'unexpected_remote_refs')
            self.assertFalse(result['passed'])
            self.assertFalse(result['cleanup_verified'])
            self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')
            self.assertIn(result['fixture_commits']['candidate'].encode(), api.git('show-ref'))
            self.assertEqual(len(api.posts), 2)
            self.assertNotIn('private-details', json.dumps(result))

    def test_discovery_drift_to_candidate_is_neither_owned_nor_applied(self):
        class Interference(Receiver):
            def request(self, method, path, payload=None, **kwargs):
                reply = super().request(method, path, payload, **kwargs)
                if method == 'POST' and path.endswith('/git/commits') and payload['message'].endswith('candidate'):
                    self.candidate = reply['sha']
                return reply

            def open(self, request, timeout):
                if request.method == 'GET' and self.discoveries == 1:
                    ref = self.git('for-each-ref', '--format=%(refname)', 'refs/heads/automation/*/*/head')
                    self.git('update-ref', ref.decode().strip(), self.candidate)
                return super().open(request, timeout)

        with tempfile.TemporaryDirectory() as directory:
            api = Interference(directory)
            result = exercise(api)
            self.assertFalse(result['passed'])
            self.assertFalse(result['cleanup_verified'])
            self.assertEqual(len(api.posts), 1)
            self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')
            self.assertIn(api.candidate.encode(), api.git('show-ref'))

    def test_post_discovery_foreign_advance_cannot_authorize_cleanup(self):
        for race in ('server_refusal', 'connection_refused', 'lost_reply', 'mixed_wrong_ref'):
            with self.subTest(race=race), tempfile.TemporaryDirectory() as directory:
                class Concurrent(Receiver):
                    raced = False

                    def open(self, request, timeout):
                        if request.method == 'POST' and len(self.posts) == 1 and not self.raced:
                            self.raced = True
                            base, head = sorted(self.git('for-each-ref', '--format=%(refname)',
                                                         'refs/heads/automation').splitlines())
                            candidate = request.data.split(head)[0].split()[-1]
                            self.git('update-ref', head.decode(), candidate.decode())
                            if race == 'connection_refused':
                                raise urllib.error.URLError(ConnectionRefusedError())
                            if race == 'lost_reply':
                                raise TimeoutError()
                            if race == 'mixed_wrong_ref':
                                return self.response(StatusTests.result(
                                    b'ok ' + base + b'\n', b'ng ' + head + b' atomic transaction failed\n'), 'result')
                        return super().open(request, timeout)
                api = Concurrent(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertFalse(result['cleanup_verified'])
                self.assertEqual(len(api.posts), 2 if race == 'server_refusal' else 1)
                self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')
                self.assertIn(result['fixture_commits']['candidate'].encode(), api.git('show-ref'))

    def test_stale_probe_never_acquires_a_competing_rollback(self):
        # Restore the requested old OID *after* discovery. Git will now
        # accept both commands, including a guard which we no longer own.
        for number, index in ((3, 1), (6, 1), (8, 0)):
            for lose_ack in (False, True):
                with self.subTest(post=number, lost=lose_ack), tempfile.TemporaryDirectory() as directory:
                    class Rollback(Receiver):
                        def open(self, request, timeout):
                            if request.method == 'POST' and len(self.posts) == number - 1:
                                ref = self.git('for-each-ref', '--format=%(refname)',
                                               'refs/heads/automation').splitlines()[index]
                                # Strip the length prefix from the command containing this ref.
                                line = next(p for p in pack._packets(request.data[:-len(pack._EMPTY)]) if ref in p)
                                old = line.split(b' ', 1)[0]
                                self.git('update-ref', ref.decode(), old.decode())
                                reply = super().open(request, timeout)
                                self.accepted = b'ok ' + ref in reply.getvalue()
                                if lose_ack:
                                    raise TimeoutError()
                                return reply
                            return super().open(request, timeout)

                    api = Rollback(directory)
                    result = exercise(api)
                    self.assertTrue(api.accepted)
                    self.assertFalse(result['passed'])
                    self.assertFalse(result['cleanup_verified'])
                    self.assertEqual(len(api.posts), number)
                    self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')
                    base, head = result['fixture_refs']
                    fixture = result['fixture_commits']
                    self.assertEqual(api.git('rev-parse', base).decode().strip(), fixture['base'])
                    self.assertEqual(api.git('rev-parse', head).decode().strip(), fixture[
                        {3: 'candidate', 6: 'compensation', 8: 'stale_base_target'}[number]])

    def test_mixed_report_after_application_allows_cleanup_but_not_qualification(self):
        for receiver, progress in [(Receiver, b''), (DirectReceiver, packet(b'\2progress\n'))]:
            with self.subTest(receiver=receiver), tempfile.TemporaryDirectory() as directory:
                class Contradiction(receiver):
                    def response(self, data, kind):
                        if kind == 'result' and len(self.posts) == 2:
                            base, head = sorted(self.git('for-each-ref', '--format=%(refname)',
                                                         'refs/heads/automation').splitlines())
                            report = StatusTests.result(b'ng ' + base + b' atomic transaction failed\n',
                                                        b'ok ' + head + b'\n')
                            first, last = pack._packets(report)
                            data = packet(first) + progress + packet(last) + b'0000'
                        return super().response(data, kind)

                api = Contradiction(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertEqual(result['failure'], 'git_report_unverified')
                self.assertTrue(result['cleanup_verified'])
                self.assertEqual(len(api.posts), 3)
                self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')

    def test_lost_ack_with_stale_readback_cannot_report_false_cleanup(self):
        class Unobservable(Receiver):
            invisible = False

            def response(self, data, kind):
                if kind == 'result':
                    self.invisible = True
                    raise failure
                return super().response(data, kind)

            def request(self, method, path, payload=None, **kwargs):
                if self.invisible and '/git/ref/' in path:
                    raise github.TransportError('api_unavailable', 404)
                return super().request(method, path, payload, **kwargs)

        for failure in (TimeoutError(), github.TransportError('redirect_refused')):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory, patch.object(remote.time, 'sleep'):
                api = Unobservable(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertFalse(result['cleanup_verified'])
                self.assertEqual(result['operations'][0]['outcome'], 'indeterminate')
                self.assertEqual(result['operations'][0]['readback_observations'], 4)
                self.assertEqual(len(api.posts), 1)

    def test_advertisement_must_match_native_capabilities_and_owned_refs(self):
        for marker in (b'atomic', b'report-status', b'side-band-64k', b'delete-refs',
                       b'git-receive-pack', b'refs/heads/main', b'object-format=sha1'):
            with self.subTest(capability=marker), tempfile.TemporaryDirectory() as directory:
                class NoCapability(Receiver):
                    def response(self, data, kind):
                        return super().response(data.replace(marker, b'X'*len(marker)), kind)
                api = NoCapability(directory)
                result = exercise(api)
                self.assertFalse(result['passed'])
                self.assertEqual(api.posts, [])
                self.assertTrue(result['cleanup_verified'])
        with tempfile.TemporaryDirectory() as directory:
            class WrongHead(Receiver):
                def response(self, data, kind):
                    if kind == 'advertisement' and self.discoveries == 2:
                        data = data.replace(b'/head\n', b'/xxxx\n')
                    return super().response(data, kind)
            api = WrongHead(directory)
            result = exercise(api)
            self.assertFalse(result['passed'])
            self.assertEqual(result['failure'], 'candidate_applied_atomically')
            self.assertEqual(len(api.posts), 2)  # creation, cleanup
            self.assertTrue(result['cleanup_verified'])


class DenialTests(unittest.TestCase):
    def test_read_job_needs_both_graphql_and_authenticated_git_denial(self):
        request_id = 'ABC:DEF:123:456:789'
        reason = b'Write access to repository not granted.\n'
        for status, body, ok in [(403, reason, True),
                                 (403, b'Permission to edithatogo/repository-standards.git denied to github-actions[bot].', True),
                                 (403, b'private-details', False), (502, reason, False), (200, reason, False)]:
            with self.subTest(status=status, expected=ok), tempfile.TemporaryDirectory() as directory:
                class Denied(Receiver):
                    def open(self, request, timeout):
                        assert request.method == 'GET' and request.data is None
                        self.discoveries += 1
                        if status == 200:
                            return self.response(body, 'advertisement')
                        headers = Message()
                        headers['X-GitHub-Request-Id'] = request_id
                        raise urllib.error.HTTPError(request.full_url, status, 'private-details',
                                                     headers, io.BytesIO(body))
                api = Denied(directory)
                api.writable = False
                api.wire.graphql_mutation = NativeProvider.graphql_mutation.__get__(api)
                result = remote.qualify_denial(api.wire, run_id='572', run_attempt='2', nonce='b' * 32)
                self.assertEqual(result['passed'], ok, result)
                self.assertTrue(result['cleanup_verified'])
                self.assertFalse(result['remote_ref_transaction_verified'])
                self.assertEqual(len(api.mutations), 1)
                self.assertEqual(api.discoveries, 1)
                self.assertEqual(api.posts, [])
                self.assertNotIn('private-details', json.dumps(result))
                if ok:
                    self.assertTrue(result['checks']['git_receive_pack_access_refused'])
                    self.assertEqual(result['git_discovery']['observed_http_status'], 403)
                    self.assertEqual(result['git_discovery']['github_request_id'], request_id)

    def test_local_read_only_and_guarded_api_wrappers_cannot_be_used(self):
        class Restricted(github.API):
            def request(self, *args):
                raise AssertionError('must never be reached')
        with self.assertRaises(github.ControllerError):
            pack._exchange(Restricted('not-a-credential', opener=object()))


def packet(data):
    return f'{len(data) + 4:04x}'.encode() + data


class StatusTests(unittest.TestCase):
    def setUp(self):
        prefix = 'refs/heads/automation/conflict-canary/572-2-' + 'a'*32
        self.base, self.head = prefix + '/base', prefix + '/head'
        self.before = {self.base: 'a'*40, self.head: 'b'*40}
        self.rows = [dict(name=self.base, beforeOid='a'*40, afterOid='a'*40, force=False),
                     dict(name=self.head, beforeOid='c'*40, afterOid='b'*40, force=False)]
        self.reason = f"cannot lock ref '{self.head}': is at {'b'*40} but expected {'c'*40}".encode()
        self.base_ng = b'ng ' + self.base.encode() + b' atomic transaction failed\n'
        self.head_ng = b'ng ' + self.head.encode() + b' ' + self.reason + b'\n'

    @staticmethod
    def result(*lines, side=b''):
        body = packet(b'unpack ok\n') + b''.join(map(packet, lines)) + b'0000'
        return ((packet(b'\2' + side) if side else b'') + packet(b'\1' + body[:8])
                + packet(b'\1' + body[8:]) + b'0000')

    def test_direct_per_ref_diagnostic_and_split_status_packets(self):
        data = self.result(self.base_ng, self.head_ng)
        for wire in (data, self.result(self.base_ng.rstrip(), self.head_ng.rstrip())):
            with self.assertRaises(pack.Mismatch):
                pack.check_status(wire, self.rows, self.before, {'observed_http_status': 200})
        self.assertTrue(pack.check_status(self.result(*(b'ok ' + name.encode() + b'\n'
                        for name in self.before)), self.rows, self.before, {'observed_http_status': 200}))

    def test_malformed_partial_and_mixed_failures_never_prove_compare_and_swap(self):
        data = self.result(self.base_ng, self.head_ng)
        for bad in [data[:-1], data + b'0000', data.replace(b'000e', b'0001'),
                    data.replace(b'ck ok', b'ck no'), b'ffff', b'0000', b'001xmore',
                    data.replace(b'b'*40, b'a'*40), data.replace(b'c'*40, b'b'*40),
                    data.replace(b"head'", b"base'"), data.replace(b'atomic transaction failed', b'x'*25),
                    self.result(self.head_ng), self.result(self.base_ng, self.base_ng),
                    self.result(self.base_ng, self.head_ng, self.head_ng),
                    self.result(b'ok ' + self.base.encode() + b'\n', self.head_ng),
                    self.result(self.base_ng, self.head_ng, side=b'permission denied\n'),
                    self.result(self.base_ng, self.head_ng.rstrip() + b' extra\n'),
                    self.result(self.base_ng, self.head_ng).replace(b'\x01', b'\x03')]:
            with self.subTest(status=bad):
                with self.assertRaises(github.TransportError) as error:
                    pack.check_status(bad, self.rows, self.before, {'observed_http_status': 200})
                self.assertNotIsInstance(error.exception, pack.Mismatch)

    def test_framed_report_requires_exact_command_bound_rejection_and_current_guard(self):
        trace = dict(observed_http_status=200, github_request_id='1:2:3:4:5')
        report = self.result
        guard = b'ok ' + self.base.encode()
        live = report(guard, self.head_ng, side=b'progress\n')
        with self.assertRaises(pack.Mismatch):
            pack.check_status(live, self.rows, self.before, trace, direct=True)
        for data, rows, metadata in [
                (live, self.rows, {'observed_http_status': 200}),
                (live, [dict(self.rows[0], afterOid='e'*40), self.rows[1]], trace),
                (live, [dict(self.rows[0], beforeOid='f'*40), self.rows[1]], trace),
                (live.replace(b'b'*40, b'a'*40), self.rows, trace),
                (live.replace(b'c'*40, b'a'*40), self.rows, trace),
                (live.replace(b"head'", b"base'"), self.rows, trace),
                (live.replace(b'cannot lock ref', b'private-details'), self.rows, trace),
                (report(guard, self.head_ng + b'other'), self.rows, trace),
                (report(guard, self.base_ng), self.rows, trace),
                (report(self.head_ng), self.rows, trace),
                (report(guard, self.head_ng, self.head_ng), self.rows, trace),
                (report(guard, b'ng ' + self.head.encode() + b' failed'), self.rows, trace),
                (packet(b'unpack ok\n') + packet(guard) + packet(self.head_ng) + b'0000', self.rows, trace),
                (live.replace(b'\2progress', b'\3progress'), self.rows, trace),
                (live + b'0000', self.rows, trace),
                (report(guard, b'option forced-update', self.head_ng), self.rows, trace),
                (report(guard, b'ng ' + self.head.encode() + b' failed', side=self.head_ng), self.rows, trace),
                (report(guard, self.head_ng.replace(b'b'*40, b'c'*40), side=self.reason), self.rows, trace)]:
            with self.subTest(data=data), self.assertRaises(github.TransportError) as error:
                pack.check_status(data, rows, self.before, metadata, direct=True)
            self.assertNotIsInstance(error.exception, pack.Mismatch)
            self.assertNotIn('private-details', str(getattr(error.exception, 'diagnostic', None)))

    def test_spokes_must_advertise_the_framed_v2_contract_before_any_post(self):
        class MissingV2(DirectReceiver):
            def open(self, request, timeout):
                response = super().open(request, timeout)
                assert request.method == 'GET'
                raw = response.getvalue().replace(b'report-status-v2', b'report-status-xx')
                return self.response(raw, 'advertisement')

        with tempfile.TemporaryDirectory() as directory:
            api = MissingV2(directory)
            result = exercise(api)
            self.assertFalse(result['passed'])
            self.assertEqual(api.posts, [])
            self.assertEqual(result['operations'][0]['rejection_diagnostic']['reason'],
                             'git_capability_unavailable')

    def test_spokes_needs_request_id_even_for_success(self):
        rows = [self.rows[0], dict(self.rows[1], beforeOid=self.before[self.head], afterOid='d'*40)]
        wire = self.result(*(b'ok ' + name.encode() for name in self.before), side=b'progress\n')
        trace = {'observed_http_status': 200}
        with self.assertRaisesRegex(github.TransportError, 'git_report_unconfirmed'):
            pack.check_status(wire, rows, self.before, trace, direct=True)
        self.assertTrue(pack.check_status(wire, rows, self.before,
                                          dict(trace, github_request_id='1:2:3:4:5'), direct=True))

    def test_spokes_never_uses_progress_as_a_command_result(self):
        trace = dict(observed_http_status=200, github_request_id='1:2:3:4:5')
        guard = b'ok ' + self.base.encode()
        for side in (b'error: ' + self.reason, self.head_ng, b'private-details'):
            data = self.result(guard, b'ng ' + self.head.encode() + b' failed', side=side)
            with self.subTest(side=side), self.assertRaises(pack.ProtocolError) as error:
                pack.check_status(data, self.rows, self.before, trace, direct=True)
            self.assertNotIsInstance(error.exception, pack.Mismatch)
            self.assertNotIn('private-details', json.dumps(error.exception.diagnostic))

    def test_unowned_or_unrepresentable_command_refused(self):
        for field, bad in [('name', 'refs/heads/main'), ('name', self.head + '\n'),
                           ('name', self.base), ('force', True), ('beforeOid', 'c'*39),
                           ('afterOid', 'b'*40 + '\0')]:
            with self.subTest(field=field), self.assertRaises(github.ControllerError):
                pack.commands([self.rows[0], dict(self.rows[1], **{field: bad})], self.before)
