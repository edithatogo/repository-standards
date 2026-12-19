#!/usr/bin/env python3
"""Qualify fixed synthetic ref transactions in the central repository only.

This is not a consumer publisher. No repository, branch, command, candidate or
model can be selected through the CLI. All mutation targets are two freshly
owned canary refs; the ordinary default branch and all PR branches are excluded.
"""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import time

import merge_conflict_canary as local
import merge_conflict_github as github
import merge_conflict_receive_pack as receive_pack
from merge_conflict_repair import propose_repair


REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
REPOSITORY_NODE_ID = 'R_kgDOTo_DoQ'
ZERO = '0' * 40
MUTATION = '''mutation($input: UpdateRefsInput!) {
  updateRefs(input: $input) { clientMutationId }
}'''
SOURCE_PATHS = tuple(sorted(set(local.SOURCE_PATHS) | {
    'scripts/merge_conflict_github.py', 'scripts/merge_conflict_controller.py',
    'scripts/merge_conflict_tree.py', 'scripts/merge_conflict_remote_transaction.py',
    'scripts/merge_conflict_receive_pack.py', 'tests/test_merge_conflict_receive_pack.py',
    'tests/test_merge_conflict_remote_transaction.py', 'tests/test_merge_conflict_github.py',
    'tests/test_merge_conflict_controller.py', 'tests/test_merge_conflict_remote_workflow_scope.py',
    '.github/workflows/conflict-transaction-qualification.yml',
}))


class RemoteError(ValueError):
    """Fixed diagnostics only; never response bodies, credentials or local paths."""


def require(condition, reason):
    if not condition:
        raise RemoteError(reason)


def oid(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{40}', value) is not None and value != ZERO


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def expected_oid_rejection(error, rows, observed):
    """Recognise only an explicit mismatch bound to this exact updateRefs call.

    GitHub documents atomic beforeOid semantics, but not a stable rejection
    envelope. This narrow diagnostic is a supported format, not a claim about
    live GitHub. Generic, untyped, permission and malformed failures remain
    unqualified even when the refs are unchanged. No response text is emitted.
    """
    if not isinstance(error, github.MutationResponseError):
        return False
    response = error.response
    if (type(response) is not dict or response.get('data') != {'updateRefs': None}
            or type(response.get('errors')) is not list or not 1 <= len(response['errors']) <= 2):
        return False
    messages = {
        f"cannot lock ref '{row['name']}': is at {observed[row['name']]} but expected {row['beforeOid']}"
        for row in rows if oid(observed.get(row['name'])) and oid(row['beforeOid'])
        and observed[row['name']] != row['beforeOid']
    }
    return bool(messages) and all(
        type(item) is dict and item.get('type') == 'UNPROCESSABLE'
        and item.get('path') == ['updateRefs'] and type(item.get('message')) is str
        and item['message'] in messages for item in response['errors'])


def rejection_diagnostic(error, rows, observed):
    """Retain only fixed vocabulary/shape and synthetic identifier roles."""
    def field_shape(root, key, expected):
        if type(root) is not dict:
            return 'parent_not_object'
        if key not in root:
            return 'missing'
        if root[key] is None:
            return 'null'
        if type(root[key]) is not expected:
            return 'wrong_type'
        if expected is str and len(root[key]) > 1024:
            return 'oversized'
        return 'expected'

    if not isinstance(error, github.MutationResponseError):
        return None
    stale = [row for row in rows if oid(observed.get(row['name']))
             and oid(row['beforeOid']) and observed[row['name']] != row['beforeOid']]
    if not stale:
        return None
    response = error.response
    data_shape = 'updateRefs_null' if (type(response) is dict and
                                      response.get('data') == {'updateRefs': None}) else 'other'
    errors = response.get('errors') if type(response) is dict else None
    result = {'data_shape': data_shape, 'error_count': min(len(errors), 2) if type(errors) is list else None,
              'error_count_exceeds_limit': type(errors) is list and len(errors) > 2, 'errors': [],
              'field_shapes': {'data': field_shape(response, 'data', dict),
                               'errors': field_shape(response, 'errors', list)},
              'error_field_shapes': []}
    if type(errors) is not list or not 1 <= len(errors) <= 2:
        return result
    roles = {}
    for index, row in enumerate(rows):
        for value, role in ((row['name'], 'REF'), (row['name'].removeprefix('refs/heads/'), 'REF'),
                            (row['beforeOid'], 'BEFORE'), (observed.get(row['name']), 'CURRENT'),
                            (row['afterOid'], 'TARGET')):
            if isinstance(value, str):
                roles.setdefault(value, f'{role}_{index}')
    words = set(('cannot lock ref reference refs is at but expected current oid actual update failed invalid '
                 'before after not match does the value of and must have already exists has been changed since '
                 'attempt new old sha head base found got unable stale mismatch refname object id fast forward '
                 'rejected error could be updated because a an to for was with in this that on no longer same as '
                 'references updating updatingref provided specified requested received given').split())
    punctuation = set("'\":,().[]=-")
    for item in errors:
        result['error_field_shapes'].append({key: field_shape(item, key, expected)
            for key, expected in (('type', str), ('path', list), ('message', str))})
        if type(item) is not dict:
            continue
        kind = item.get('type')
        message = item.get('message')
        tokens = []
        if isinstance(message, str) and len(message) <= 1024:
            # A full token must match known vocabulary or a synthetic identity;
            # no provider-owned substring is ever copied to the receipt.
            for token in re.findall(r'[A-Za-z0-9_./-]+|[^\s]', message)[:64]:
                tokens.append(roles.get(token, token.lower() if token.lower() in words or token in punctuation else '?'))
        result['errors'].append({'type': kind if kind in ('UNPROCESSABLE', 'FORBIDDEN', 'NOT_FOUND',
                                                         'BAD_USER_INPUT', 'INTERNAL', 'GRAPHQL_VALIDATION_FAILED') else 'other',
                                 'update_refs_path': item.get('path') == ['updateRefs'],
                                 'message_tokens': tokens})
    return result


def observe_mutation(read_refs, before, target, *, acknowledged, refusal, sleep, uncertain=False, not_applied=False):
    """Allow only bounded observation of a possible before/target projection."""
    after = read_refs()
    if not_applied:
        # Never adopt a foreign advance after a pre-send failure or rejection.
        return after, 'rejected' if after == before else 'indeterminate', 1
    observations = 1
    expect_projection = acknowledged or uncertain
    changed = after != before
    for delay in (1, 2, 4):
        if (target == before or after == target
                or refusal in ('graphql_expected_oid_mismatch', 'git_expected_oid_mismatch', 'graphql_forbidden')
                or (after == before and not changed and not expect_projection and refusal is not None)
                or set(after) != set(before)
                or any(after[name] not in (before[name], target[name]) for name in before)):
            break
        sleep(delay)
        after = read_refs()
        observations += 1
        changed = changed or after != before
    if after == before and not changed and not (expect_projection and target != before):
        outcome = 'rejected'
    elif after == target and target != before:
        outcome = 'applied'
    else:
        outcome = 'indeterminate'
    return after, outcome, observations


class Session:
    """One bounded namespace. A known object is not permission to target other refs."""

    transport = 'graphql_update_refs'
    mismatch = 'graphql_expected_oid_mismatch'

    def __init__(self, api, *, run_id, run_attempt, nonce):
        require(all(type(value) is str and re.fullmatch('[1-9][0-9]{0,19}', value)
                    for value in (run_id, run_attempt))
                and type(nonce) is str and re.fullmatch('[0-9a-f]{32}', nonce), 'invalid_run_identity')
        self.api, self.known, self.operations = api, {}, []
        self.unsettled = False
        self.work_deadline = time.monotonic() + 300
        if hasattr(api, 'deadline'):
            api.deadline = min(api.deadline, self.work_deadline + 60)
        self.prefix = '/repos/' + REPOSITORY
        namespace = f'refs/heads/automation/conflict-canary/{run_id}-{run_attempt}-{nonce}'
        self.base_ref, self.head_ref = namespace + '/base', namespace + '/head'
        repository = self.request('GET', self.prefix)
        require(type(repository) is dict and type(repository.get('id')) is int
                and repository['id'] == REPOSITORY_ID and repository.get('full_name') == REPOSITORY
                and repository.get('private') is False and repository.get('archived') is False
                and repository.get('default_branch') == 'main'
                and repository.get('node_id') == REPOSITORY_NODE_ID, 'repository_identity')
        self.repository_node = repository['node_id']
        self.expected_refs = {self.base_ref: None, self.head_ref: None}
        require(self.refs() == self.expected_refs, 'namespace_exists')

    def request(self, method, path, payload=None, *, cleanup=False):
        require(cleanup or (time.monotonic() < self.work_deadline
                           and self.api.calls < 140), 'canary_work_budget')
        return self.api.request(method, path, payload)

    def ref(self, name, *, cleanup=False):
        require(name in (self.base_ref, self.head_ref, 'refs/heads/main'), 'ref_scope')
        try:
            value = self.request('GET', self.prefix + '/git/ref/' + name[5:], cleanup=cleanup)
        except github.TransportError as error:
            if error.status == 404:
                return None
            raise
        require(type(value) is dict and value.get('ref') == name
                and type(value.get('object')) is dict
                and value['object'].get('type') == 'commit' and oid(value['object'].get('sha')), 'ref_identity')
        return value['object']['sha']

    def refs(self, *, cleanup=False):
        return {name: self.ref(name, cleanup=cleanup) for name in (self.base_ref, self.head_ref)}

    def commit(self, tree, parents, label):
        require(oid(tree) and type(parents) is list and len(parents) <= 2
                and all(parent in self.known for parent in parents), 'commit_context')
        actor = {'name': 'Synthetic fixture', 'email': 'fixture@example.invalid',
                 'date': '2026-01-01T00:00:00Z'}
        created = self.request('POST', self.prefix + '/git/commits', {
            'tree': tree, 'parents': parents, 'message': 'synthetic conflict transaction ' + label,
            'author': actor, 'committer': actor})
        require(type(created) is dict and oid(created.get('sha')), 'commit_identity')
        value = self.request('GET', self.prefix + '/git/commits/' + created['sha'])
        require(type(value) is dict and value.get('sha') == created['sha']
                and type(value.get('tree')) is dict and value['tree'].get('sha') == tree
                and type(value.get('parents')) is list
                and all(type(row) is dict for row in value['parents'])
                and [row.get('sha') for row in value['parents']] == parents, 'commit_identity')
        self.known[value['sha']] = {'tree': tree, 'parents': parents}
        return value['sha']

    def tree(self, contents):
        require(type(contents) is dict and set(contents) == {'state.json', 'head-only.txt', 'base-only.txt'}
                and all(type(value) is str and len(value.encode()) <= 4096 for value in contents.values()),
                'fixture_inventory')
        entries, raw_tree = [], bytearray()
        for path, text in sorted(contents.items()):
            raw = text.encode()
            expected = object_id('blob', raw)
            blob = self.request('POST', self.prefix + '/git/blobs',
                                {'encoding': 'base64', 'content': base64.b64encode(raw).decode()})
            require(type(blob) is dict and blob.get('sha') == expected, 'blob_identity')
            read = self.request('GET', self.prefix + '/git/blobs/' + expected)
            require(type(read) is dict and read.get('sha') == expected
                    and type(read.get('size')) is int and read['size'] == len(raw)
                    and read.get('encoding') == 'base64' and type(read.get('content')) is str
                    and len(read['content']) <= 8192, 'blob_identity')
            try:
                decoded = base64.b64decode(''.join(read['content'].split()), validate=True)
            except ValueError:
                raise RemoteError('blob_identity') from None
            require(decoded == raw, 'blob_content')
            entries.append({'path': path, 'mode': '100644', 'type': 'blob', 'sha': expected})
            raw_tree.extend(b'100644 ' + path.encode() + b'\0' + bytes.fromhex(expected))
        expected = object_id('tree', bytes(raw_tree))
        made = self.request('POST', self.prefix + '/git/trees', {'tree': entries})
        require(type(made) is dict and made.get('sha') == expected, 'tree_identity')
        observed = self.request('GET', self.prefix + '/git/trees/' + expected)
        require(type(observed) is dict and observed.get('sha') == expected
                and observed.get('truncated') is False and type(observed.get('tree')) is list
                and len(observed['tree']) == len(entries)
                and all(type(row) is dict for row in observed['tree'])
                and [{key: row.get(key) for key in ('path', 'mode', 'type', 'sha')}
                     for row in observed['tree']] == entries, 'tree_inventory')
        return expected

    def fixture(self):
        result = {}
        for phase in ('ancestor', 'head', 'base'):
            tree = self.tree({'state.json': local.FIXTURE[phase], **local.NONCONFLICTING_FIXTURE[phase]})
            result[phase] = self.commit(tree, [] if phase == 'ancestor' else [result['ancestor']], phase)
        proposal = propose_repair(path='state.json', allowed_paths=['state.json'],
                                  **{key: value.encode() for key, value in local.FIXTURE.items()})
        require(proposal['disposition'] == 'candidate', 'fixture_proposal')
        contents = {'state.json': proposal['candidate']['content'], 'head-only.txt': 'head-side change\n',
                    'base-only.txt': 'base-side change\n'}
        value = json.loads(contents['state.json'])
        require(type(value) is dict and set(value) == {'alpha', 'beta'}
                and all(type(value[key]) is int for key in value) and value == {'alpha': 1, 'beta': 2},
                'fixture_intents')
        result['candidate'] = self.commit(self.tree(contents), [result['head'], result['base']], 'candidate')
        result['compensation'] = self.commit(self.known[result['head']]['tree'],
                                              [result['candidate']], 'forward compensation')
        result['later_head'] = self.commit(self.known[result['candidate']]['tree'],
                                           [result['compensation']], 'later head')
        result['later_base'] = self.commit(self.known[result['base']]['tree'], [result['base']], 'later base')
        result['stale_base_target'] = self.commit(self.known[result['candidate']]['tree'],
                                                 [result['later_head'], result['base']], 'stale base target')
        return result

    def send(self, rows, before, identifier, cleanup):
        value = self.api.graphql_mutation(MUTATION, {'input': {
            'repositoryId': self.repository_node, 'refUpdates': rows, 'clientMutationId': identifier}})
        return (type(value) is dict and type(value.get('updateRefs')) is dict
                and value['updateRefs'].get('clientMutationId') == identifier)

    def change(self, updates, *, discard_response=False, cleanup=False):
        require(type(updates) is list and 1 <= len(updates) <= 2
                and len({row[0] for row in updates}) == len(updates), 'transaction_shape')
        rows = []
        for name, before, after in updates:
            require(name in (self.base_ref, self.head_ref)
                    and (before == ZERO or before in self.known)
                    and (after == ZERO or after in self.known)
                    and (before != ZERO or after != ZERO), 'transaction_scope')
            require(before == ZERO or after == ZERO or before == after
                    or before in self.known[after]['parents'], 'nonforward_transaction')
            rows.append({'name': name, 'beforeOid': before, 'afterOid': after, 'force': False})
        before = self.refs(cleanup=cleanup)
        require(before == self.expected_refs, 'owned_refs_changed')
        target = dict(before)
        target.update({row['name']: None if row['afterOid'] == ZERO else row['afterOid'] for row in rows})
        identifier = hashlib.sha256(github.canonical(rows)).hexdigest()
        acknowledged, refusal, refusal_status = False, None, None
        refusal_status_origin, observed_http_status, github_request_id = None, None, None
        diagnostic, uncertain, not_applied = None, False, False
        git_failure, cleanup_only = False, False
        # Only positive transitions start with a current lease. A stale
        # command can succeed if another writer restores its old OID after
        # discovery. Even two acknowledgements cannot confer ownership then.
        stale_post = self.transport == 'git_receive_pack_atomic' and any(
            row['beforeOid'] != (before[row['name']] or ZERO) for row in rows)
        require(cleanup or (time.monotonic() < self.work_deadline and self.api.calls < 140),
                'canary_work_budget')
        self.unsettled = True
        try:
            acknowledged = self.send(rows, before, identifier, cleanup) and not discard_response
        except github.ControllerError as error:
            # A rejected/unknown response never causes another mutation attempt.
            # This includes invalid JSON after an applied mutation. Native refs,
            # including the guarded base, determine the next state.
            refusal = ('git_expected_oid_mismatch' if isinstance(error, receive_pack.Mismatch)
                       else 'graphql_expected_oid_mismatch' if expected_oid_rejection(error, rows, before)
                       else 'graphql_forbidden' if str(error) == 'graphql_forbidden'
                       else 'transport_or_provider_refusal')
            status = error.status if isinstance(error, github.TransportError) else None
            refusal_status = status if type(status) is int and 100 <= status <= 599 else None
            if isinstance(error, github.TransportError):
                observed_http_status = error.observed_http_status
                github_request_id = error.github_request_id
            # GraphQL FORBIDDEN keeps its semantic status for denial proof.
            # Actual HTTP status and the bounded native request ID are separate
            # observations; neither supplies a missing rejection predicate.
            refusal_status_origin = 'unavailable'
            if self.transport == 'git_receive_pack_atomic':
                git_failure = True
                sent = (isinstance(error, receive_pack.ProtocolError)
                        and error.diagnostic['phase'] in ('post', 'report'))
                if sent and not error.rejected:
                    uncertain = not stale_post
                    cleanup_only = uncertain and error.cleanup_only
                else:
                    # Never sent, or explicit negative status for both refs.
                    not_applied = True
                    stale_post = False
            if isinstance(error, receive_pack.ProtocolError):
                diagnostic = error.diagnostic
                if observed_http_status is not None:
                    refusal_status_origin = ('transport_http_error' if observed_http_status >= 400
                                             else 'transport_http_response')
            elif isinstance(error, github.MutationResponseError) and observed_http_status is not None:
                refusal_status_origin = 'transport_http_response'
            elif isinstance(error, github.TransportError) and str(error) == 'graphql_forbidden':
                refusal_status_origin = 'adapter_assigned'
            elif (isinstance(error, github.TransportError)
                  and str(error) in ('api_unavailable', 'api_rate_limited')
                  and refusal_status is not None and 400 <= refusal_status <= 599):
                refusal_status_origin = 'transport_http_error'
            if refusal == 'transport_or_provider_refusal' and diagnostic is None:
                diagnostic = rejection_diagnostic(error, rows, before)
        after, outcome, observations = observe_mutation(
            lambda: self.refs(cleanup=cleanup), before, target,
            acknowledged=acknowledged, refusal=refusal, sleep=time.sleep, uncertain=uncertain, not_applied=not_applied)
        # Native readback alone cannot distinguish a lost POST from a
        # concurrent writer moving the ref to the same deterministic OID.
        # The controlled lost-ack probe discards only a verified success.
        if stale_post or (git_failure and outcome == 'applied' and not cleanup_only):
            outcome = 'indeterminate'
        self.operations.append({'operation_sha256': identifier, 'outcome': outcome,
                                'response_acknowledged': acknowledged,
                                'refusal': refusal, 'refusal_status': refusal_status,
                                'refusal_status_origin': refusal_status_origin,
                                'observed_http_status': observed_http_status,
                                'github_request_id': github_request_id,
                                'response_discarded_for_test': discard_response,
                                'readback_observations': observations,
                                'rejection_diagnostic': diagnostic,
                                'ref_updates': rows})
        require(outcome != 'indeterminate', 'unexpected_remote_refs')
        self.expected_refs = after
        self.unsettled = False
        require(not cleanup_only, 'git_report_unverified')
        return outcome, acknowledged

    def rejected_precondition(self, base, head, target):
        outcome = self.transaction(base, head, target)
        return (outcome == ('rejected', False)
                and self.operations[-1]['refusal'] == self.mismatch)

    def create(self, base, head):
        return self.change([(self.base_ref, ZERO, base), (self.head_ref, ZERO, head)])

    def transaction(self, base, head, target, *, discard_response=False):
        require(target in self.known and self.known[target]['parents'] in ([head], [head, base]),
                'transaction_parents')
        return self.change([(self.base_ref, base, base), (self.head_ref, head, target)],
                           discard_response=discard_response)

    def cleanup(self):
        require(not self.unsettled, 'unsettled_mutation')
        current = self.refs(cleanup=True)
        require(current == self.expected_refs, 'foreign_ref_retained')
        changes = [(name, value, ZERO) for name, value in current.items() if value is not None]
        if changes:
            outcome, _ = self.change(changes, cleanup=True)
            require(outcome == 'applied', 'cleanup_refused')
        require(all(value is None for value in self.refs(cleanup=True).values()), 'cleanup_incomplete')
        return True


class AtomicSession(Session):
    """All fixture ref commands use one protocol; no retry through GraphQL."""

    transport = 'git_receive_pack_atomic'
    mismatch = 'git_expected_oid_mismatch'

    def send(self, rows, before, identifier, cleanup):
        return receive_pack.push(self.api, rows, before, deadline=self.work_deadline, cleanup=cleanup)


def report(mode, run_id, run_attempt):
    return {'schema_version': 1, 'scope': 'central_synthetic_remote_refs', 'mode': mode,
            'repository': REPOSITORY, 'run_id': run_id, 'run_attempt': run_attempt,
            'passed': False, 'failure': None, 'checks': {}, 'cleanup_verified': False,
            'cleanup_failure': None,
            'remote_ref_transaction_verified': False, 'remote_app_writer_verified': False,
            'consumer_suite_verified': False, 'evidence_authenticated': False,
            'model_inference_executed': False, 'write_authorized': False, 'merge_authorized': False}


def qualify(api, *, run_id, run_attempt, nonce, session_type=AtomicSession):
    result, session = report('write_canary', run_id, run_attempt), None
    result['transport'] = session_type.transport
    def check(name, value):
        result['checks'][name] = bool(value)
        require(value, name)
    try:
        session = session_type(api, run_id=run_id, run_attempt=run_attempt, nonce=nonce)
        fixture = session.fixture()
        result['fixture_commits'] = fixture
        result['fixture_refs'] = [session.base_ref, session.head_ref]
        check('fresh_namespace_created', session.create(fixture['base'], fixture['head'])[0] == 'applied')
        check('candidate_applied_atomically', session.transaction(fixture['base'], fixture['head'],
                                                                fixture['candidate'])[0] == 'applied')
        check('repeat_apply_rejected', session.rejected_precondition(
            fixture['base'], fixture['head'], fixture['candidate']))
        check('forward_compensation_and_lost_response_reconciled',
              session.transaction(fixture['base'], fixture['candidate'], fixture['compensation'],
                                  discard_response=True) == ('applied', False))
        check('compensation_restores_original_tree',
              session.known[fixture['compensation']]['tree'] == session.known[fixture['head']]['tree'])
        check('later_head_applied', session.transaction(fixture['base'], fixture['compensation'],
                                                       fixture['later_head'])[0] == 'applied')
        check('stale_compensation_rejected', session.rejected_precondition(
            fixture['base'], fixture['candidate'], fixture['compensation']))
        check('owned_base_advanced', session.change([
            (session.base_ref, fixture['base'], fixture['later_base']),
            (session.head_ref, fixture['later_head'], fixture['later_head'])])[0] == 'applied')
        check('stale_base_rejected_atomically', session.rejected_precondition(
            fixture['base'], fixture['later_head'], fixture['stale_base_target']))
        check('no_default_or_pr_ref_targeted', all(row['name'] in (session.base_ref, session.head_ref)
              and row['force'] is False for op in session.operations for row in op['ref_updates']))
    except (RemoteError, github.ControllerError) as error:
        result['failure'] = str(error) if type(error) is RemoteError else 'remote_transport_refused'
    except (ValueError, TypeError, KeyError, OSError):
        result['failure'] = 'remote_canary_failed'
    finally:
        if session is not None:
            try:
                result['cleanup_verified'] = session.cleanup()
            except (RemoteError, github.ControllerError, ValueError, TypeError, KeyError, OSError):
                result['cleanup_failure'] = 'owned_cleanup_incomplete'
                result['failure'] = result['failure'] or result['cleanup_failure']
            result['operations'] = session.operations
    result['passed'] = result['failure'] is None and result['cleanup_verified'] and bool(result['checks'])
    result['remote_ref_transaction_verified'] = result['passed']
    result['api_requests'] = api.calls
    return result


def graphql_denial(api, *, run_id, run_attempt, nonce):
    result, session = report('read_token_denial', run_id, run_attempt), None
    result['transport'] = Session.transport
    try:
        session = Session(api, run_id=run_id, run_attempt=run_attempt, nonce=nonce)
        # The read-token probe may reference the already readable main commit;
        # it can never target main. Unexpected success fails and is cleaned up.
        source = session.ref('refs/heads/main')
        require(oid(source), 'source_ref_unavailable')
        session.known[source] = {'tree': None, 'parents': []}
        result['fixture_refs'] = [session.base_ref, session.head_ref]
        outcome, acknowledged = session.change([(session.head_ref, ZERO, source)])
        require(outcome == 'rejected' and acknowledged is False
                and session.operations[-1]['refusal'] == 'graphql_forbidden'
                and session.operations[-1]['refusal_status'] == 403, 'read_token_denial_unproven')
        result['checks']['read_token_ref_write_refused'] = True
    except (RemoteError, github.ControllerError) as error:
        result['failure'] = str(error) if type(error) is RemoteError else 'remote_transport_refused'
    except (ValueError, TypeError, KeyError, OSError):
        result['failure'] = 'denial_canary_failed'
    finally:
        if session is not None:
            try:
                result['cleanup_verified'] = session.cleanup()
            except (RemoteError, github.ControllerError, ValueError, TypeError, KeyError, OSError):
                result['cleanup_failure'] = 'owned_cleanup_incomplete'
                result['failure'] = result['failure'] or result['cleanup_failure']
            result['operations'] = session.operations
    result['passed'] = result['failure'] is None and result['cleanup_verified'] and bool(result['checks'])
    result['api_requests'] = api.calls
    return result


def qualify_denial(api, *, run_id, run_attempt, nonce):
    result = graphql_denial(api, run_id=run_id, run_attempt=run_attempt, nonce=nonce)
    if result['passed']:
        discovery = receive_pack.discovery_denial(api)
        result['git_discovery'] = discovery
        result['checks']['git_receive_pack_access_refused'] = discovery['refused']
        result['api_requests'] = api.calls
        if not discovery['refused']:
            result.update(passed=False, failure='git_read_token_denial_unproven')
    return result


def source_binding(revision):
    root = Path(__file__).resolve().parents[1]
    require(oid(revision), 'immutable_source_required')
    manifest = {}
    for name in SOURCE_PATHS:
        raw = (root / name).read_bytes()
        value = subprocess.run(['git', '-C', str(root), 'show', revision + ':' + name],
                               capture_output=True, timeout=15, env=local._environment())
        require(value.returncode == 0 and value.stdout == raw, 'source_binding_failed')
        manifest[name] = hashlib.sha256(raw).hexdigest()
    return manifest


def prepare_output(path):
    """Refuse an unusable evidence destination before any remote mutation."""
    root = Path(__file__).resolve().parents[1]
    require(path.is_absolute() and path.parent.resolve() == path.parent
            and not path.is_relative_to(root), 'unsafe_output')
    parent = path.parent.lstat()
    require(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid()
            and not parent.st_mode & 0o022, 'unsafe_output')
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise RemoteError('output_exists')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--denial-only', action='store_true')
    args = parser.parse_args(argv)
    try:
        prepare_output(args.output)
        number = os.environ.get('GITHUB_RUN_NUMBER', '')
        require(os.environ.get('GITHUB_ACTIONS') == 'true'
                and os.environ.get('GITHUB_REPOSITORY') == REPOSITORY
                and os.environ.get('GITHUB_REPOSITORY_ID') == str(REPOSITORY_ID)
                and os.environ.get('GITHUB_REF') == 'refs/heads/main'
                and os.environ.get('GITHUB_WORKFLOW_REF') == REPOSITORY
                + '/.github/workflows/conflict-transaction-qualification.yml@refs/heads/main'
                and os.environ.get('GITHUB_SHA') == args.revision
                and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
                and os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
                and re.fullmatch('[1-9][0-9]*', number)
                and os.environ.get('F03_TRANSACTION_PIN') == f'{args.revision}:{number}', 'trusted_main_required')
        before = source_binding(args.revision)
        api = github.API(os.environ.get('GH_TOKEN', ''))
        ref = api.request('GET', '/repos/' + REPOSITORY + '/git/ref/heads/main')
        require(type(ref) is dict and ref.get('ref') == 'refs/heads/main'
                and type(ref.get('object')) is dict and ref['object'].get('type') == 'commit'
                and ref['object'].get('sha') == args.revision, 'trusted_main_required')
        function = qualify_denial if args.denial_only else qualify
        result = function(api, run_id=os.environ.get('GITHUB_RUN_ID'),
                          run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'), nonce=secrets.token_hex(16))
        result['source_revision'] = args.revision
        result['source_sha256'] = before
        try:
            result['source_binding_verified_after'] = source_binding(args.revision) == before
        except (RemoteError, OSError, subprocess.SubprocessError):
            result['source_binding_verified_after'] = False
        if not result['source_binding_verified_after']:
            result.update(passed=False, remote_ref_transaction_verified=False, failure='source_binding_failed')
        local.save_report(args.output, result)
        print(json.dumps({'passed': result['passed'], 'scope': result['scope'], 'mode': result['mode']}))
        return 0 if result['passed'] else 2
    except (RemoteError, github.ControllerError, OSError, ValueError, subprocess.SubprocessError):
        print(json.dumps({'passed': False, 'failure': 'remote_qualification_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
