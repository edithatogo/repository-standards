"""Bounded conflict reconciliation, independent of events and transport.

Events are wakeups. Provider identities, not an event's apparent success, select
work. This module prepares proposals; it never grants a remote write or a merge.
"""

import hashlib
import json
import re
from datetime import datetime


SCHEMA = 1  # Default creation and legacy publication remain schema 1.
CONTINUATION_SCHEMA = 2
FAIR_PREPARATION_SCHEMA = 3
MAX_CHECKPOINT_REPOSITORIES = 1000
MAX_PASSES = 3
MAX_ATTEMPTS = 2
MAX_ITEMS = 10000
MAX_SERVICE_TICKET = 2**63 - 1
HOLD_LABELS = frozenset({'hold', 'do-not-merge', 'manual-review', 'scientific-hold'})
TERMINAL = frozenset({'candidate_ready', 'agent_required', 'held', 'clear'})
PREPARED = frozenset({'candidate_ready', 'agent_required', 'held'})
SHA = re.compile(r'[0-9a-f]{40}\Z')
SLUG = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z')


class ControllerError(ValueError):
    """Fixed diagnostic, without source, provider responses or credentials."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_sha(value):
    if type(value) is not str or not SHA.fullmatch(value):
        raise ControllerError('invalid_revision')
    return value


def require_repo(value):
    if type(value) is not str or not SLUG.fullmatch(value) or value.split('/')[1] in ('.', '..'):
        raise ControllerError('invalid_repository')
    return value


def _positive(value):
    if type(value) is not int or value < 1:
        raise ControllerError('invalid_provider_identity')
    return value


def normalize(repository, pr):
    """Accept GraphQL metadata; resolve the live base Ref, not baseRefOid.

    GitHub's PR baseRefOid can lag the target branch. Both identities are retained
    so a scanner cannot accidentally treat an old base as current acceptance.
    """
    try:
        labels = pr['labels']
        label_names = {item['name'].casefold() for item in labels['nodes']}
        base_ref = pr['baseRef']
        head_ref = pr['headRef']
        head_repo = pr['headRepository']
        if (type(pr['isDraft']) is not bool or type(repository['isPrivate']) is not bool
                or type(repository['isArchived']) is not bool
                or type(labels['pageInfo']['hasNextPage']) is not bool):
            raise ControllerError('invalid_provider_metadata')
        name = base_ref['name']
        if (type(name) is not str or not 1 <= len(name) <= 255
                or any(ord(char) < 32 for char in name)):
            raise ControllerError('invalid_branch')
        head = require_sha(pr['headRefOid'])
        live_head = require_sha(head_ref['target']['oid'])
        return {
            'repository': require_repo(repository['nameWithOwner']),
            'repository_id': _positive(repository['databaseId']),
            'private': repository['isPrivate'], 'archived': repository['isArchived'],
            'number': _positive(pr['number']), 'head_sha': head,
            'head_ref_sha': live_head,
            'head_repository_id': _positive(head_repo['databaseId']),
            'pr_base_sha': require_sha(pr['baseRefOid']),
            'base_sha': require_sha(base_ref['target']['oid']), 'base_ref': name,
            'draft': pr['isDraft'], 'hold_label': bool(label_names & HOLD_LABELS),
            'labels_incomplete': labels['pageInfo']['hasNextPage'],
            'mergeable': pr['mergeable'], 'merge_state': pr['mergeStateStatus'],
            'review_decision': pr.get('reviewDecision'),
        }
    except (KeyError, TypeError, AttributeError):
        raise ControllerError('incomplete_provider_metadata') from None


def _conflict_classification(snapshot):
    """Describe the observed current pair independently of permission to repair."""
    if (snapshot['head_sha'] != snapshot['head_ref_sha']
            or snapshot['mergeable'] == 'UNKNOWN' or snapshot['merge_state'] == 'UNKNOWN'):
        return 'unknown'
    if snapshot['mergeable'] == 'CONFLICTING' and snapshot['merge_state'] == 'DIRTY':
        classification = 'conflict'
    elif (snapshot['mergeable'] == 'MERGEABLE'
          and snapshot['merge_state'] in ('BEHIND', 'BLOCKED', 'CLEAN', 'DRAFT', 'HAS_HOOKS', 'UNSTABLE')):
        classification = 'clear'
    else:
        return 'unknown'
    # A conflict reported against an older provider base is no more conclusive
    # about the live target than a clean result against that older base.
    return ('current_base_check_required' if snapshot['pr_base_sha'] != snapshot['base_sha']
            else classification)


def disposition(snapshot):
    for field, code in (('archived', 'archived'), ('draft', 'draft'),
                        ('hold_label', 'explicit_hold'), ('labels_incomplete', 'incomplete_labels')):
        if snapshot[field]:
            return 'held', code
    if snapshot['head_repository_id'] != snapshot['repository_id']:
        return 'held', 'fork_requires_owner_route'
    if snapshot['head_sha'] != snapshot['head_ref_sha']:
        return 'held', 'head_metadata_stale'
    if snapshot['review_decision'] == 'CHANGES_REQUESTED':
        return 'held', 'changes_requested'
    if snapshot['mergeable'] == 'UNKNOWN' or snapshot['merge_state'] == 'UNKNOWN':
        return 'deferred', 'mergeability_unknown'
    classification = _conflict_classification(snapshot)
    if classification == 'current_base_check_required':
        return 'prepare', 'live_base_requires_native_check'
    if classification == 'conflict':
        return 'prepare', None
    if classification == 'clear':
        return 'clear', None
    return 'deferred', 'provider_state_inconsistent'


def detection(snapshot, policy_digest):
    """Source-free detection and planned action; no state or transport dependency.

    Clear means no conflict reported for this current pair, not passing checks
    or merge authority. A completed detection pass may include unknown answers.
    """
    classification = _conflict_classification(snapshot)
    status, reason = disposition(snapshot)
    action = {'held': 'hold', 'deferred': 'refresh_metadata', 'clear': 'none'}.get(status)
    if status == 'prepare':
        action = ('confirm_current_base' if classification == 'current_base_check_required'
                  else 'deterministic_prepare')
    return {field: snapshot[field] for field in (
        'repository', 'repository_id', 'number', 'head_repository_id',
        'head_sha', 'base_sha', 'base_ref', 'pr_base_sha')} | {
            'operation_key': operation_key(snapshot, policy_digest),
            'classification': classification, 'repair_disposition': status,
            'repair_reason': reason, 'next_action': action}


def operation_key(snapshot, policy_digest):
    if type(policy_digest) is not str or not re.fullmatch(r'[0-9a-f]{64}', policy_digest):
        raise ControllerError('invalid_policy_identity')
    return digest({field: snapshot[field] for field in (
        'repository_id', 'number', 'head_repository_id', 'head_sha', 'base_sha', 'base_ref')}
        | {'policy_sha256': policy_digest})


def empty_state():
    return {'schema_version': SCHEMA, 'items': {}}


def _checkpoint_ref(value):
    return (type(value) is str
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}', value) is not None
            and '..' not in value and not value.endswith(('.', '/'))
            and all(part and not part.startswith('.') and not part.endswith('.lock')
                    for part in value.split('/')))


def validate_continuation(value):
    """Validate a populated public-subject checkpoint, not its provenance.

    The reader can preserve this format. Live inventory/ref revalidation,
    checkpoint construction and schema-changing publication are separate gates.
    """
    if (type(value) is not dict
            or set(value) != {'collector_sha256', 'policy_sha256', 'last_repository_id', 'repositories'}
            or any(type(value[key]) is not str or not re.fullmatch(r'[0-9a-f]{64}', value[key])
                   for key in ('collector_sha256', 'policy_sha256'))
            or type(value['last_repository_id']) is not int
            or not 1 <= value['last_repository_id'] < 2**63
            or type(value['repositories']) is not list
            or not 1 <= len(value['repositories']) <= MAX_CHECKPOINT_REPOSITORIES):
        raise ControllerError('invalid_continuation')
    ids, names = set(), set()
    for row in value['repositories']:
        if (type(row) is not dict
                or set(row) != {'repository_id', 'repository', 'inventory_sha256',
                                'observed_at', 'last_subject'}
                or type(row['repository_id']) is not int
                or not 1 <= row['repository_id'] < 2**63
                or row['repository_id'] in ids
                or type(row['inventory_sha256']) is not str
                or not re.fullmatch(r'[0-9a-f]{64}', row['inventory_sha256'])
                or type(row['observed_at']) is not str
                or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z',
                                    row['observed_at'])):
            raise ControllerError('invalid_continuation')
        name = require_repo(row['repository']).casefold()
        if name.split('/')[0] != 'edithatogo' or name in names:
            raise ControllerError('invalid_continuation')
        try:
            datetime.strptime(row['observed_at'], '%Y-%m-%dT%H:%M:%SZ')
        except ValueError:
            raise ControllerError('invalid_continuation') from None
        subject = row['last_subject']
        if (type(subject) is not dict
                or set(subject) != {'kind', 'number', 'ref', 'head_sha', 'base_ref', 'base_sha'}
                or subject['kind'] not in ('branch', 'pr')
                or not _checkpoint_ref(subject['ref'])):
            raise ControllerError('invalid_continuation')
        require_sha(subject['head_sha'])
        if subject['kind'] == 'pr':
            if (type(subject['number']) is not int or not 1 <= subject['number'] < 2**63
                    or not _checkpoint_ref(subject['base_ref'])):
                raise ControllerError('invalid_continuation')
            require_sha(subject['base_sha'])
        elif any(subject[key] is not None for key in ('number', 'base_ref', 'base_sha')):
            raise ControllerError('invalid_continuation')
        ids.add(row['repository_id'])
        names.add(name)
    if value['last_repository_id'] not in ids:
        raise ControllerError('invalid_continuation')
    return value


def validate_state(value):
    if (type(value) is not dict or type(value.get('schema_version')) is not int
            or value['schema_version'] not in (SCHEMA, CONTINUATION_SCHEMA, FAIR_PREPARATION_SCHEMA)
            or type(value.get('items')) is not dict or len(value['items']) > MAX_ITEMS):
        raise ControllerError('invalid_queue')
    required = {'schema_version', 'items'}
    if value['schema_version'] == CONTINUATION_SCHEMA:
        required.add('continuation')
    elif value['schema_version'] == FAIR_PREPARATION_SCHEMA:
        required.add('preparation_queue')
        if 'continuation' in value:
            required.add('continuation')
    if set(value) != required:
        raise ControllerError('invalid_queue')
    if 'continuation' in value:
        validate_continuation(value['continuation'])
    if value['schema_version'] == FAIR_PREPARATION_SCHEMA:
        validate_preparation_queue(value['preparation_queue'])
    for key, item in value['items'].items():
        required = {'snapshot', 'status', 'reason', 'attempts', 'fingerprints', 'policy_sha256'}
        if (type(key) is not str or not re.fullmatch(r'[0-9a-f]{64}', key)
                or type(item) is not dict
                or not required <= set(item) <= required | {'prepared_result'}
                or type(item['attempts']) is not int or not 0 <= item['attempts'] <= MAX_ATTEMPTS
                or item['status'] not in TERMINAL | {'deferred', 'superseded'}
                or type(item['fingerprints']) is not list or len(item['fingerprints']) > MAX_ATTEMPTS
                or any(type(x) is not str or not re.fullmatch(r'[0-9a-f]{64}', x)
                       for x in item['fingerprints'])):
            raise ControllerError('invalid_queue')
        if 'prepared_result' in item:
            result = item['prepared_result']
            if (type(result) is not dict or set(result) != {'status', 'reason'}
                    or type(result['status']) is not str or result['status'] not in PREPARED
                    or type(result['reason']) is not str or not 1 <= len(result['reason']) <= 128
                    or not item['attempts']
                    or (result['status'] == 'candidate_ready' and
                        (result['reason'] != 'consumer_verification_required' or not item['fingerprints']))
                    or (result['status'] == 'agent_required' and result['reason'] != 'qualified_agent_required')):
                raise ControllerError('invalid_queue')
        snap = item['snapshot']
        try:
            require_repo(snap['repository'])
            for field in ('head_sha', 'head_ref_sha', 'base_sha', 'pr_base_sha'):
                require_sha(snap[field])
            for field in ('repository_id', 'head_repository_id', 'number'):
                _positive(snap[field])
            if type(snap['private']) is not bool or key != operation_key(snap, item['policy_sha256']):
                raise ControllerError('invalid_queue')
        except (KeyError, TypeError):
            raise ControllerError('invalid_queue') from None
    return value


def rollout_priority(repository):
    """Conflict detection includes held/draft PRs; repair eligibility is separate."""
    prs = repository.get('observations', [])
    conflict = any(row['mergeable'] == 'CONFLICTING' and row['merge_state'] == 'DIRTY' for row in prs)
    return (0 if conflict else 1 if prs else 2, repository['nameWithOwner'].casefold())


def validate_preparation_queue(value):
    """Validate scheduling metadata, never eligibility or execution authority."""
    if (type(value) is not dict or set(value) != {'next_ticket', 'repositories'}
            or type(value['next_ticket']) is not int
            or not 1 <= value['next_ticket'] <= MAX_SERVICE_TICKET
            or type(value['repositories']) is not list
            or len(value['repositories']) > MAX_CHECKPOINT_REPOSITORIES):
        raise ControllerError('invalid_preparation_queue')
    ids, tickets, subjects = set(), set(), 0

    def ticket(row):
        number = row.get('ticket')
        if (type(number) is not int or not 1 <= number < value['next_ticket']
                or number in tickets):
            raise ControllerError('invalid_preparation_queue')
        tickets.add(number)

    for row in value['repositories']:
        if (type(row) is not dict or set(row) != {'repository_id', 'ticket', 'subjects'}
                or type(row['repository_id']) is not int
                or not 1 <= row['repository_id'] < 2**63 or row['repository_id'] in ids
                or type(row['subjects']) is not list or not row['subjects']):
            raise ControllerError('invalid_preparation_queue')
        ids.add(row['repository_id'])
        ticket(row)
        numbers = set()
        for subject in row['subjects']:
            if (type(subject) is not dict or set(subject) != {'number', 'ticket'}
                    or type(subject['number']) is not int
                    or not 1 <= subject['number'] < 2**63 or subject['number'] in numbers):
                raise ControllerError('invalid_preparation_queue')
            numbers.add(subject['number'])
            ticket(subject)
        subjects += len(row['subjects'])
        if subjects > MAX_ITEMS:
            raise ControllerError('invalid_preparation_queue')
    return value


def _service_ticket(queue):
    if queue['next_ticket'] >= MAX_SERVICE_TICKET:
        raise ControllerError('preparation_ticket_budget')
    ticket = queue['next_ticket']
    queue['next_ticket'] += 1
    return ticket


def _preparation_pending(snapshot, state, policy_digest):
    status, _ = disposition(snapshot)
    if status == 'deferred':
        return True
    if status != 'prepare':
        return False
    previous = state['items'].get(operation_key(snapshot, policy_digest))
    return not (previous and (previous['attempts'] >= MAX_ATTEMPTS
                or 'prepared_result' in previous
                or (previous['status'] in TERMINAL
                    and disposition(previous['snapshot'])[0] == 'prepare')))


def fair_preparation_plan(repositories, state, policy_digest):
    """Keep waiting tickets through head churn; append arrivals behind them.

    The caller supplies complete current observations and persists the returned
    queue with its existing attempt ledger. This is a two-level FIFO: successful
    invocation of a preparer moves that repository and PR to their tails. A
    skipped run, held metadata or a capacity refusal does not count as service.
    Pure numeric ring cursors can starve work when arrivals continually postpone
    wraparound; tickets preserve the waiting order independently of new IDs.
    """
    validate_state(state)
    prior = state.get('preparation_queue', {'next_ticket': 1, 'repositories': []})
    queue = {'next_ticket': prior['next_ticket'], 'repositories': []}
    previous = {row['repository_id']: row for row in prior['repositories']}
    reordered, current_ids = {}, set()
    for repo in sorted(repositories, key=rollout_priority):
        identity = repo['databaseId']
        if identity in current_ids:
            raise ControllerError('duplicate_preparation_repository')
        current_ids.add(identity)
        observations = sorted(repo['observations'], key=lambda row: (
            row['mergeable'] != 'CONFLICTING', row['number']))
        eligible = ([] if repo['isArchived'] else [row for row in observations
                    if _preparation_pending(row, state, policy_digest)])
        if not eligible:
            reordered[identity] = dict(repo, observations=observations)
            continue
        old = previous.get(identity)
        row = {'repository_id': identity,
               'ticket': old['ticket'] if old else _service_ticket(queue), 'subjects': []}
        old_subjects = {subject['number']: subject for subject in old['subjects']} if old else {}
        by_number = {snapshot['number']: snapshot for snapshot in eligible}
        if len(by_number) != len(eligible):
            raise ControllerError('duplicate_preparation_subject')
        for snapshot in eligible:
            number = snapshot['number']
            ticket = (old_subjects[number]['ticket'] if number in old_subjects
                      else _service_ticket(queue))
            row['subjects'].append({'number': number, 'ticket': ticket})
        row['subjects'].sort(key=lambda subject: subject['ticket'])
        queue['repositories'].append(row)
        reordered[identity] = dict(repo, observations=[by_number[item['number']]
                                    for item in row['subjects']] + [snapshot for snapshot in observations
                                    if snapshot['number'] not in by_number])
    queue['repositories'].sort(key=lambda row: row['ticket'])
    validate_preparation_queue(queue)
    scheduled = {row['repository_id'] for row in queue['repositories']}
    ordered = [reordered[row['repository_id']] for row in queue['repositories']]
    ordered += [reordered[repo['databaseId']] for repo in sorted(repositories, key=rollout_priority)
                if repo['databaseId'] not in scheduled]
    return queue, ordered


def record_preparation_service(queue, snapshot):
    """Advance only immediately before a real preparer invocation, never a deferral."""
    validate_preparation_queue(queue)
    row = next((item for item in queue['repositories']
                if item['repository_id'] == snapshot['repository_id']), None)
    subject = (next((item for item in row['subjects'] if item['number'] == snapshot['number']), None)
               if row else None)
    if subject is None:
        raise ControllerError('preparation_subject_not_scheduled')
    # Refuse before changing either ticket if the bounded counter cannot fit both.
    if queue['next_ticket'] > MAX_SERVICE_TICKET - 2:
        raise ControllerError('preparation_ticket_budget')
    row['ticket'], subject['ticket'] = _service_ticket(queue), _service_ticket(queue)
    row['subjects'].sort(key=lambda item: item['ticket'])
    queue['repositories'].sort(key=lambda item: item['ticket'])


def eligible_semantic_residual(result):
    """Recognize assembler-owned residuals; this is never an execution admission."""
    from merge_conflict_tree import SEMANTIC_REASONS
    return (type(result) is dict and result.get('disposition') == 'hold'
            and result.get('hold_category') == 'semantic'
            and type(result.get('reason')) is str and result['reason'] in SEMANTIC_REASONS
            and result.get('candidate_tree_sha') is None
            and result.get('protected_changed_paths', []) == []
            and result.get('requires_protected_path_review', False) is False)


def reconcile(initial, *, observe, prepare, state, policy_digest, max_passes=MAX_PASSES):
    """Reobserve exact inputs after preparation, recurse only when state changes.

    At most three generations in one wakeup, two attempts at an exact pair. A
    duplicate terminal result does not invoke a preparer. An unknown observation
    gets one refresh. This never invokes a model or a writer.
    """
    validate_state(state)
    if type(max_passes) is not int or not 1 <= max_passes <= MAX_PASSES:
        raise ControllerError('invalid_recursion_budget')
    snapshot, seen, history = initial, set(), []
    for generation in range(max_passes):
        key = operation_key(snapshot, policy_digest)
        if key in seen:
            return {'status': 'held', 'reason': 'state_cycle', 'history': history, 'key': key,
                    'snapshot': snapshot}
        seen.add(key)
        status, reason = disposition(snapshot)
        # Explicit holds and changing metadata are re-evaluated on every wakeup;
        # a previously recorded candidate must never override a newly added hold.
        previous = state['items'].get(key)
        if (status == 'prepare' and previous and previous['status'] in TERMINAL
                and disposition(previous['snapshot'])[0] == 'prepare'):
            return {'status': previous['status'], 'reason': previous['reason'],
                    'key': key, 'history': history, 'deduplicated': True, 'snapshot': snapshot}
        prepared = previous.get('prepared_result') if previous else None
        if (previous and previous['status'] in PREPARED
                and disposition(previous['snapshot'])[0] == 'prepare'):
            # Retain legacy completed results before a metadata hold replaces
            # their visible status. A hard refusal must survive the same hold.
            prepared = {'status': previous['status'], 'reason': previous['reason']}
        item = {'snapshot': snapshot, 'status': status, 'reason': reason,
                'attempts': previous['attempts'] if previous else 0,
                'fingerprints': list(previous['fingerprints']) if previous else [],
                'policy_sha256': policy_digest}
        if prepared is not None:
            item['prepared_result'] = dict(prepared)
        reused = status == 'prepare' and prepared is not None
        if reused:
            # The operation key binds the same head, base and policy. Releasing
            # a temporary hold reuses completed work, without another attempt
            # or any authority beyond the original advisory proposal.
            item.update(prepared)
        elif status == 'prepare':
            if item['attempts'] >= MAX_ATTEMPTS:
                item.update(status='held', reason='attempt_budget')
            else:
                item['attempts'] += 1
                item.update(status='deferred', reason='preparation_unavailable')
                state['items'][key] = dict(item, fingerprints=list(item['fingerprints']))
                try:
                    result = prepare(snapshot)
                except ControllerError as error:
                    if str(error) == 'sweep_preparation_budget':
                        item['attempts'] -= 1
                        item['reason'] = 'sweep_preparation_budget'
                        state['items'][key] = item
                        history.append({'key': key, 'status': item['status']})
                        return {'status': item['status'], 'reason': item['reason'], 'key': key,
                                'history': history, 'deduplicated': False, 'snapshot': snapshot}
                    raise
                if result['disposition'] == 'candidate_tree':
                    fingerprint = digest({'tree': require_sha(result['candidate_tree_sha']),
                                          'head': snapshot['head_sha'], 'base': snapshot['base_sha']})
                    if fingerprint in item['fingerprints']:
                        item.update(status='held', reason='no_progress')
                    else:
                        item['fingerprints'].append(fingerprint)
                        item.update(status='candidate_ready', reason='consumer_verification_required')
                elif result['disposition'] == 'deferred':
                    item.update(status='deferred', reason=result.get('reason', 'preparation_unavailable'))
                elif eligible_semantic_residual(result):
                    item.update(status='agent_required', reason='qualified_agent_required')
                else:
                    refusal = result.get('reason')
                    item.update(status='held', reason=refusal if type(refusal) is str
                                and 1 <= len(refusal) <= 128 else 'preparation_refused')
                # Attempt accounting survives a failed final provider read, but
                # no unrefreshed candidate becomes a ready queue item.
                state['items'][key] = dict(item, status='deferred', reason='freshness_unverified',
                                          fingerprints=list(previous['fingerprints']) if previous else [])
                fresh = observe(snapshot)
                if operation_key(fresh, policy_digest) != key:
                    item.update(status='superseded', reason='head_or_base_changed')
                    state['items'][key] = item
                    history.append({'key': key, 'status': item['status']})
                    snapshot = fresh
                    continue
                if item['status'] in PREPARED:
                    item['prepared_result'] = {'status': item['status'], 'reason': item['reason']}
                # A new draft/hold/review veto also invalidates prepared work.
                latest_status, latest_reason = disposition(fresh)
                if latest_status != 'prepare':
                    item.update(snapshot=fresh, status=latest_status, reason=latest_reason)
        elif status == 'deferred' and generation == 0:
            fresh = observe(snapshot)
            if operation_key(fresh, policy_digest) != key or disposition(fresh) != (status, reason):
                # Updating an UNKNOWN result at the same pair is progress, not a cycle.
                if operation_key(fresh, policy_digest) == key:
                    seen.remove(key)
                snapshot = fresh
                continue
        state['items'][key] = item
        if len(state['items']) > MAX_ITEMS:
            raise ControllerError('queue_budget')
        history.append({'key': key, 'status': item['status']})
        return {'status': item['status'], 'reason': item['reason'], 'key': key,
                'history': history, 'deduplicated': reused, 'snapshot': item['snapshot']}
    return {'status': 'deferred', 'reason': 'recursion_budget', 'history': history,
            'key': operation_key(snapshot, policy_digest), 'snapshot': snapshot}

def replay_model_route(*, snapshot, fresh, policy_digest, replay, evidence, scope):
    """Synthetic acceptance oracle for replay-first proposal routing, never a dispatcher.

    Caller-supplied fixture evidence is not authenticated admission or verification.
    A positive budget permits one simulated proposal in a test, not inference.
    Production must retain independent verification, F06 admission, and the
    durable shared reservation before any separately qualified dispatch.
    """
    def result(status='hold', reason='invalid_fixture', calls=0):
        return {'disposition': status, 'reason': reason, 'max_model_calls': calls,
                'evidence_authenticated': False, 'inference_authorized': False,
                'write_authorized': False, 'merge_authorized': False,
                'acceptance_authorized': False}

    if scope != 'synthetic':
        return result(reason='unsupported_scope')
    required = {'operation_key', 'evidence', 'mandatory_checks', 'paths', 'policy',
                'permission', 'verification', 'verified_tree_sha', 'admission', 'calls_used'}
    if (type(snapshot) is not dict or type(fresh) is not dict or type(replay) is not dict
            or type(evidence) is not dict or set(evidence) != required
            or type(evidence['calls_used']) is not int or evidence['calls_used'] not in (0, 1)):
        return result()
    try:
        for observation in (snapshot, fresh):
            for field in ('head_sha', 'base_sha', 'head_ref_sha'):
                require_sha(observation[field])
        key = operation_key(snapshot, policy_digest)
        if (key != operation_key(fresh, policy_digest) or key != evidence['operation_key']
                or replay.get('head_sha') != snapshot['head_sha']
                or replay.get('base_sha') != snapshot['base_sha']):
            return result(reason='identity_mismatch')
        if disposition(snapshot)[0] != 'prepare' or disposition(fresh)[0] != 'prepare':
            return result(reason='ineligible_observation')
    except (ControllerError, KeyError, TypeError, ValueError):
        return result()
    for gate in ('evidence', 'mandatory_checks', 'paths', 'policy', 'permission'):
        if evidence[gate] != 'pass':
            return result(reason=gate + '_hold')
    if (replay.get('protected_changed_paths', []) != []
            or replay.get('requires_protected_path_review', False) is not False):
        return result(reason='paths_hold')
    if replay.get('disposition') == 'candidate_tree':
        try:
            candidate = require_sha(replay.get('candidate_tree_sha'))
        except ControllerError:
            return result(reason='invalid_candidate')
        if (replay.get('hold_category') is not None or replay.get('reason') is not None
                or evidence['verification'] != 'verified'
                or evidence['verified_tree_sha'] != candidate):
            return result(reason='verification_hold')
        return result('deterministic_verified', 'fixture_verification_passed')
    # The tree assembler's explicit semantic reason allowlist is canonical.
    # A failed check, ambiguous preimage, unknown result or other hard refusal
    # cannot be transformed into a model request by changing a category label.
    if (not eligible_semantic_residual(replay)
            or evidence['verification'] != 'not_applicable'
            or evidence['verified_tree_sha'] is not None):
        return result(reason='no_eligible_residual')
    if evidence['admission'] != 'fixture_admitted':
        return result(reason='admission_hold')
    if evidence['calls_used'] != 0:
        return result(reason='model_call_budget')
    return result('fixture_proposal', 'eligible_unresolved_residual', 1)

