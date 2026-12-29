import copy
import unittest

from maintenance_completion import ROOT, REPO_ID, WORKFLOWS, TRACK, Hold, reconcile, reviewed_tree_blob

HEAD, MERGE, MAIN = 'a' * 40, 'b' * 40, 'c' * 40
TASK = {'id': 'fixture-source', 'issue': 283, 'pr': 284, 'head': HEAD,
        'line': 'Receive fixture source only.', 'paths': ['scripts/fixture.py'],
        'pr_checks': ['policy'], 'receiving_checks': ['privacy']}


class Provider:
    def __init__(self):
        repo = {'id': REPO_ID}
        self.pr = {'number': 284, 'state': 'closed', 'merged': True,
                   'head': {'sha': HEAD, 'repo': repo}, 'base': {'ref': 'main', 'repo': repo},
                   'merge_commit_sha': MERGE}
        self.issue = {'number': 283, 'id': 123, 'state': 'open', 'body': '- [ ] Receive fixture source only.\n',
                      'updated_at': '2026-12-04T12:00:00Z'}
        self.main = MAIN
        self.ancestor = True
        self.blobs = {HEAD: 'd' * 40, MERGE: 'd' * 40, MAIN: 'd' * 40}
        self.track = '- [ ] Receive fixture source only.\n'
        self.runs = {}
        self.jobs = {}
        for run_id, phase, sha, key in ((11, 'pull_request', HEAD, 'policy'), (12, 'push', MERGE, 'privacy')):
            wid, path, names = WORKFLOWS[key]
            self.runs[(phase, sha)] = {'total_count': 1, 'workflow_runs': [dict(id=run_id, workflow_id=wid,
                path=path, event=phase, head_sha=sha, repository=repo, head_repository=repo,
                status='completed', conclusion='success', run_attempt=1, run_number=1)]}
            self.jobs[run_id] = {'total_count': len(names), 'jobs': [dict(id=run_id*100+i,
                name=n, run_id=run_id, run_attempt=1, head_sha=sha, status='completed', conclusion='success') for i,n in enumerate(names)]}

    def get(self, path):
        if path == ROOT + '/git/ref/heads/main':
            return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': self.main}}
        if path == ROOT + '/pulls/284':
            return self.pr
        if path == ROOT + '/issues/283':
            return self.issue
        for (event, sha), value in self.runs.items():
            if path == ROOT + f'/actions/runs?head_sha={sha}&event={event}&per_page=100':
                return value
        for i, jobs in self.jobs.items():
            if path == ROOT + f'/actions/runs/{i}/attempts/1/jobs?per_page=100':
                return jobs
        raise AssertionError(path)

    def run(self):
        return reconcile(self.get, lambda a,b: self.ancestor, lambda rev,p: self.blobs[rev],
                         MAIN, [copy.deepcopy(TASK)], self.track)

    def decision(self):
        return self.run()['criteria'][0]


class CompletionTests(unittest.TestCase):
    def test_verified_source_proposes_only_exact_checklist_changes(self):
        p = Provider()
        report = p.run()
        row = report['criteria'][0]
        self.assertEqual(row['outcome'], 'eligible_completion')
        self.assertEqual(row['issue_change']['before'], '- [ ] Receive fixture source only.')
        self.assertEqual(row['issue_change']['after'], '- [x] Receive fixture source only.')
        self.assertEqual(row['track_change']['path'], TRACK)
        self.assertEqual(row['evidence_run_ids'], [11, 12])
        self.assertFalse(report['write_authorized'])
        self.assertFalse(report['close_authorized'])
        self.assertNotIn(p.issue['body'], str(report))

    def test_historical_reviewed_head_does_not_need_local_git_object(self):
        p = Provider()
        del p.blobs[HEAD]
        remote_tree = {'sha': 'e'*40, 'truncated': False, 'tree': [
            {'path': 'scripts/fixture.py', 'mode': '100644', 'type': 'blob', 'sha': 'd'*40}]}
        old = p.get
        requested = []
        def get(path):
            if path == ROOT + '/git/commits/' + HEAD:
                requested.append(path)
                return {'sha': HEAD, 'tree': {'sha': 'e'*40}}
            if path == ROOT + '/git/trees/' + 'e'*40 + '?recursive=1':
                requested.append(path)
                return remote_tree
            return old(path)
        cache = {}
        def lookup(rev, path):
            return reviewed_tree_blob(get, cache, rev, path)
        report = reconcile(get, lambda a,b: True, lambda rev,path: p.blobs[rev],
                           MAIN, [TASK], p.track, reviewed_blob=lookup)
        self.assertEqual(report['criteria'][0]['outcome'], 'eligible_completion')
        self.assertEqual(lookup(HEAD, 'scripts/fixture.py'), 'd'*40)
        self.assertEqual(len(requested), 2)
        p.blobs[MAIN] = 'f'*40
        report = reconcile(get, lambda a,b: True, lambda rev,path: p.blobs[rev],
                           MAIN, [TASK], p.track, reviewed_blob=lookup)
        self.assertEqual(report['criteria'][0]['outcome'], 'held_source_changed')

    def test_historical_tree_refuses_wrong_identity_incomplete_or_nonregular(self):
        for scenario in ('wrong_commit', 'wrong_tree', 'truncated', 'duplicate', 'symlink', 'missing'):
            with self.subTest(scenario=scenario):
                commit = {'sha': HEAD, 'tree': {'sha': 'e'*40}}
                entry = {'path': 'scripts/fixture.py', 'mode': '100644', 'type': 'blob', 'sha': 'd'*40}
                tree = {'sha': 'e'*40, 'truncated': False, 'tree': [entry]}
                if scenario == 'wrong_commit':
                    commit['sha'] = 'f'*40
                elif scenario == 'wrong_tree':
                    tree['sha'] = 'f'*40
                elif scenario == 'truncated':
                    tree['truncated'] = True
                elif scenario == 'duplicate':
                    tree['tree'].append(dict(entry))
                elif scenario == 'symlink':
                    entry['mode'] = '120000'
                else:
                    tree['tree'] = []
                def get(path):
                    return commit if '/git/commits/' in path else tree
                with self.assertRaisesRegex(Hold, 'historical_source_unavailable'):
                    reviewed_tree_blob(get, {}, HEAD, 'scripts/fixture.py')

    def test_recorded_criterion_is_noop(self):
        p = Provider()
        p.issue['body'] = p.issue['body'].replace('[ ]', '[x]')
        p.track = p.track.replace('[ ]', '[x]')
        row = p.decision()
        self.assertEqual(row['outcome'], 'recorded')
        self.assertIsNone(row['issue_change'])
        self.assertIsNone(row['track_change'])

    def test_later_edits_preserve_verified_original_receiving_without_completing(self):
        p = Provider()
        p.blobs[MAIN] = 'e' * 40
        report = p.run()
        row = report['criteria'][0]
        self.assertEqual(row['outcome'], 'held_source_changed')
        history = row['historical_receiving']
        self.assertEqual(history['status'], 'verified_superseded_source')
        self.assertEqual(history['reviewed_revision'], HEAD)
        self.assertEqual(history['merged_revision'], MERGE)
        self.assertEqual(history['observed_revision'], MAIN)
        self.assertEqual(history['evidence_run_ids'], [11, 12])
        self.assertEqual(history['sources'], [{'path': 'scripts/fixture.py',
            'reviewed_blob': 'd' * 40, 'received_blob': 'd' * 40,
            'current_blob': 'e' * 40, 'current_matches': False}])
        self.assertFalse(history['current_acceptance_verified'])
        self.assertFalse(report['all_criteria_verified'])
        self.assertNotIn('issue_change', row)
        self.assertNotIn('track_change', row)

    def test_original_receiving_drift_is_not_relabelled_as_later_supersession(self):
        p = Provider()
        p.blobs[MERGE] = 'e' * 40
        row = p.decision()
        self.assertEqual(row['outcome'], 'held_source_changed')
        self.assertEqual(row['historical_receiving']['status'], 'held_original_source_changed')
        self.assertNotIn('evidence_run_ids', row['historical_receiving'])

    def test_superseded_source_still_requires_original_native_checks(self):
        p = Provider()
        p.blobs[MAIN] = 'e' * 40
        p.jobs[11]['jobs'][0]['conclusion'] = 'skipped'
        row = p.decision()
        self.assertEqual(row['outcome'], 'held_source_changed')
        self.assertEqual(row['historical_receiving']['status'], 'held_job_not_passed')
        self.assertNotIn('issue_change', row)

    def test_missing_current_source_is_not_verified_supersession(self):
        p = Provider()
        p.blobs[MAIN] = None
        row = p.decision()
        self.assertEqual(row['outcome'], 'held_source_changed')
        self.assertEqual(row['historical_receiving']['status'], 'held_current_source_unavailable')
        self.assertNotIn('sources', row['historical_receiving'])

    def test_historical_pr_movement_or_provider_error_stays_unverified(self):
        for change in ('movement', 'unavailable'):
            with self.subTest(change=change):
                p = Provider()
                p.blobs[MAIN] = 'e' * 40
                original = p.get
                reads = 0
                def get(path):
                    nonlocal reads
                    if path == ROOT + '/pulls/284':
                        reads += 1
                        if reads == 3:
                            if change == 'unavailable':
                                raise OSError('private provider diagnostic')
                            return dict(p.pr, merge_commit_sha='f' * 40)
                    return copy.deepcopy(original(path))
                p.get = get
                row = p.decision()
                self.assertEqual(row['outcome'], 'held_source_changed')
                self.assertEqual(row['historical_receiving']['status'],
                    'held_candidate_changed' if change == 'movement' else 'held_provider_unavailable')
                self.assertNotIn('private provider diagnostic', str(row))

    def test_merge_alone_and_stale_source_are_not_completion(self):
        for change in ('open', 'wrong_head', 'not_ancestor', 'changed_source'):
            with self.subTest(change=change):
                p = Provider()
                if change == 'open':
                    p.pr.update(merged=False, state='open')
                elif change == 'wrong_head':
                    p.pr['head']['sha'] = 'e'*40
                elif change == 'not_ancestor':
                    p.ancestor = False
                else:
                    p.blobs[MAIN] = 'e'*40
                row = p.decision()
                self.assertTrue(row['outcome'].startswith('held'))
                self.assertNotIn('issue_change', row)

    def test_missing_failed_skipped_or_incomplete_evidence_is_held(self):
        for change in ('missing_run', 'failed_run', 'skipped_job', 'missing_job', 'wrong_repo', 'wrong_job_run', 'wrong_job_head', 'wrong_job_attempt', 'newer_failed'):
            with self.subTest(change=change):
                p = Provider()
                listing = p.runs[('pull_request', HEAD)]
                if change == 'missing_run':
                    listing.update(total_count=0, workflow_runs=[])
                elif change == 'failed_run':
                    listing['workflow_runs'][0]['conclusion'] = 'failure'
                elif change == 'skipped_job':
                    p.jobs[11]['jobs'][0]['conclusion'] = 'skipped'
                elif change == 'missing_job':
                    p.jobs[11]['jobs'].pop()
                elif change == 'wrong_repo':
                    listing['workflow_runs'][0]['head_repository'] = {'id': 2}
                elif change == 'wrong_job_run':
                    p.jobs[11]['jobs'][0]['run_id'] = 12
                elif change == 'wrong_job_head':
                    p.jobs[11]['jobs'][0]['head_sha'] = 'f'*40
                elif change == 'wrong_job_attempt':
                    p.jobs[11]['jobs'][0]['run_attempt'] = 2
                else:
                    listing['workflow_runs'].append(dict(listing['workflow_runs'][0], id=13, run_number=2, conclusion='failure'))
                    listing['total_count'] = 2
                self.assertTrue(p.decision()['outcome'].startswith('held'))

    def test_ambiguous_or_closed_checklist_is_held(self):
        for change in ('duplicate', 'missing', 'closed', 'track_duplicate'):
            with self.subTest(change=change):
                p = Provider()
                if change == 'duplicate':
                    p.issue['body'] += p.issue['body']
                elif change == 'missing':
                    p.issue['body'] = 'arbitrary issue prose'
                elif change == 'closed':
                    p.issue['state'] = 'closed'
                else:
                    p.track += p.track
                self.assertEqual(p.decision()['outcome'], 'held_checklist')

    def test_stale_main_invalidates_all_proposals(self):
        p = Provider()
        original = p.get
        count = 0
        def get(path):
            nonlocal count
            if path.endswith('/git/ref/heads/main'):
                count += 1
                if count == 2:
                    p.main = 'f'*40
            return original(path)
        p.get = get
        result = p.run()
        self.assertFalse(result['observation_complete'])
        self.assertEqual(result['criteria'], [])

    def test_unavailable_provider_holds_without_raw_error(self):
        p = Provider()
        old = p.get
        def get(path):
            if path.endswith('/pulls/284'):
                raise ValueError('private provider text')
            return old(path)
        p.get = get
        row = p.decision()
        self.assertEqual(row['outcome'], 'held_provider_unavailable')
        self.assertNotIn('private provider text', str(row))

    def test_run_changed_during_job_read_is_held(self):
        p = Provider()
        original = p.get
        def get(path):
            if '/attempts/1/jobs' in path and '/runs/11/' in path:
                value = original(path)
                p.runs[('pull_request', HEAD)] = {'total_count': 1, 'workflow_runs': [
                    dict(p.runs[('pull_request', HEAD)]['workflow_runs'][0], run_attempt=2,
                         status='in_progress', conclusion=None)]}
                return value
            return copy.deepcopy(original(path))
        p.get = get
        self.assertEqual(p.decision()['outcome'], 'held_evidence_changed')

    def test_duplicate_criteria_are_invalid(self):
        p = Provider()
        report = reconcile(p.get, lambda a,b: True, lambda rev,p: 'd'*40,
                           MAIN, [TASK, TASK], p.track)
        self.assertEqual(report['reason'], 'invalid_manifest')
        self.assertFalse(report['observation_complete'])
        self.assertFalse(report['criteria'])

    def test_scheduled_job_has_read_only_permissions_and_trusted_source(self):
        from pathlib import Path
        import yaml
        path = Path(__file__).resolve().parents[1] / '.github/workflows/estate-merge-conflicts.yml'
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        job = workflow['jobs']['completion']
        self.assertEqual(job['permissions'], {'contents': 'read', 'actions': 'read',
                                              'issues': 'read', 'pull-requests': 'read'})
        self.assertEqual(workflow['on']['schedule'], [{'cron': '41 */6 * * *'}])
        self.assertIn("github.ref == 'refs/heads/main'", job['if'])
        self.assertEqual(job['steps'][0]['with'], {'ref': '${{ github.sha }}', 'fetch-depth': '0',
                                                 'persist-credentials': 'false'})
        self.assertEqual(len(job['steps']), 4)
        self.assertNotIn('secrets.', str(job))
        self.assertIn('scripts/maintenance_completion.py', job['steps'][2]['run'])
