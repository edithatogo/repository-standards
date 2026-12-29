"""Reconcile explicit source-acceptance criteria against native GitHub evidence.

Read-only: propose one exact checkbox change, never close an issue or track.
"""
import argparse
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import os
import re

from maintenance_track_patch import TRACK, build_track_patch

REPO = 'edithatogo/repository-standards'
REPO_ID = 1318044577
ROOT = '/repos/' + REPO
F03 = 'conductor/tracks/frontier_03_managed_remediation_20261113/'
MANIFEST = F03 + 'completion-criteria.json'
WORKFLOWS = {
    'policy': (324808922, '.github/workflows/policy-gate.yml', ('policy-gate', 'community-standards')),
    'privacy': (413002171, '.github/workflows/privacy-secrets.yml', ('privacy-and-secrets',)),
    'actions': (324975754, '.github/workflows/zizmor.yml', ('zizmor',)),
    'estate': (324342945, '.github/workflows/estate-conformance.yml', ('validate-policy',)),
    'observer': (438583436, '.github/workflows/merge-conflict-reconcile.yml', ('reconcile / reconcile',)),
    'planner': (431362678, '.github/workflows/pr-integration-plan.yml', ('plan', 'attest')),
}


class Hold(ValueError):
    pass


def require(value, reason):
    if not value:
        raise Hold(reason)


def positive(value):
    return type(value) is int and 0 < value < 2**63


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{40}', value) is not None


def checksum(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class ReceivingTarget:
    """Reviewed, observed consumer only. None always means the immutable central oracle."""
    repository: str
    repository_id: int
    branch: str
    revision: str
    workflows: dict

    @property
    def root(self):
        return '/repos/' + self.repository

    def keys(self, event):
        return sorted(key for key, spec in self.workflows.items() if event in spec['jobs'])


def receiving_target(snapshot, contract):
    """Intersect the reviewed policy with regular workflow blobs at the receiving tip."""
    policy, specs = contract['policy'], contract['workflows']
    require(snapshot.repository == policy['repository'] != REPO
            and re.fullmatch(r'edithatogo/[a-zA-Z0-9][a-zA-Z0-9._-]*', snapshot.repository)
            and positive(snapshot.repository_id) and snapshot.repository_id == policy['repository_id'] != REPO_ID
            and snapshot.branch == contract['branch'] and snapshot.protected and sha(snapshot.revision)
            and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._/-]{0,119}', snapshot.branch)
            and '..' not in snapshot.branch and type(specs) is dict and 1 <= len(specs) <= 8, 'invalid_target')
    paths, ids = set(), set()
    for key, spec in specs.items():
        require(re.fullmatch(r'[a-z0-9-]{1,80}', key) and type(spec) is dict
                and set(spec) == {'id', 'path', 'blob', 'jobs'} and positive(spec['id']) and sha(spec['blob'])
                and re.fullmatch(r'\.github/workflows/[a-zA-Z0-9_-]+\.ya?ml', spec['path'])
                and spec['id'] not in ids and spec['path'].casefold() not in paths, 'invalid_target_workflow')
        entries = [r for r in snapshot.items if r['path'].casefold() == spec['path'].casefold()]
        require(len(entries) == 1 and entries[0]['path'] == spec['path'] and entries[0]['type'] == 'blob'
                and entries[0]['mode'] == '100644' and entries[0]['sha'] == spec['blob'], 'workflow_changed')
        jobs = spec['jobs']
        require(type(jobs) is dict and jobs and jobs.keys() <= {'pull_request', 'push'}
                and all(type(names) is list and 1 <= len(names) == len(set(names)) <= 40
                        and all(type(s) is str and s.isprintable() and 1 <= len(s) <= 200 for s in names)
                        for names in jobs.values()), 'invalid_target_jobs')
        paths.add(spec['path'].casefold())
        ids.add(spec['id'])
    target = ReceivingTarget(snapshot.repository, snapshot.repository_id, snapshot.branch, snapshot.revision, specs)
    require(target.keys('pull_request') and target.keys('push'), 'missing_receiving_contract')
    return target


def same_repo(value, target=None):
    return (isinstance(value, dict) and positive(value.get('id'))
            and value['id'] == (target.repository_id if target else REPO_ID))


def current(get, revision, *, target=None):
    branch, root = (target.branch, target.root) if target else ('main', ROOT)
    ref = get(root + '/git/ref/heads/' + branch)
    return (ref.get('ref') == 'refs/heads/' + branch and ref['object'].get('type') == 'commit'
            and ref['object'].get('sha') == revision)


def complete_list(value, key):
    rows = value.get(key)
    require(isinstance(rows, list) and type(value.get('total_count')) is int
            and 0 <= len(rows) == value['total_count'] <= 100, 'incomplete_evidence')
    require(all(isinstance(row, dict) and positive(row.get('id')) for row in rows)
            and len({row['id'] for row in rows}) == len(rows), 'invalid_evidence')
    return rows


def checks(get, event, revision, keys, *, target=None, pr=None):
    root = target.root if target else ROOT
    path_prefix = root + f'/actions/runs?head_sha={revision}&event={event}&per_page=100'
    rows = complete_list(get(path_prefix), 'workflow_runs')
    evidence = []
    for key in keys:
        if target:
            spec = target.workflows[key]
            wid, path, required = spec['id'], spec['path'], spec['jobs'][event]
            live = get(root + f'/actions/workflows/{wid}')
            require(live.get('id') == wid and live.get('path') == path and live.get('state') == 'active',
                    'unverified_workflow')
        else:
            wid, path, required = WORKFLOWS[key]
        selected = [row for row in rows if row.get('workflow_id') == wid or row.get('path') == path]
        require(selected and all(row.get('workflow_id') == wid and row.get('path') == path
                and row.get('head_sha') == revision and row.get('event') == event
                and same_repo(row.get('repository'), target) and same_repo(row.get('head_repository'), target)
                and positive(row.get('run_attempt')) and positive(row.get('run_number')) for row in selected),
                'missing_or_wrong_workflow')
        require(len({row['run_number'] for row in selected}) == len(selected), 'ambiguous_workflow')
        run = max(selected, key=lambda row: row['run_number'])
        require(run.get('status') == 'completed' and run.get('conclusion') == 'success', 'workflow_not_passed')
        if target:
            if event == 'push':
                require(run.get('head_branch') == target.branch, 'wrong_receiving_branch')
            else:
                require(event == 'pull_request' and pr and sha(pr['base'].get('sha'))
                        and run.get('head_branch') == pr['head']['ref']
                        and any(row.get('number') == pr['number'] and row['head']['sha'] == revision
                                and row['base']['ref'] == target.branch and row['base'].get('sha') == pr['base']['sha']
                                and all(same_repo(row[k]['repo'], target) for k in ('head', 'base'))
                                for row in run.get('pull_requests', [])), 'wrong_candidate_run')
        jobs = complete_list(get(root + f"/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100"), 'jobs')
        for name in required:
            matches = [job for job in jobs if job.get('name') == name]
            require(len(matches) == 1 and matches[0].get('run_id') == run['id']
                    and matches[0].get('head_sha') == revision
                    and matches[0].get('run_attempt') == run['run_attempt']
                    and matches[0].get('status') == 'completed'
                    and matches[0].get('conclusion') == 'success', 'job_not_passed')
        evidence.append({'id': run['id'], 'attempt': run['run_attempt']} if target else run['id'])
    refreshed = complete_list(get(path_prefix), 'workflow_runs')
    require({r['id']: r for r in refreshed} == {r['id']: r for r in rows}, 'evidence_changed')
    return evidence


def checkbox(body, line):
    require(isinstance(body, str) and len(body.encode('utf-8')) <= 256*1024, 'checklist')
    before, after = '- [ ] ' + line, '- [x] ' + line
    lines = body.splitlines()
    require(lines.count(before) + lines.count(after) == 1, 'checklist')
    return None if after in lines else {'before': before, 'after': after, 'body_sha256': checksum(body)}


def task_valid(task, *, target=None):
    require(isinstance(task, dict) and set(task) == {'id', 'issue', 'pr', 'head', 'line', 'paths',
                                                    'pr_checks', 'receiving_checks'}, 'invalid_criterion')
    require(isinstance(task['id'], str) and re.fullmatch('[a-z0-9-]{1,80}', task['id'])
            and positive(task['issue']) and positive(task['pr']) and sha(task['head'])
            and isinstance(task['line'], str) and 0 < len(task['line']) <= 500 and task['line'].isprintable(),
            'invalid_criterion')
    for field in ('paths', 'pr_checks', 'receiving_checks'):
        values = task[field]
        limit = 10 if target and field == 'paths' else 8
        require(isinstance(values, list) and 1 <= len(values) <= limit and all(isinstance(x, str) for x in values)
                and len(set(values)) == len(values), 'invalid_criterion')
    require(all(re.fullmatch('[A-Za-z0-9_./-]{1,240}', p) and
                all(part not in ('', '.', '..') for part in p.split('/')) for p in task['paths'])
            and (target is not None or all(k in WORKFLOWS for k in task['pr_checks'] + task['receiving_checks'])),
            'invalid_criterion')
    if target:
        require(task['pr_checks'] == target.keys('pull_request')
                and task['receiving_checks'] == target.keys('push'), 'partial_verification')


def reviewed_tree_blob(get, cache, revision, path, *, target=None):
    """Read a historical reviewed blob without requiring its commit in local history."""
    reason = 'historical_source_unavailable'
    require(sha(revision), reason)
    if revision not in cache:
        root = target.root if target else ROOT
        commit = get(root + '/git/commits/' + revision)
        require(isinstance(commit, dict) and commit.get('sha') == revision
                and isinstance(commit.get('tree'), dict) and sha(commit['tree'].get('sha')), reason)
        tree_sha = commit['tree']['sha']
        tree = get(root + '/git/trees/' + tree_sha + '?recursive=1')
        require(isinstance(tree, dict) and tree.get('sha') == tree_sha
                and tree.get('truncated') is False and isinstance(tree.get('tree'), list)
                and len(tree['tree']) <= 10000, reason)
        entries = tree['tree']
        require(all(isinstance(entry, dict) and isinstance(entry.get('path'), str) for entry in entries)
                and len({entry['path'] for entry in entries}) == len(entries), reason)
        cache[revision] = {entry['path']: entry for entry in entries}
    entry = cache[revision].get(path)
    require(isinstance(entry, dict) and entry.get('mode') == '100644'
            and entry.get('type') == 'blob' and sha(entry.get('sha')), reason)
    return entry['sha']


def verify_source(get, ancestor, blob, revision, task, *, reviewed_blob=None, target=None):
    """Verify native source acceptance without changing an issue or a checklist."""
    task_valid(task, target=target)
    branch, root = (target.branch, target.root) if target else ('main', ROOT)
    path_pr = root + f"/pulls/{task['pr']}"
    pr = get(path_pr)
    require(pr.get('number') == task['pr'] and pr.get('state') == 'closed' and pr.get('merged') is True
            and pr['head'].get('sha') == task['head'] and same_repo(pr['head'].get('repo'), target)
            and pr['base'].get('ref') == branch and same_repo(pr['base'].get('repo'), target), 'unreceived_pr')
    merge = pr.get('merge_commit_sha')
    require(sha(merge) and ancestor(merge, revision), 'unreceived_pr')
    for path in task['paths']:
        expected = (reviewed_blob or blob)(task['head'], path)
        require(sha(expected) and expected == blob(merge, path) == blob(revision, path), 'source_changed')
    if target:
        for spec in target.workflows.values():
            require(all(blob(ref, spec['path']) == spec['blob'] for ref in (task['head'], merge, revision)),
                    'workflow_changed')
    runs = checks(get, 'pull_request', task['head'], task['pr_checks'], target=target, pr=pr)
    runs += checks(get, 'push', merge, task['receiving_checks'], target=target)
    if target:
        require(get(path_pr) == pr, 'candidate_changed')
        return {'merged_revision': merge, 'evidence_runs': runs}
    return {'merged_revision': merge, 'evidence_run_ids': runs}


def receiving_history(get, ancestor, blob, revision, task, *, reviewed_blob=None):
    """Verify original receiving separately from the unchanged current-source hold."""
    result = {'status': 'held_provider_unavailable', 'current_acceptance_verified': False}
    try:
        path_pr = ROOT + '/pulls/' + str(task['pr'])
        pr = deepcopy(get(path_pr))
        merge = pr.get('merge_commit_sha')
        require(sha(merge) and ancestor(merge, revision), 'unreceived_pr')
        try:
            source = verify_source(lambda path: pr if path == path_pr else get(path),
                                   ancestor, blob, merge, task, reviewed_blob=reviewed_blob)
        except Hold as error:
            if str(error) == 'source_changed':
                raise Hold('original_source_changed') from None
            raise
        sources = []
        for path in task['paths']:
            expected = (reviewed_blob or blob)(task['head'], path)
            received, current_blob = blob(merge, path), blob(revision, path)
            require(sha(expected) and expected == received, 'original_source_changed')
            require(sha(current_blob), 'current_source_unavailable')
            sources.append(dict(path=path, reviewed_blob=expected, received_blob=received,
                                current_blob=current_blob, current_matches=current_blob == expected))
        require(get(path_pr) == pr, 'candidate_changed')
        require(any(not item['current_matches'] for item in sources), 'source_observation_changed')
        result.update(status='verified_superseded_source', reviewed_revision=task['head'],
                      observed_revision=revision, sources=sources, **source)
    except Hold as error:
        result['status'] = 'held_' + str(error)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
        pass
    return result


def criterion(get, ancestor, blob, revision, task, track, *, reviewed_blob=None):
    row = {'id': task['id'], 'issue': task['issue'], 'pr': task['pr']}
    try:
        source = verify_source(get, ancestor, blob, revision, task, reviewed_blob=reviewed_blob)
        issue = get(ROOT + f"/issues/{task['issue']}")
        require(issue.get('number') == task['issue'] and positive(issue.get('id')) and issue.get('state') == 'open'
                and 'pull_request' not in issue and isinstance(issue.get('updated_at'), str), 'checklist')
        issue_change = checkbox(issue.get('body'), task['line'])
        track_change = checkbox(track, task['line'])
        if issue_change:
            issue_change.update(issue_id=issue['id'], updated_at=issue['updated_at'])
        if track_change:
            track_change.update(path=TRACK, revision=revision)
        row.update(outcome='eligible_completion' if issue_change or track_change else 'recorded',
                   **source, issue_change=issue_change, track_change=track_change)
    except Hold as error:
        row['outcome'] = 'held_' + str(error)
        if str(error) == 'source_changed':
            row['historical_receiving'] = receiving_history(
                get, ancestor, blob, revision, task, reviewed_blob=reviewed_blob)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
        row['outcome'] = 'held_provider_unavailable'
    return row


def reconcile(get, ancestor, blob, revision, tasks, track, *, reviewed_blob=None):
    report = {'schema_version': 1, 'scope': 'central_source_criteria_only',
              'write_authorized': False, 'close_authorized': False, 'operational_acceptance_verified': False,
              'observation_complete': False, 'all_criteria_verified': False, 'criteria': []}
    try:
        require(sha(revision) and isinstance(tasks, list) and 1 <= len(tasks) <= 8, 'invalid_manifest')
        for task in tasks:
            task_valid(task)
        require(len({t['id'] for t in tasks}) == len(tasks) and
                len({t['line'] for t in tasks}) == len(tasks), 'invalid_manifest')
        require(current(get, revision), 'stale_main')
        rows = [criterion(get, ancestor, blob, revision, task, track, reviewed_blob=reviewed_blob)
                for task in tasks]
        require(current(get, revision), 'stale_main')
        report.update(revision=revision, observation_complete=True, criteria=rows,
                      all_criteria_verified=all(r['outcome'] in ('recorded', 'eligible_completion') for r in rows))
    except Hold as error:
        report['reason'] = str(error)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
        report['reason'] = 'provider_unavailable'
    return report


def publish_receipt(get, post, report, tasks, *, enabled=False):
    """Append one evidence comment from a freshly computed report; never PATCH an issue."""
    result = {'schema_version': 1, 'scope': 'central_source_receipt_only',
              'outcome': 'disabled', 'request_attempted': False, 'request_acknowledged': False,
              'checklist_updated': False, 'track_updated': False, 'close_authorized': False}
    if enabled is not True:
        return result
    try:
        require(report.get('observation_complete') is True, 'stale_or_incomplete_report')
        revision = report.get('revision')
        require(sha(revision) and current(get, revision), 'stale_or_incomplete_report')
        require(len(tasks) <= 8 and len(tasks) == len(report['criteria']), 'invalid_manifest')
        result['outcome'] = 'no_eligible_receipt'
        for task, row in zip(tasks, report['criteria'], strict=True):
            task_valid(task)
            require(all(row.get(k) == task[k] for k in ('id', 'issue', 'pr')), 'criterion_mismatch')
            if row.get('outcome') != 'eligible_completion' or row.get('issue_change') is None:
                continue
            change, merge = row['issue_change'], row['merged_revision']
            runs = row['evidence_run_ids']
            require(sha(merge) and isinstance(runs, list) and 1 <= len(runs) <= 16
                    and all(positive(i) for i in runs) and positive(change.get('issue_id')), 'invalid_receipt')
            path = ROOT + f"/issues/{task['issue']}"
            marker = '<!-- maintenance-source-receipt:' + checksum(json.dumps(
                [task, change['issue_id'], merge], sort_keys=True, separators=(',', ':'))) + ' -->'
            body = (marker + '\n\nVerified source criterion `' + task['id'] + '` for PR #'
                    + str(task['pr']) + '. Receiving revision: `' + merge + '`.\n\nNative evidence: '
                    + ', '.join(f'https://github.com/{REPO}/actions/runs/{i}' for i in runs)
                    + '.\n\nSource acceptance only. Issue body, Conductor checklist, operational gates and issue state are unchanged.')

            def issue_snapshot(*, after_post=False):
                issue = get(path)
                require(issue.get('number') == task['issue'] and issue.get('id') == change['issue_id']
                        and issue.get('state') == 'open' and 'pull_request' not in issue
                        and (after_post or issue.get('updated_at') == change['updated_at'])
                        and checkbox(issue.get('body'), task['line']) == {k: change[k] for k in
                            ('before', 'after', 'body_sha256')}, 'issue_changed')
                require(type(issue.get('comments')) is int and 0 <= issue['comments'] <= 100,
                        'comment_inventory')
                return issue

            def existing(issue):
                comments = get(path + '/comments?per_page=100')
                require(isinstance(comments, list) and len(comments) == issue['comments']
                        and all(isinstance(c, dict) and positive(c.get('id'))
                                and isinstance(c.get('body'), str) for c in comments)
                        and len({c['id'] for c in comments}) == len(comments), 'comment_inventory')
                matches = [c for c in comments if marker in c['body']]
                if not matches:
                    return None
                require(len(matches) == 1 and matches[0]['body'] == body
                        and isinstance(matches[0].get('user'), dict)
                        and matches[0]['user'].get('id') == 41898282
                        and matches[0]['user'].get('login') == 'github-actions[bot]'
                        and matches[0]['user'].get('type') == 'Bot', 'receipt_conflict')
                return matches[0]['id']

            result.pop('comment_id', None)
            result.update(criterion=task['id'], issue=task['issue'])
            issue = issue_snapshot()
            seen = existing(issue)
            require(issue_snapshot() == issue and current(get, revision), 'issue_changed')
            if seen is not None:
                result.update(outcome='already_recorded', comment_id=seen)
                continue
            require(issue['comments'] < 100, 'comment_inventory')
            result['request_attempted'] = True
            try:
                reply = post(path + '/comments', {'body': body})
                result['request_acknowledged'] = (isinstance(reply, dict) and positive(reply.get('id'))
                                                  and reply.get('body') == body)
            except (ValueError, OSError):
                pass  # Unknown remote result: read back, never resend the POST.
            refreshed = issue_snapshot(after_post=True)
            seen = existing(refreshed)
            require(seen is not None, 'receipt_unconfirmed')
            require(issue_snapshot(after_post=True) == refreshed and current(get, revision), 'issue_changed')
            result.update(outcome='receipt_recorded', comment_id=seen)
            return result
    except Hold as error:
        result['outcome'] = 'held_' + str(error)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
        result['outcome'] = 'held_provider_unavailable'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish-receipt', action='store_true')
    args = parser.parse_args(argv)
    from bounded_process import ProcessError, run_bounded
    from merge_conflict_github import API, decode

    def git(*args):
        return run_bounded(['/usr/bin/git', '--no-replace-objects', *args],
                           env={'PATH': '/usr/bin:/bin', 'GIT_CONFIG_NOSYSTEM': '1',
                                'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_NO_REPLACE_OBJECTS': '1',
                                'GIT_NO_LAZY_FETCH': '1', 'LC_ALL': 'C'}, limit=256*1024, timeout=15)

    def ancestor(older, newer):
        try:
            git('merge-base', '--is-ancestor', older, newer)
            return True
        except ProcessError:
            return False

    def blob(revision, path):
        try:
            raw = git('ls-tree', '-z', revision, '--', path)
            match = re.fullmatch(rb'100644 blob ([0-9a-f]{40})\t' + re.escape(path.encode()) + rb'\x00', raw)
            return match[1].decode('ascii') if match else None
        except ProcessError:
            return None

    try:
        revision = os.environ['GITHUB_SHA']
        require(os.environ.get('GITHUB_REPOSITORY') == REPO and os.environ.get('GITHUB_REPOSITORY_ID') == str(REPO_ID)
                and os.environ.get('GITHUB_REF') == 'refs/heads/main' and sha(revision)
                and git('rev-parse', 'HEAD').strip().decode('ascii') == revision, 'invalid_context')
        tasks = decode(git('show', revision + ':' + MANIFEST))
        track = git('show', revision + ':' + TRACK).decode('utf-8')
        api = API(os.environ.get('GH_TOKEN', ''))
        def get(path):
            return api.request('GET', path)
        reviewed_trees = {}
        report = reconcile(get, ancestor, blob, revision, tasks, track,
                           reviewed_blob=lambda rev, path: reviewed_tree_blob(get, reviewed_trees, rev, path))
        report['track_patch'] = build_track_patch(report, tasks, track, revision)
        if args.publish_receipt:
            enabled = (os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
                       and os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
                       and os.environ.get('MAINTENANCE_COMPLETION_RECEIPTS_ENABLED') == 'true')
            report['publication'] = publish_receipt(get, lambda path, payload: api.request('POST', path, payload),
                                                    report, tasks, enabled=enabled)
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        report = {'schema_version': 1, 'scope': 'central_source_criteria_only', 'reason': 'invalid_context',
                  'write_authorized': False, 'close_authorized': False, 'operational_acceptance_verified': False,
                  'observation_complete': False, 'all_criteria_verified': False, 'criteria': []}
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if (report['observation_complete'] and
                 not report.get('publication', {}).get('outcome', '').startswith('held')) else 2


if __name__ == '__main__':
    raise SystemExit(main())
