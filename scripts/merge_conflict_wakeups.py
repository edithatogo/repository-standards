"""Check PR triggers of a public conflict observer using only unauthenticated GETs."""

import argparse
import json
from urllib.parse import quote

import estate_evidence as evidence
from merge_conflict_controller import ControllerError, require_repo, require_sha
from merge_conflict_enroll import render, require_workflow_names


CALLER = '.github/workflows/merge-conflict-reconcile.yml'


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
        expected = [render(revision, branch, names, uv_runtime=uv, owner_only_pr_target=True,
                           complete_wakeups=complete)
                    for uv in (False, True) for complete in (False, True)]
        if not any(document == evidence.workflow_document(text.encode()) for text in expected):
            raise ControllerError('unsupported_owner_observer')
    return names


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


def inspect(api, repository, repository_id, head, names=None):
    """Assess one stable public default tree. No job execution or write is inferred."""
    if (require_repo(repository).split('/')[0] != 'edithatogo'
            or not evidence.positive_id(repository_id)):
        raise ControllerError('invalid_public_identity')
    require_sha(head)
    if names is not None:
        require_workflow_names(names)
    branch = _identity(api, repository, repository_id, head)
    root = '/repos/' + repository
    workflows = _inventory(api, root)
    cache = {}

    def read(row):
        raw, blob, _ = evidence.workflow_source(api, root, row['path'], head, cache)
        document = evidence.workflow_document(raw)
        if row['name'] != document.get('name'):
            raise ControllerError('workflow_name_unverified')
        return document, blob

    result = dict(repository=repository, repository_id=repository_id, head=head,
                  branch=branch, mode='proposed' if names is not None else 'installed')
    if names is None:
        callers = [row for row in workflows.values() if row['path'] == CALLER]
        if len(callers) != 1 or callers[0]['state'] != 'active':
            raise ControllerError('active_caller_unverified')
        caller, result['caller_blob'] = read(callers[0])
        names = _subscription(caller, branch)
        result['direct_pr_target'] = 'owner_only' if 'pull_request_target' in caller['on'] else 'absent'
        result['all_target_branch_pushes'] = caller['on'].get('push') == {'branches': ['**']}
        result['pr_target_and_eligibility_edits'] = (
            result['direct_pr_target'] == 'owner_only'
            and {'edited', 'ready_for_review', 'converted_to_draft', 'labeled', 'unlabeled'}
            <= set(caller['on']['pull_request_target']['types']))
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
            document, blob = read(active[0])
            rows.append(dict(name=name, path=active[0]['path'], blob=blob, reason=_trigger(document, branch)))
    if workflows != _inventory(api, root) or branch != _identity(api, repository, repository_id, head):
        raise ControllerError('workflow_evidence_changed')
    covered = any(row['reason'] == 'unfiltered' for row in rows)
    return dict(result, workflows=rows, status='covered' if covered else 'gap')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--head', required=True, help='Expected commit on the default branch')
    parser.add_argument('--workflow-name', action='append', help='Check a proposed list instead of the installed list')
    args = parser.parse_args(argv)
    try:
        result = inspect(evidence.API('', max_requests=40, follow_renames=False),
                         args.repository, args.repository_id, args.head, args.workflow_name)
    except (ControllerError, evidence.EvidenceError) as error:
        result = dict(status='unknown', reason=str(error))
    print(json.dumps(result, sort_keys=True))
    return {'covered': 0, 'gap': 1, 'unknown': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
