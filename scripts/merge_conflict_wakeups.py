"""Inspect public target-branch configuration and explicitly selected native runs.

Configuration and exact-source execution are separate observations. Native run
metadata does not prove event activity types, detection contents or estate scope.
"""

import argparse
import json
import re
from urllib.parse import quote

import estate_evidence as evidence
from merge_conflict_controller import ControllerError, require_repo, require_sha
from merge_conflict_enroll import (LEGACY_CONCURRENCY_GROUP, render, render_pr_target,
                                   require_workflow_names)


CALLER = '.github/workflows/merge-conflict-reconcile.yml'
PR_TARGET_CALLER = '.github/workflows/merge-conflict-pr-target.yml'
EVENTS = frozenset(('push', 'pull_request_target', 'workflow_run', 'schedule', 'workflow_dispatch'))
RECONCILE_STEP = 'Reconcile current repository metadata and bounded proposals'


def _metadata(api, path):
    reply = api.get(path)
    if reply.status != 200 or reply.more or reply.reason or not isinstance(reply.value, dict):
        raise ControllerError('metadata_unavailable')
    return reply.value


def _identity(api, repository, repository_id, head):
    root = '/repos/' + repository
    data = _metadata(api, root)
    if (not evidence.valid_repo(data) or data['full_name'] != repository
            or data['id'] != repository_id or data['owner'].get('id') != 15080672
            or data.get('visibility') != 'public' or data.get('has_pull_requests') is not True
            or any(data[k] for k in ('private', 'archived', 'fork', 'disabled'))
            or not data.get('default_branch')):
        raise ControllerError('ineligible_repository')
    branch = data['default_branch']
    ref = _metadata(api, root + '/git/ref/heads/' + quote(branch, safe=''))
    obj = ref.get('object')
    if (ref.get('ref') != 'refs/heads/' + branch or not isinstance(obj, dict)
            or obj.get('type') != 'commit' or obj.get('sha') != head):
        raise ControllerError('default_head_unverified')
    return branch


def _inventory(api, root):
    result = evidence.pages(api, root + '/actions/workflows', 'workflows', max_pages=5)
    if not result.complete or any(not isinstance(row.get(k), str) or not row[k]
                                  for row in result.items for k in ('path', 'name', 'state')):
        raise ControllerError('workflow_list_incomplete')
    return {row['id']: {k: row[k] for k in ('path', 'name', 'state')} for row in result.items}


def _target_identity(api, root, branch, head):
    ref = _metadata(api, root + '/git/ref/heads/' + quote(branch, safe=''))
    obj = ref.get('object')
    if (ref.get('ref') != 'refs/heads/' + branch or not isinstance(obj, dict)
            or obj.get('type') != 'commit' or obj.get('sha') != head):
        raise ControllerError('target_head_unverified')


def _execution(api, root, run_id, repository_id, workflow_id, target_branch, target_head,
               default_branch, default_head, caller, target_caller, *, pr_target_caller=None):
    """Verify a named native attempt without inferring the event's payload or scope."""
    result = dict(run_id=run_id, outcome='unverified')
    try:
        path = root + f'/actions/runs/{run_id}'
        run = _metadata(api, path)
        event = run.get('event')
        caller_path = CALLER
        if run.get('path') == PR_TARGET_CALLER and pr_target_caller is not None:
            if event != 'pull_request_target':
                raise ControllerError('execution_trigger_unverified')
            caller_path = PR_TARGET_CALLER
            workflow_id, caller = pr_target_caller
        default_context = event in ('pull_request_target', 'workflow_run', 'schedule')
        source = caller if default_context else target_caller
        branch, head, events = ((default_branch, default_head, caller['on']) if default_context
                               else (target_branch, target_head, target_caller['on']))
        if (not evidence.positive_id(run.get('id')) or run['id'] != run_id
                or not evidence.positive_id(run.get('workflow_id')) or run['workflow_id'] != workflow_id
                or run.get('path') != caller_path or run.get('head_sha') != head
                or run.get('head_branch') != branch or event not in EVENTS or event not in events
                or run.get('repository', {}).get('id') != repository_id
                or run.get('head_repository', {}).get('id') != repository_id
                or not evidence.positive_id(run.get('run_attempt'))):
            raise ControllerError('execution_scope_unverified')
        if event == 'push' and events['push'] not in ({'branches': [branch]}, {'branches': ['**']}):
            raise ControllerError('execution_trigger_unverified')
        revision = require_sha(source['jobs']['reconcile']['with']['standards_revision'])
        reusable = source['jobs']['reconcile']['uses']
        allowed = ['edithatogo/repository-standards/.github/workflows/' + name + '@' + revision
                   for name in ('reusable-merge-conflict-reconcile.yml',
                                'reusable-merge-conflict-reconcile-uv.yml')]
        references = run.get('referenced_workflows')
        if (reusable not in allowed or not isinstance(references, list) or len(references) != 1
                or not isinstance(references[0], dict) or references[0].get('path') != reusable
                or references[0].get('sha') != revision):
            raise ControllerError('execution_reusable_source_unverified')
        if run.get('status') != 'completed' or run.get('conclusion') != 'success':
            raise ControllerError('execution_not_successful')
        attempt = run['run_attempt']
        jobs = evidence.pages(api, path + f'/attempts/{attempt}/jobs', 'jobs', max_pages=1)
        if not jobs.complete:
            raise ControllerError('execution_jobs_incomplete')
        matched = [job for job in jobs.items if job.get('name') == 'reconcile / reconcile']
        if len(matched) != 1:
            raise ControllerError('reconciliation_job_unverified')
        job = matched[0]
        if (not evidence.positive_id(job.get('id')) or job.get('run_id') != run_id
                or type(job.get('run_attempt')) is not int or job['run_attempt'] != attempt
                or job.get('head_sha') != head or job.get('status') != 'completed'
                or job.get('conclusion') != 'success' or not isinstance(job.get('steps'), list)
                or len(job['steps']) > 100 or any(not isinstance(step, dict) for step in job['steps'])):
            raise ControllerError('reconciliation_job_unverified')
        steps = [step for step in job['steps'] if step.get('name') == RECONCILE_STEP]
        if (len(steps) != 1 or steps[0].get('status') != 'completed'
                or steps[0].get('conclusion') != 'success'):
            raise ControllerError('reconciliation_step_unverified')
        if _metadata(api, path) != run:
            raise ControllerError('execution_evidence_changed')
        result.update(outcome='execution_observed', event=event, attempt=attempt,
                      job_id=job['id'], head=head, branch=branch, standards_revision=revision,
                      source_is_target_branch=branch == target_branch, caller_path=caller_path)
    except (ControllerError, evidence.EvidenceError) as error:
        result.update(reason=str(error))
        if str(error) == 'metadata_unavailable':
            result['outcome'] = 'unavailable'
    except (KeyError, TypeError, AttributeError):
        result['reason'] = 'execution_metadata_invalid'
    return result


def _queue_variants(text):
    """Keep the first received retention contract recognizable during migration."""
    document = evidence.workflow_document(text.encode())
    variants = [document]
    if document['concurrency'].get('queue') == 'max':
        variants.append(dict(document, concurrency=dict(document['concurrency'],
                                                        group=LEGACY_CONCURRENCY_GROUP)))
    return variants


def _subscription(document, branch):
    on = document.get('on')
    events = {'push', 'workflow_run', 'workflow_dispatch', 'schedule'}
    if not isinstance(on, dict) or set(on) not in (events, events | {'pull_request_target'}):
        raise ControllerError('unsupported_observer_events')
    wake = on['workflow_run']
    if (not isinstance(wake, dict) or set(wake) != {'types', 'workflows'}
            or wake['types'] != ['completed']):
        raise ControllerError('unsupported_observer_subscription')
    names = wake['workflows']
    require_workflow_names(names)
    if 'pull_request_target' in on:
        # Recognize only the complete generated contract, including both pins,
        # the event guard and the absence of additional jobs or secrets.
        try:
            revision = document['jobs']['reconcile']['with']['standards_revision']
        except (KeyError, TypeError):
            raise ControllerError('unsupported_owner_observer') from None
        expected = [variant
                    for uv in (False, True) for complete in (False, True)
                    for retained in (False, True)
                    for variant in _queue_variants(render(revision, branch, names, uv_runtime=uv,
                        owner_only_pr_target=True, complete_wakeups=complete, retain_pending=retained))]
        if document not in expected:
            raise ControllerError('unsupported_owner_observer')
    return names


def _separate_pr_target(workflows, read, head, caller, branch, names):
    """A missing or unverified second caller must not erase other event evidence."""
    result = dict(path=PR_TARGET_CALLER, status='absent')
    matches = [(identifier, row) for identifier, row in workflows.items()
               if row['path'] == PR_TARGET_CALLER]
    if not matches:
        return result, None
    if len(matches) != 1:
        return dict(result, status='unverified', reason='ambiguous'), None
    identifier, row = matches[0]
    if row['state'] not in ('active', 'disabled_manually', 'disabled_inactivity', 'disabled_fork', 'deleted'):
        return dict(result, status='unverified', reason='workflow_state_unknown'), None
    if row['state'] != 'active':
        return dict(result, status='unavailable', reason='inactive', state=row['state']), None
    try:
        document, blob = read(row, head)
        revision = document['jobs']['reconcile']['with']['standards_revision']
        expected = [variant for uv in (False, True) for retained in (False, True)
                    for variant in _queue_variants(render_pr_target(revision, uv_runtime=uv,
                                                                   retain_pending=retained))]
        if document not in expected:
            raise ControllerError('unsupported_owner_observer')
        job, primary = document['jobs']['reconcile'], caller['jobs']['reconcile']
        if job['uses'] != primary['uses'] or job['with'] != primary['with']:
            raise ControllerError('split_source_mismatch')
        if document['concurrency'] != caller.get('concurrency'):
            raise ControllerError('split_queue_mismatch')
        retained = document['concurrency'].get('queue') == 'max'
        expected_primary = [variant for uv in (False, True)
            for variant in _queue_variants(render(revision, branch, names, uv_runtime=uv,
                owner_only_pr_target=True, complete_wakeups=True,
                separate_pr_target=True, retain_pending=retained))]
        if caller not in expected_primary:
            raise ControllerError('unsupported_split_observer')
        return dict(result, status='installed', workflow_id=identifier, blob=blob,
                    standards_revision=revision), (identifier, document)
    except evidence.EvidenceError as error:
        return dict(result, status='unavailable', reason=str(error)), None
    except ControllerError as error:
        return dict(result, status='unverified', reason=str(error)), None
    except (KeyError, TypeError, AttributeError):
        return dict(result, status='unverified', reason='unsupported_owner_observer'), None


def _trigger(document, branch):
    events = document.get('on')
    if isinstance(events, str):
        events = [events]
    if isinstance(events, list) and all(isinstance(k, str) and k for k in events):
        events = dict.fromkeys(events, '')
    if not isinstance(events, dict) or not events:
        raise ControllerError('invalid_upstream_events')
    if 'pull_request' not in events:
        return 'no_pull_request'
    # Only the default PR event set and an exact default-branch target are
    # sufficient. Do not try to infer the reach of path patterns or globs.
    filters = events['pull_request']
    if filters in ('', {}):
        return 'unfiltered'
    if isinstance(filters, dict) and set(filters) == {'branches'}:
        targets = filters['branches']
        if (isinstance(targets, list) and branch in targets
                and all(isinstance(item, str) and item and not item.startswith('!') for item in targets)):
            return 'unfiltered'
    return 'filtered'


def inspect(api, repository, repository_id, head, names=None, *, target_branch=None,
            target_head=None, witness_runs=()):
    """Assess one stable public branch; selected native runs are a separate sample."""
    if (require_repo(repository).split('/')[0] != 'edithatogo'
            or not evidence.positive_id(repository_id)):
        raise ControllerError('invalid_public_identity')
    require_sha(head)
    if names is not None:
        require_workflow_names(names)
    if (target_branch is None) != (target_head is None):
        raise ControllerError('invalid_target_identity')
    if target_branch is not None:
        if (not isinstance(target_branch, str)
                or not re.fullmatch(r'[A-Za-z0-9_./-]{1,200}', target_branch)
                or any(part in ('', '.', '..') for part in target_branch.split('/'))):
            raise ControllerError('invalid_target_identity')
        require_sha(target_head)
    if (type(witness_runs) not in (list, tuple) or len(witness_runs) > 4
            or any(not evidence.positive_id(value) for value in witness_runs)
            or len(set(witness_runs)) != len(witness_runs)):
        raise ControllerError('invalid_witness_runs')
    if witness_runs and names is not None:
        raise ControllerError('invalid_witness_scope')
    branch = _identity(api, repository, repository_id, head)
    root = '/repos/' + repository
    target_branch, target_head = target_branch or branch, target_head or head
    if target_branch == branch:
        if target_head != head:
            raise ControllerError('target_head_unverified')
    else:
        _target_identity(api, root, target_branch, target_head)
    workflows = _inventory(api, root)
    cache = {}

    def read(row, revision):
        raw, blob, _ = evidence.workflow_source(api, root, row['path'], revision, cache)
        document = evidence.workflow_document(raw)
        if row['name'] != document.get('name'):
            raise ControllerError('workflow_name_unverified')
        return document, blob

    result = dict(repository=repository, repository_id=repository_id, head=head,
                  branch=branch, target_branch=target_branch, target_head=target_head,
                  coverage_scope='explicit_public_target_branch',
                  private_estate_coverage=False, estate_coverage_verified=False, actions_policy_verified=False,
                  mode='proposed' if names is not None else 'installed')
    execution = dict(scope='supplied_native_runs', runs=[], witnessed_event_classes=[],
                     detection_reports_verified=False, activity_types_verified=False,
                     all_relevant_events_witnessed=False)
    if names is None:
        callers = [(identifier, row) for identifier, row in workflows.items() if row['path'] == CALLER]
        if len(callers) != 1 or callers[0][1]['state'] != 'active':
            raise ControllerError('active_caller_unverified')
        caller_id, caller_row = callers[0]
        caller, result['caller_blob'] = read(caller_row, head)
        names = _subscription(caller, branch)
        if ('pull_request_target' in caller['on'] and any(row['path'] == PR_TARGET_CALLER
                and row['state'] == 'active' for row in workflows.values())):
            raise ControllerError('duplicate_pr_target_callers')
        result['pr_target_caller'], pr_target_caller = _separate_pr_target(
            workflows, read, head, caller, branch, names)
        if target_branch == branch:
            target_caller, result['target_caller_blob'] = caller, result['caller_blob']
        else:
            target_caller, result['target_caller_blob'] = read(caller_row, target_head)
            _subscription(target_caller, branch)
        direct_caller = pr_target_caller[1] if pr_target_caller is not None else caller
        result['direct_pr_target'] = 'owner_only' if 'pull_request_target' in direct_caller['on'] else 'absent'
        result['default_all_target_branch_pushes'] = caller['on'].get('push') == {'branches': ['**']}
        result['all_target_branch_pushes'] = target_caller['on'].get('push') == {'branches': ['**']}
        result['target_branch_pushes'] = (result['all_target_branch_pushes']
            or target_caller['on'].get('push') == {'branches': [target_branch]})
        result['pr_target_and_eligibility_edits'] = (
            result['direct_pr_target'] == 'owner_only'
            and {'edited', 'ready_for_review', 'converted_to_draft', 'labeled', 'unlabeled'}
            <= set(direct_caller['on']['pull_request_target']['types']))
        execution['runs'] = [_execution(api, root, run_id, repository_id, caller_id,
            target_branch, target_head, branch, head, caller, target_caller,
            pr_target_caller=pr_target_caller) for run_id in witness_runs]
        execution['witnessed_event_classes'] = sorted({row['event'] for row in execution['runs']
                                                       if row['outcome'] == 'execution_observed'})
    rows = []
    for name in names:
        matches = [w for w in workflows.values() if w['name'] == name]
        if any(w['state'] not in ('active', 'disabled_manually', 'disabled_inactivity',
                                  'disabled_fork', 'deleted') for w in matches):
            raise ControllerError('workflow_state_unknown')
        active = [w for w in matches if w['state'] == 'active']
        if not active:
            rows.append(dict(name=name, reason='inactive' if matches else 'missing'))
        elif len(active) > 1:
            rows.append(dict(name=name, reason='ambiguous'))
        else:
            document, blob = read(active[0], target_head)
            rows.append(dict(name=name, path=active[0]['path'], blob=blob,
                             reason=_trigger(document, target_branch)))
    if workflows != _inventory(api, root) or branch != _identity(api, repository, repository_id, head):
        raise ControllerError('workflow_evidence_changed')
    if target_branch != branch:
        _target_identity(api, root, target_branch, target_head)
    covered = any(row['reason'] == 'unfiltered' for row in rows)
    return dict(result, workflows=rows, execution=execution, status='covered' if covered else 'gap')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--head', required=True, help='Expected commit on the default branch')
    parser.add_argument('--workflow-name', action='append', help='Check a proposed list instead of the installed list')
    parser.add_argument('--target-branch', help='Explicit PR target branch; requires --target-head')
    parser.add_argument('--target-head', help='Expected immutable commit on the target branch')
    parser.add_argument('--witness-run', type=int, action='append', default=[],
                        help='Observe up to four exact-source native run IDs; no trigger or dispatch')
    args = parser.parse_args(argv)
    try:
        result = inspect(evidence.API('', max_requests=40, follow_renames=False),
                         args.repository, args.repository_id, args.head, args.workflow_name,
                         target_branch=args.target_branch, target_head=args.target_head,
                         witness_runs=args.witness_run)
    except (ControllerError, evidence.EvidenceError) as error:
        result = dict(status='unknown', reason=str(error))
    print(json.dumps(result, sort_keys=True))
    return {'covered': 0, 'gap': 1, 'unknown': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
