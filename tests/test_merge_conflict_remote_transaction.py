"""Native Git-backed protocol tests; these are not live GitHub qualification."""

import base64
from functools import partial
import io
import json
import os
from email.message import Message
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse

import merge_conflict_canary as local
import merge_conflict_github as github
import merge_conflict_remote_transaction as remote


# Retain coverage of the original GraphQL envelope and all negative controls.
# The hosted write canary uses the Git wire protocol, tested against receive-pack.
qualify_graphql = partial(remote.qualify, session_type=remote.Session)


class NativeProvider:
    def __init__(self, directory, *, writable=True):
        self.repo = Path(directory) / 'remote.git'
        self.repo.mkdir()
        self.calls, self.mutations, self.writable = 0, [], writable
        self.git('init', '--bare', '--initial-branch=main', '--template=')
        empty = self.git('mktree', data=b'').strip().decode()
        main = self.git('commit-tree', empty, '-m', 'unrelated main').strip().decode()
        self.git('update-ref', 'refs/heads/main', main)
        self.main = main

    def git(self, *args, data=None, required=True):
        value = subprocess.run(['git', '-C', str(self.repo), *args], input=data,
                               capture_output=True, env=local._environment(), timeout=10)
        if required and value.returncode:
            raise AssertionError('native fixture failed')
        return value.stdout if required else value

    def request(self, method, path, payload=None, **kwargs):
        self.calls += 1
        prefix = '/repos/' + remote.REPOSITORY
        if method == 'GET' and path == prefix:
            return {'id': remote.REPOSITORY_ID, 'node_id': remote.REPOSITORY_NODE_ID,
                    'full_name': remote.REPOSITORY, 'private': False,
                    'archived': False, 'default_branch': 'main'}
        if method == 'GET' and path.startswith(prefix + '/git/ref/'):
            ref = 'refs/' + urllib.parse.unquote(path.split('/git/ref/', 1)[1])
            found = self.git('rev-parse', '--verify', ref, required=False)
            if found.returncode:
                raise github.TransportError('api_unavailable', 404)
            return {'ref': ref, 'object': {'type': 'commit', 'sha': found.stdout.strip().decode()}}
        if method == 'POST' and not self.writable:
            raise github.TransportError('api_rate_limited', 403)
        if method == 'POST' and path == prefix + '/git/blobs':
            raw = base64.b64decode(payload['content'], validate=True)
            return {'sha': self.git('hash-object', '-w', '--stdin', data=raw).strip().decode()}
        if method == 'POST' and path == prefix + '/git/trees':
            raw = ''.join(f"{x['mode']} {x['type']} {x['sha']}\t{x['path']}\n"
                          for x in payload['tree']).encode()
            return {'sha': self.git('mktree', data=raw).strip().decode()}
        if method == 'POST' and path == prefix + '/git/commits':
            parents = [value for oid in payload['parents'] for value in ('-p', oid)]
            oid = self.git('commit-tree', payload['tree'], *parents,
                           '-m', payload['message']).strip().decode()
            return self.request('GET', prefix + '/git/commits/' + oid)
        if method == 'GET' and path.startswith(prefix + '/git/commits/'):
            oid = path.rsplit('/', 1)[1]
            raw = self.git('cat-file', 'commit', oid).decode()
            headers = raw.split('\n\n', 1)[0].splitlines()
            return {'sha': oid, 'tree': {'sha': headers[0].split()[1]},
                    'parents': [{'sha': row.split()[1]} for row in headers if row.startswith('parent ')]}
        if method == 'GET' and path.startswith(prefix + '/git/trees/'):
            oid = path.rsplit('/', 1)[1]
            entries = []
            for row in self.git('ls-tree', '-z', oid).split(b'\0'):
                if row:
                    meta, name = row.split(b'\t')
                    mode, kind, sha = meta.decode().split()
                    entries.append({'path': name.decode(), 'mode': mode, 'type': kind, 'sha': sha})
            return {'sha': oid, 'truncated': False, 'tree': entries}
        if method == 'GET' and path.startswith(prefix + '/git/blobs/'):
            oid = path.rsplit('/', 1)[1]
            raw = self.git('cat-file', 'blob', oid)
            return {'sha': oid, 'size': len(raw), 'encoding': 'base64',
                    'content': base64.b64encode(raw).decode()}
        raise AssertionError('unexpected provider request')

    def graphql_mutation(self, query, variables):
        self.calls += 1
        self.mutations.append(variables)
        if not self.writable:
            raise github.TransportError('graphql_forbidden', 403)
        changes = variables['input']['refUpdates']
        lines = ['start']
        for change in changes:
            assert change['force'] is False
            name, before, after = (change[k] for k in ('name', 'beforeOid', 'afterOid'))
            assert name.startswith('refs/heads/automation/conflict-canary/')
            if after == remote.ZERO:
                lines.append(f'delete {name} {before}')
            elif before == remote.ZERO:
                lines.append(f'create {name} {after}')
            else:
                lines.append(f'update {name} {after} {before}')
        lines += ['prepare', 'commit']
        outcome = self.git('update-ref', '--stdin', data=('\n'.join(lines) + '\n').encode(), required=False)
        if outcome.returncode:
            # A format supported by the narrow classifier, derived from the
            # actual native CAS diagnostic. This is not a GitHub response claim.
            message = outcome.stderr.decode().removeprefix('fatal: prepare: ').strip()
            raise github.MutationResponseError({'data': {'updateRefs': None}, 'errors': [{
                'type': 'UNPROCESSABLE', 'path': ['updateRefs'], 'message': message}]})
        return {'updateRefs': {'clientMutationId': variables['input']['clientMutationId']}}


class ReadbackTests(unittest.TestCase):
    def test_partial_or_stale_acknowledged_readback_converges_without_writing(self):
        before = {'base': None, 'head': None}
        target = {'base': 'a', 'head': 'b'}
        for first in (before, {'base': 'a', 'head': None}):
            with self.subTest(first=first):
                states = iter([first, target])
                sleeps = []
                actual = remote.observe_mutation(lambda: next(states), before, target,
                                                 acknowledged=True, refusal=None, sleep=sleeps.append)
                self.assertEqual(actual, (target, 'applied', 2))
                self.assertEqual(sleeps, [1])

    def test_unsettled_acknowledgement_and_foreign_values_fail_closed(self):
        before = {'base': None, 'head': None}
        target = {'base': 'a', 'head': 'b'}
        sleeps = []
        actual = remote.observe_mutation(lambda: before, before, target, acknowledged=True,
                                         refusal=None, sleep=sleeps.append)
        self.assertEqual(actual, (before, 'indeterminate', 4))
        self.assertEqual(sleeps, [1, 2, 4])
        foreign = {'base': 'a', 'head': 'foreign'}
        sleeps.clear()
        actual = remote.observe_mutation(lambda: foreign, before, target, acknowledged=True,
                                         refusal=None, sleep=sleeps.append)
        self.assertEqual(actual, (foreign, 'indeterminate', 1))
        self.assertEqual(sleeps, [])

    def test_partial_application_cannot_be_erased_by_stale_readback(self):
        before = {'base': None, 'head': None}
        target = {'base': 'a', 'head': 'b'}
        partial = {'base': 'a', 'head': None}
        for final, outcome in ((before, 'indeterminate'), (target, 'applied')):
            with self.subTest(outcome=outcome):
                states = iter([partial, before, before, final])
                sleeps = []
                actual = remote.observe_mutation(lambda: next(states), before, target,
                    acknowledged=False, refusal='transport_or_provider_refusal', sleep=sleeps.append)
                self.assertEqual(actual, (final, outcome, 4))
                self.assertEqual(sleeps, [1, 2, 4])

    def test_proven_refusal_and_ordinary_unchanged_failure_do_not_poll(self):
        before = {'base': 'a', 'head': 'b'}
        target = {'base': 'a', 'head': 'c'}
        for refusal in ('graphql_expected_oid_mismatch', 'graphql_forbidden', 'transport_or_provider_refusal'):
            with self.subTest(refusal=refusal):
                sleeps = []
                actual = remote.observe_mutation(lambda: before, before, target, acknowledged=False,
                                                 refusal=refusal, sleep=sleeps.append)
                self.assertEqual(actual, (before, 'rejected', 1))
                self.assertEqual(sleeps, [])


class RemoteTransactionTests(unittest.TestCase):
    def test_acknowledged_creation_with_delayed_visibility_converges_without_replay(self):
        class DelayedVisibility(NativeProvider):
            def graphql_mutation(self, query, variables):
                value = super().graphql_mutation(query, variables)
                if len(self.mutations) == 1:
                    self.delayed_path = ('/repos/' + remote.REPOSITORY + '/git/ref/' +
                                         variables['input']['refUpdates'][1]['name'][5:])
                return value

            def request(self, method, path, payload=None, **kwargs):
                if method == 'GET' and path == getattr(self, 'delayed_path', None):
                    self.delayed_path = None
                    self.calls += 1
                    raise github.TransportError('api_unavailable', 404)
                return super().request(method, path, payload, **kwargs)

        with tempfile.TemporaryDirectory() as directory, patch.object(remote, 'time', wraps=remote.time) as clock:
            sleep = clock.sleep
            sleep.return_value = None
            api = DelayedVisibility(directory)
            result = qualify_graphql(api, run_id='134', run_attempt='1', nonce='6' * 32)
            self.assertTrue(result['passed'], result)
            self.assertTrue(result['cleanup_verified'])
            self.assertEqual(result['operations'][0]['readback_observations'], 2)
            self.assertEqual(len(api.mutations), 9)
            sleep.assert_called_once_with(1)
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')

    def test_unsettled_creation_never_attempts_cleanup(self):
        class InvisibleCreation(NativeProvider):
            def graphql_mutation(self, query, variables):
                value = super().graphql_mutation(query, variables)
                if len(self.mutations) == 1:
                    self.hidden = {'/repos/' + remote.REPOSITORY + '/git/ref/' + row['name'][5:]
                                   for row in variables['input']['refUpdates']}
                return value

            def request(self, method, path, payload=None, **kwargs):
                if method == 'GET' and path in getattr(self, 'hidden', ()):
                    self.calls += 1
                    raise github.TransportError('api_unavailable', 404)
                return super().request(method, path, payload, **kwargs)

        with tempfile.TemporaryDirectory() as directory, patch.object(remote, 'time', wraps=remote.time) as clock:
            sleep = clock.sleep
            sleep.return_value = None
            api = InvisibleCreation(directory)
            result = qualify_graphql(api, run_id='135', run_attempt='1', nonce='7' * 32)
            self.assertFalse(result['passed'])
            self.assertEqual(result['failure'], 'unexpected_remote_refs')
            self.assertFalse(result['cleanup_verified'])
            self.assertEqual(result['operations'][0]['outcome'], 'indeterminate')
            self.assertEqual(result['operations'][0]['readback_observations'], 4)
            self.assertEqual(len(api.mutations), 1)
            self.assertEqual([call.args for call in sleep.call_args_list], [(1,), (2,), (4,)])
            self.assertEqual(len(api.git('show-ref').splitlines()), 3)

    def test_native_transaction_repeat_stale_compensation_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            report = qualify_graphql(api, run_id='123', run_attempt='1', nonce='a' * 32)
            self.assertTrue(report['passed'], report)
            self.assertTrue(all(report['checks'].values()))
            self.assertTrue(report['cleanup_verified'])
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')
            self.assertFalse(report['remote_app_writer_verified'])
            self.assertFalse(report['consumer_suite_verified'])
            self.assertFalse(report['write_authorized'])
            self.assertFalse(report['merge_authorized'])
            fixture = report['fixture_commits']
            self.assertEqual(api.git('merge-tree', '--write-tree', fixture['head'], fixture['base'],
                                     required=False).returncode, 1)
            state = json.loads(api.git('show', fixture['candidate'] + ':state.json'))
            self.assertEqual(state, {'alpha': 1, 'beta': 2})
            self.assertEqual(api.git('rev-parse', fixture['compensation'] + '^{tree}'),
                             api.git('rev-parse', fixture['head'] + '^{tree}'))
            self.assertTrue(all(row['force'] is False for m in api.mutations
                                for row in m['input']['refUpdates']))

    def test_read_token_denial_leaves_no_fixture_refs(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory, writable=False)
            report = remote.graphql_denial(api, run_id='124', run_attempt='1', nonce='b' * 32)
            self.assertTrue(report['passed'], report)
            self.assertEqual(len(api.mutations), 1)
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')

    def test_unexpected_write_with_read_token_fails_but_cleans_own_ref(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            report = remote.graphql_denial(api, run_id='125', run_attempt='1', nonce='c' * 32)
            self.assertFalse(report['passed'])
            self.assertTrue(report['cleanup_verified'])
            self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')

    def test_foreign_cleanup_is_refused_and_never_deletes_foreign_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            session = remote.Session(api, run_id='126', run_attempt='1', nonce='d' * 32)
            fixture = session.fixture()
            session.create(fixture['base'], fixture['head'])
            # Even another known fixture commit is foreign when this session
            # did not observe it as the result of its own operation.
            api.git('update-ref', session.head_ref, fixture['base'])
            count = len(api.mutations)
            with self.assertRaises(remote.RemoteError):
                session.cleanup()
            self.assertEqual(len(api.mutations), count)
            self.assertEqual(api.git('rev-parse', session.head_ref).strip().decode(), fixture['base'])

    def test_gateway_failure_is_not_permission_denial(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            def unavailable(*args):
                raise github.TransportError('api_unavailable', 502)
            api.graphql_mutation = unavailable
            result = remote.graphql_denial(api, run_id='127', run_attempt='1', nonce='e' * 32)
            self.assertFalse(result['passed'])
            self.assertEqual(result['failure'], 'read_token_denial_unproven')
            self.assertTrue(result['cleanup_verified'])

    def test_undelivered_or_unrelated_failures_cannot_qualify_stale_probes(self):
        # Deliver all positive mutations through native Git. Fail exactly one
        # negative before delivery: unchanged readback is not proof of a CAS.
        for probe in (3, 6, 8):
            for code, status in [('api_unavailable', 502), ('graphql_forbidden', 403),
                                 ('graphql_incomplete', None)]:
                with self.subTest(probe=probe, code=code), tempfile.TemporaryDirectory() as directory:
                    class Undelivered(NativeProvider):
                        def graphql_mutation(self, query, variables):
                            if len(self.mutations) + 1 == probe:
                                self.calls += 1
                                self.mutations.append(variables)
                                raise github.TransportError(code, status)
                            return super().graphql_mutation(query, variables)
                    api = Undelivered(directory)
                    result = qualify_graphql(api, run_id='131', run_attempt='1', nonce='3' * 32)
                    self.assertFalse(result['passed'], result)
                    self.assertFalse(result['remote_ref_transaction_verified'])
                    self.assertTrue(result['cleanup_verified'])
                    self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')

    def test_only_exact_structured_expected_oid_rejection_is_admitted(self):
        name = 'refs/heads/automation/conflict-canary/1-1-' + 'a' * 32 + '/head'
        rows = [{'name': name, 'beforeOid': 'a' * 40, 'afterOid': 'c' * 40, 'force': False}]
        observed = {name: 'b' * 40}
        message = f"cannot lock ref '{name}': is at {'b' * 40} but expected {'a' * 40}"
        valid = {'data': {'updateRefs': None}, 'errors': [
            {'type': 'UNPROCESSABLE', 'path': ['updateRefs'], 'message': message}]}
        self.assertTrue(remote.expected_oid_rejection(github.MutationResponseError(valid), rows, observed))
        variants = [None, {}, {'data': {'updateRefs': None}, 'errors': []},
                    {'errors': valid['errors']}, {'data': {}, 'errors': valid['errors']}]
        for key, values in [('type', ['FORBIDDEN', 'NOT_FOUND', None]),
                            ('path', [None, ['otherMutation'], ['updateRefs', 0]]),
                            ('message', ['Something went wrong while executing your query',
                                         'Reference update failed', message.replace('a' * 40, 'd' * 40),
                                         message.replace('b' * 40, 'd' * 40),
                                         message.replace('/head', '/unrelated'), message + ' extra'])]:
            for value in values:
                malformed = json.loads(json.dumps(valid))
                malformed['errors'][0][key] = value
                variants.append(malformed)
        variants.append({'data': {'updateRefs': None}, 'errors': valid['errors'] + [{'type': 'FORBIDDEN'}]})
        for value in variants:
            with self.subTest(value=value):
                self.assertFalse(remote.expected_oid_rejection(github.MutationResponseError(value), rows, observed))
        self.assertFalse(remote.expected_oid_rejection(github.MutationResponseError(valid), rows, {name: 'a' * 40}))

    def test_receipt_distinguishes_assigned_status_from_actual_http_error(self):
        cases = [({'errors': [{'message': 'private-provider-detail'}]}, None, None, 'unavailable', None, False),
                 ({'errors': [{'type': 'FORBIDDEN'}]}, None, 403, 'adapter_assigned', None, True),
                 ({'errors': [{'type': 'FORBIDDEN'}]}, None, 403, 'adapter_assigned', 200, True),
                 (None, 403, 403, 'transport_http_error', 403, False),
                 (None, 502, 502, 'transport_http_error', 502, False)]
        for envelope, status, legacy, origin, observed, passed in cases:
            with self.subTest(status=status, origin=origin, passed=passed), tempfile.TemporaryDirectory() as directory:
                class Opener:
                    def open(self, request, timeout):
                        if status is not None:
                            raise urllib.error.HTTPError(request.full_url, status, 'private-provider-detail', {}, None)
                        response = io.BytesIO(json.dumps(envelope).encode())
                        response.status = observed
                        return response
                wire = github.API('synthetic-token', opener=Opener())
                api = NativeProvider(directory)
                api.graphql_mutation = wire.graphql_mutation
                result = remote.graphql_denial(api, run_id='139', run_attempt='1', nonce='a' * 32)
                operation = result['operations'][0]
                self.assertEqual(operation['refusal_status'], legacy)
                self.assertEqual(operation['refusal_status_origin'], origin)
                self.assertEqual(operation['observed_http_status'], observed)
                self.assertIsNone(operation['github_request_id'])
                self.assertEqual(result['passed'], passed)
                self.assertTrue(result['cleanup_verified'])
                self.assertEqual(wire.calls, 1)
                self.assertNotIn('private-provider-detail', repr(result))

    def test_native_trace_does_not_qualify_untyped_repeat_or_change_cleanup(self):
        native_id = '1C73:26D4:E2E500:1EF78F4:62EC2479'
        request_counts = []
        for status, request_id, expected_id in [(200, native_id, native_id),
                                               (None, None, None),
                                               (200, 'private-secret', None)]:
            with self.subTest(status=status, accepted_id=expected_id is not None), tempfile.TemporaryDirectory() as directory:
                class Opener:
                    def open(self, request, timeout):
                        response = io.BytesIO(b'{"errors":[{"message":"private-provider-detail"}]}')
                        response.status, response.headers = status, Message()
                        response.headers['X-Unrelated'] = 'private-secret'
                        if request_id is not None:
                            response.headers['X-GitHub-Request-Id'] = request_id
                        return response
                wire = github.API('synthetic-token', opener=Opener())
                class UntypedRepeat(NativeProvider):
                    def graphql_mutation(self, query, variables):
                        if len(self.mutations) == 2:
                            self.calls += 1
                            self.mutations.append(variables)
                            return wire.graphql_mutation(query, variables)
                        return super().graphql_mutation(query, variables)
                api = UntypedRepeat(directory)
                result = qualify_graphql(api, run_id='141', run_attempt='1', nonce='c' * 32)
                operation = result['operations'][2]
                self.assertEqual(result['failure'], 'repeat_apply_rejected')
                self.assertEqual(result['checks'], {'fresh_namespace_created': True,
                    'candidate_applied_atomically': True, 'repeat_apply_rejected': False})
                for flag in ('passed', 'remote_ref_transaction_verified', 'remote_app_writer_verified',
                             'write_authorized', 'merge_authorized'):
                    self.assertFalse(result[flag])
                self.assertEqual(operation['refusal'], 'transport_or_provider_refusal')
                self.assertEqual(operation['outcome'], 'rejected')
                self.assertEqual(operation['readback_observations'], 1)
                self.assertEqual(operation['refusal_status'], status)
                self.assertEqual(operation['refusal_status_origin'],
                                 'transport_http_response' if status is not None else 'unavailable')
                self.assertEqual(operation['observed_http_status'], status)
                self.assertEqual(operation['github_request_id'], expected_id)
                self.assertEqual(operation['rejection_diagnostic']['error_field_shapes'],
                                 [{'message': 'expected', 'path': 'missing', 'type': 'missing'}])
                self.assertTrue(result['cleanup_verified'])
                self.assertIsNone(result['cleanup_failure'])
                self.assertEqual(len(api.mutations), 4)
                self.assertEqual(wire.calls, 1)
                self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')
                self.assertNotIn('private-provider-detail', repr(result))
                self.assertNotIn('private-secret', repr(result))
                request_counts.append(result['api_requests'])
        self.assertEqual(len(set(request_counts)), 1)

    def test_unknown_status_attributes_are_never_http_evidence(self):
        unrelated = github.ControllerError('api_unavailable')
        unrelated.status = 502
        errors = [unrelated, github.TransportError('unrecognized', 500),
                  github.TransportError('api_unavailable', 'private-status'),
                  github.TransportError('api_unavailable', True),
                  github.TransportError('api_unavailable', 999)]
        for error in errors:
            with self.subTest(error_type=type(error).__name__), tempfile.TemporaryDirectory() as directory:
                api = NativeProvider(directory)
                with patch.object(api, 'graphql_mutation', side_effect=error) as mutation:
                    result = remote.graphql_denial(api, run_id='140', run_attempt='1', nonce='b' * 32)
                operation = result['operations'][0]
                self.assertEqual(operation['refusal_status_origin'], 'unavailable')
                self.assertIsNone(operation['observed_http_status'])
                self.assertFalse(result['passed'])
                self.assertTrue(result['cleanup_verified'])
                mutation.assert_called_once()
                self.assertNotIn('private-status', repr(result))

    def test_diagnostic_preserves_field_shapes_without_provider_values(self):
        name = 'refs/heads/automation/conflict-canary/1-1-' + 'a' * 32 + '/head'
        rows = [{'name': name, 'beforeOid': 'b' * 40, 'afterOid': 'd' * 40, 'force': False}]
        observed = {name: 'c' * 40}
        cases = [(None, 'parent_not_object'), ({}, 'missing'),
                 ({'data': None, 'errors': None}, 'null'),
                 ({'data': 'private-data', 'errors': 'private-errors'}, 'wrong_type'),
                 ({'data': {}, 'errors': []}, 'expected')]
        for envelope, shape in cases:
            with self.subTest(shape=shape):
                error = github.MutationResponseError(envelope)
                result = remote.rejection_diagnostic(error, rows, observed)
                self.assertEqual(result['field_shapes'], {'data': shape, 'errors': shape})
                self.assertFalse(remote.expected_oid_rejection(error, rows, observed))
                self.assertNotIn('private-', repr(result))
        for item, shape in [(None, 'parent_not_object'), ({}, 'missing'),
                            ({'type': None, 'path': None, 'message': None}, 'null'),
                            ({'type': [], 'path': 'private-path', 'message': {}}, 'wrong_type'),
                            ({'type': 'private-type', 'path': ['private-path'],
                              'message': 'private-message'}, 'expected')]:
            with self.subTest(error_shape=shape):
                error = github.MutationResponseError({'data': None, 'errors': [item]})
                result = remote.rejection_diagnostic(error, rows, observed)
                self.assertEqual(result['error_field_shapes'], [{'type': shape, 'path': shape, 'message': shape}])
                self.assertFalse(remote.expected_oid_rejection(error, rows, observed))
                self.assertNotIn('private-', repr(result))

    def test_unrecognized_stale_error_diagnostic_has_only_synthetic_roles(self):
        name = 'refs/heads/automation/conflict-canary/1-1-' + 'a' * 32 + '/head'
        rows = [{'name': name, 'beforeOid': 'b'*40, 'afterOid': 'd'*40, 'force': False}]
        observed = {name: 'c'*40}
        message = f"Cannot lock ref '{name}': is at {'c'*40} but expected {'b'*40}"
        error = github.MutationResponseError({'data': {'updateRefs': None}, 'errors': [
            {'type': 'UNPROCESSABLE', 'path': ['updateRefs'], 'message': message,
             'secret': 'do_not_emit'}]})
        result = remote.rejection_diagnostic(error, rows, observed)
        self.assertEqual(result['data_shape'], 'updateRefs_null')
        self.assertFalse(result['error_count_exceeds_limit'])
        self.assertEqual(result['errors'][0], {'type': 'UNPROCESSABLE', 'update_refs_path': True,
            'message_tokens': ['cannot', 'lock', 'ref', "'", 'REF_0', "'", ':', 'is', 'at',
                               'CURRENT_0', 'but', 'expected', 'BEFORE_0']})
        for value in (name, 'b'*40, 'c'*40, 'do_not_emit'):
            self.assertNotIn(value, repr(result))
        # Diagnostic shape is not a precondition acceptance rule.
        self.assertFalse(remote.expected_oid_rejection(error, rows, observed))

    def test_unrecognized_error_diagnostic_bounds_and_redacts(self):
        name = 'refs/heads/automation/conflict-canary/1-1-' + 'a' * 32 + '/head'
        rows = [{'name': name, 'beforeOid': 'b'*40, 'afterOid': 'd'*40, 'force': False}]
        observed = {name: 'c'*40}
        error = github.MutationResponseError({'errors': [{'type': 'private-secret', 'path': ['secret'],
            'message': 'token_abc PII@example.test ' + 'x'*2000}]})
        result = remote.rejection_diagnostic(error, rows, observed)
        self.assertEqual(result['errors'][0], {'type': 'other', 'update_refs_path': False, 'message_tokens': []})
        self.assertEqual(result['error_field_shapes'], [{'type': 'expected', 'path': 'expected', 'message': 'oversized'}])
        self.assertNotIn('private-secret', repr(result))
        error = github.MutationResponseError({'errors': [{'message': 'token_abc PII@example.test'}]})
        result = remote.rejection_diagnostic(error, rows, observed)
        for value in ('token_abc', 'PII', 'example.test'):
            self.assertNotIn(value, repr(result))
        self.assertIsNone(remote.rejection_diagnostic(error, rows, {name: 'b'*40}))
        self.assertIsNone(remote.rejection_diagnostic(ValueError('private text'), rows, observed))
        result = remote.rejection_diagnostic(github.MutationResponseError({'data': {'secret': 'private'},
            'errors': [{'message': 'token'}]*3}), rows, observed)
        self.assertEqual(result, {'data_shape': 'other', 'error_count': 2, 'error_count_exceeds_limit': True,
            'errors': [], 'field_shapes': {'data': 'expected', 'errors': 'expected'}, 'error_field_shapes': []})

    def test_mutation_adapter_preserves_unknown_errors_without_qualifying_them(self):
        envelopes = [None, {}, {'errors': [{'message': 'Something went wrong'}]},
                     {'data': {'updateRefs': None}, 'errors': [{'type': 'UNPROCESSABLE',
                      'path': ['updateRefs'], 'message': 'invalid ref'}]}]
        class Response(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.close()
        for envelope in envelopes:
            class Opener:
                def open(self, request, timeout):
                    return Response(json.dumps(envelope).encode())
            api = github.API('synthetic-token', opener=Opener())
            with self.assertRaises(github.MutationResponseError) as caught:
                api.graphql_mutation(remote.MUTATION, {'input': {}})
            self.assertEqual(caught.exception.response, envelope)
            self.assertEqual(str(caught.exception), 'graphql_incomplete')
            self.assertEqual(api.calls, 1)

    def test_applied_mutation_with_invalid_json_is_reconciled_without_retry(self):
        for failed_response in (1, 2, 4, 7, 9):
            with self.subTest(operation=failed_response), tempfile.TemporaryDirectory() as directory:
                class InvalidResponse(NativeProvider):
                    def graphql_mutation(self, query, variables):
                        value = super().graphql_mutation(query, variables)
                        if len(self.mutations) == failed_response:
                            github.decode(b'not-json')
                        return value
                api = InvalidResponse(directory)
                result = qualify_graphql(api, run_id='132', run_attempt='1', nonce='4' * 32)
                self.assertTrue(result['passed'], result)
                self.assertTrue(result['cleanup_verified'])
                self.assertEqual(len(api.mutations), 9)
                self.assertEqual(api.git('show-ref').decode().strip(), api.main + ' refs/heads/main')
                operation = result['operations'][failed_response - 1]
                self.assertEqual(operation['outcome'], 'applied')
                self.assertFalse(operation['response_acknowledged'])

    def test_primary_failure_and_cleanup_failure_are_both_preserved(self):
        cases = [('write', 'fixture_intents'), ('denial', 'read_token_denial_unproven'),
                 ('write', 'owned_cleanup_incomplete')]
        for mode, expected in cases:
            with self.subTest(mode=mode, expected=expected), tempfile.TemporaryDirectory() as directory:
                api = NativeProvider(directory)
                function = qualify_graphql if mode == 'write' else remote.graphql_denial
                proposal = remote.propose_repair
                if expected == 'fixture_intents':
                    def proposal(**kwargs):
                        return {'disposition': 'candidate', 'candidate': {'content': '{}'}}
                with patch.object(remote.Session, 'cleanup', side_effect=remote.RemoteError('cleanup_refused')), \
                        patch.object(remote, 'propose_repair', side_effect=proposal):
                    result = function(api, run_id='133', run_attempt='1', nonce='5' * 32)
                self.assertEqual(result['failure'], expected)
                self.assertEqual(result['cleanup_failure'], 'owned_cleanup_incomplete')
                self.assertFalse(result['cleanup_verified'])
                self.assertFalse(result['passed'])

    def test_stale_base_probe_has_a_fresh_head_and_detects_missing_atomic_guard(self):
        class Unguarded(NativeProvider):
            def graphql_mutation(self, query, variables):
                changes = variables['input']['refUpdates']
                if (len(changes) == 2 and changes[0]['beforeOid'] == changes[0]['afterOid']
                        and self.git('rev-parse', changes[0]['name']).strip().decode()
                        != changes[0]['beforeOid']):
                    variables = json.loads(json.dumps(variables))
                    variables['input']['refUpdates'] = [changes[1]]
                return super().graphql_mutation(query, variables)
        with tempfile.TemporaryDirectory() as directory:
            api = Unguarded(directory)
            result = qualify_graphql(api, run_id='128', run_attempt='1', nonce='f' * 32)
            self.assertFalse(result['passed'])
            self.assertFalse(result['cleanup_verified'])
            self.assertEqual(result['operations'][-1]['outcome'], 'indeterminate')

    def test_nonforward_target_is_refused_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            session = remote.Session(api, run_id='129', run_attempt='1', nonce='1' * 32)
            fixture = session.fixture()
            session.create(fixture['base'], fixture['head'])
            count = len(api.mutations)
            with self.assertRaises(remote.RemoteError):
                session.change([(session.head_ref, fixture['head'], fixture['ancestor'])])
            self.assertEqual(len(api.mutations), count)
            self.assertTrue(session.cleanup())

    def test_invalid_proposal_cannot_reach_remote_refs(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            forged = {'disposition': 'candidate', 'candidate': {'content': '{"alpha":true,"beta":2}'}}
            with patch.object(remote, 'propose_repair', return_value=forged):
                result = qualify_graphql(api, run_id='130', run_attempt='1', nonce='2' * 32)
            self.assertFalse(result['passed'])
            self.assertEqual(result['failure'], 'fixture_intents')
            self.assertTrue(result['cleanup_verified'])
            self.assertEqual(api.mutations, [])

    @staticmethod
    def dispatch(revision):
        return dict(GITHUB_ACTIONS='true', GITHUB_REPOSITORY=remote.REPOSITORY,
                    GITHUB_REPOSITORY_ID=str(remote.REPOSITORY_ID), GITHUB_REF='refs/heads/main',
                    GITHUB_WORKFLOW_REF=(remote.REPOSITORY +
                                        '/.github/workflows/conflict-transaction-qualification.yml@refs/heads/main'),
                    GITHUB_SHA=revision, GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_RUN_ATTEMPT='1',
                    GITHUB_RUN_NUMBER='19', F03_TRANSACTION_PIN=revision + ':19')

    def test_one_reviewed_dispatch_only_before_source_or_token_use(self):
        revision = 'a' * 40
        env = self.dispatch(revision)
        with tempfile.TemporaryDirectory() as directory, patch.object(github, 'API') as constructor, \
                patch.object(remote, 'source_binding', side_effect=remote.RemoteError('stop')) as source, \
                patch('sys.stdout', new=io.StringIO()):
            args = ['--revision', revision, '--output', str(Path(directory) / 'receipt.json')]
            for override in (dict(GITHUB_EVENT_NAME='push'), dict(GITHUB_RUN_ATTEMPT='2'),
                             dict(GITHUB_RUN_NUMBER='20'), dict(F03_TRANSACTION_PIN=''),
                             dict(GITHUB_REPOSITORY_ID='1'), dict(GITHUB_WORKFLOW_REF='other'),
                             dict(F03_TRANSACTION_PIN='b' * 40 + ':19')):
                with self.subTest(override=override), patch.dict(os.environ, env | override, clear=True):
                    source.reset_mock()
                    self.assertEqual(remote.main(args), 2)
                    self.assertEqual(remote.main(args + ['--denial-only']), 2)
                    source.assert_not_called()
            with patch.dict(os.environ, env, clear=True):
                source.reset_mock()
                self.assertEqual(remote.main(args), 2)
                source.assert_called_once_with(revision)
            constructor.assert_not_called()

    def test_queued_dispatch_checks_current_main_before_either_probe(self):
        revision = 'a' * 40
        env = self.dispatch(revision)
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, env, clear=True), \
                patch.object(github, 'API') as constructor, patch.object(remote, 'source_binding', return_value={}), \
                patch.object(remote, 'qualify') as write, patch.object(remote, 'qualify_denial') as deny, \
                patch('sys.stdout', new=io.StringIO()):
            api = constructor.return_value
            api.request.return_value = {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': 'b' * 40}}
            args = ['--revision', revision, '--output', str(Path(directory) / 'receipt.json')]
            for extra in ([], ['--denial-only']):
                self.assertEqual(remote.main(args + extra), 2)
                api.request.assert_called_once_with('GET', '/repos/' + remote.REPOSITORY + '/git/ref/heads/main')
                api.request.reset_mock()
            write.assert_not_called()
            deny.assert_not_called()

    def test_untrusted_cli_context_and_existing_output_fail_before_api(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'receipt.json'
            with patch.dict(os.environ, {}, clear=True), patch.object(github, 'API') as constructor, \
                    patch('sys.stdout', new=io.StringIO()):
                self.assertEqual(remote.main(['--revision', 'a' * 40, '--output', str(destination)]), 2)
                constructor.assert_not_called()
            self.assertFalse(destination.exists())
            destination.write_text('preserve')
            with self.assertRaises(remote.RemoteError):
                remote.prepare_output(destination)
            self.assertEqual(destination.read_text(), 'preserve')

    def test_symlinked_or_shared_output_parent_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual = root / 'actual'
            actual.mkdir()
            link = root / 'link'
            link.symlink_to(actual, target_is_directory=True)
            with self.assertRaises(remote.RemoteError):
                remote.prepare_output(link / 'receipt.json')
            actual.chmod(0o777)
            with self.assertRaises(remote.RemoteError):
                remote.prepare_output(actual / 'receipt.json')

    def test_invalid_names_context_and_repository_fail_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            api = NativeProvider(directory)
            for run, attempt, nonce in [('0', '1', 'a' * 32), ('1', '0', 'a' * 32),
                                        ('1/main', '1', 'a' * 32), ('1', '1', 'z' * 32)]:
                with self.subTest(run=run, attempt=attempt, nonce=nonce):
                    with self.assertRaises(remote.RemoteError):
                        remote.Session(api, run_id=run, run_attempt=attempt, nonce=nonce)
            self.assertEqual(api.mutations, [])
            original = api.request
            def changed(method, path, payload=None, **kwargs):
                value = original(method, path, payload, **kwargs)
                if path == '/repos/' + remote.REPOSITORY:
                    value['id'] += 1
                return value
            api.request = changed
            with self.assertRaises(remote.RemoteError):
                remote.Session(api, run_id='1', run_attempt='1', nonce='a' * 32)

    def test_mutations_never_retry_transient_transport_failures(self):
        class Opener:
            calls = 0
            def open(self, request, timeout):
                self.calls += 1
                raise urllib.error.HTTPError(request.full_url, 502, 'gateway', {}, io.BytesIO(b''))
        opener = Opener()
        api = github.API('synthetic-token', opener=opener)
        with patch('merge_conflict_github.time.sleep') as sleep:
            with self.assertRaises(github.TransportError):
                api.graphql_mutation('mutation($input:UpdateRefsInput!){updateRefs(input:$input){clientMutationId}}',
                                     {'input': {}})
        self.assertEqual(opener.calls, 1)
        sleep.assert_not_called()
        with self.assertRaises(github.TransportError):
            api.graphql('mutation{unexpected}', {})
        with self.assertRaises(github.TransportError):
            api.request('POST', '/graphql', {'query': 'mutation{unexpected}', 'variables': {}},
                        read_only_graphql=True)
        self.assertEqual(opener.calls, 1)


if __name__ == '__main__':
    unittest.main()
