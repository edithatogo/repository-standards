"""Exercise the PR updater offline; every gh invocation reaches a local stub."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
OWNER = 'example-owner'
REPO = f'{OWNER}/example-repo'
BASE_PR = {
    'author': {'login': 'human-author'},
    'autoMergeRequest': {'enabledAt': '2026-01-01T00:00:00Z'},
    'mergeable': 'MERGEABLE',
    'mergeStateStatus': 'BEHIND',
    'statusCheckRollup': [],
    'comments': [],
    'state': 'OPEN',
    'isDraft': False,
}

# Pagination is simulated at the CLI boundary. Omitting --paginate returns only
# the first fixture page, so a one-page implementation cannot satisfy the tests.
GH_STUB = r'''import json, os, sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
args = sys.argv[1:]
scenario = json.loads(Path(os.environ['FIXTURE_SCENARIO']).read_text())
with Path(os.environ['FIXTURE_CALLS']).open('a') as log:
    log.write(json.dumps(args) + '\n')
if args[:1] == ['api']:
    endpoint = next((arg.lstrip('/') for arg in args[1:]
                     if arg.lstrip('/').startswith(('user/repos?', 'repos/'))), '')
    parsed = urlsplit(endpoint)
    query = parse_qs(parsed.query)
    assert '--jq' in args, args
    if parsed.path == 'user/repos':
        assert query.get('affiliation') == ['owner'], args
        assert query.get('visibility') == ['all'], args
        assert query.get('per_page') == ['100'], args
        pages = scenario['repo_pages']
        if '--paginate' not in args:
            pages = pages[:1]
        for page in pages:
            for repo in page:
                print(json.dumps({'full_name': repo['full_name'],
                                  'owner': repo['owner']['login'],
                                  'private': repo.get('private')}), flush=True)
            if scenario.get('discovery_error'):
                print('PRIVATE-DETAIL-SENTINEL', file=sys.stderr)
                sys.exit(1)
    elif parsed.path.startswith('repos/') and parsed.path.endswith('/pulls'):
        assert query.get('state') == ['open'], args
        assert query.get('per_page') == ['100'], args
        repo = parsed.path[len('repos/'):-len('/pulls')]
        pages = scenario['pr_pages'].get(repo, [[]])
        if '--paginate' not in args:
            pages = pages[:1]
        for page in pages:
            for pr in page:
                if pr['draft'] is False:
                    print(pr['html_url'], flush=True)
            if repo in scenario.get('listing_errors', []):
                print('PRIVATE-DETAIL-SENTINEL ' + repo, file=sys.stderr)
                sys.exit(1)
    else:
        raise AssertionError('Unexpected API endpoint: ' + endpoint)
elif args[:2] == ['pr', 'view']:
    required = {'author', 'mergeable', 'mergeStateStatus', 'autoMergeRequest',
                'statusCheckRollup', 'comments', 'state', 'isDraft'}
    assert required <= set(args[args.index('--json') + 1].split(',')), args
    entry = scenario['prs'][args[2]]
    if entry.get('view_error'):
        print('PRIVATE-DETAIL-SENTINEL ' + args[2], file=sys.stderr)
        sys.exit(1)
    print(entry['raw'] if 'raw' in entry else json.dumps(entry['data']))
elif args[:2] in (['pr', 'comment'], ['pr', 'update-branch']):
    print('PRIVATE-DETAIL-SENTINEL ' + args[2])
    print('PRIVATE-DETAIL-SENTINEL branch-name', file=sys.stderr)
    if scenario['prs'][args[2]].get('mutation_error'):
        sys.exit(1)
else:
    raise AssertionError('Unexpected gh command: ' + repr(args))
'''


def repository(name=REPO, private=False):
    return {'full_name': name, 'owner': {'login': name.split('/')[0]},
            'private': private}


def scenario_for(entries, *, repositories=None):
    """Build complete API pages from (repo, changes, control options) entries."""
    repos = repositories or [repository()]
    scenario = {'repo_pages': [repos], 'pr_pages': {}, 'prs': {}}
    urls = []
    for number, (name, changes, controls) in enumerate(entries, 1):
        url = f'https://github.com/{name}/pull/{number}'
        data = deepcopy(BASE_PR)
        data.update(changes)
        scenario['prs'][url] = {'data': data, **controls}
        pages = scenario['pr_pages'].setdefault(name, [[]])
        if len(pages[-1]) == 100:
            pages.append([])
        pages[-1].append({'html_url': url, 'draft': controls.get('listed_draft', False)})
        urls.append(url)
    return scenario, urls


@unittest.skipUnless(shutil.which('bash') and shutil.which('jq'),
                     'Bash and jq are required for the offline workflow harness')
class AutoUpdatePRWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load(
            (ROOT / '.github/workflows/auto-update-prs.yml').read_text(),
            Loader=yaml.BaseLoader)
        cls.step = next(step for step in cls.workflow['jobs']['update-prs']['steps']
                        if 'run' in step)
        cls.script = cls.step['run'].replace('${{ github.repository_owner }}', OWNER)

    def run_workflow(self, scenario, *, token='synthetic-fixture-token'):
        with tempfile.TemporaryDirectory(prefix='auto-update-prs-test-') as directory:
            root = Path(directory)
            stub = root / 'gh'
            stub.write_text(f'#!{sys.executable}\n' + GH_STUB)
            stub.chmod(0o700)
            (root / 'scenario.json').write_text(json.dumps(scenario))
            env = {
                'PATH': f'{root}:/usr/bin:/bin',
                'LANG': 'C.UTF-8',
                'GH_TOKEN': token,
                'PR_OWNER': OWNER,
                'GITHUB_STEP_SUMMARY': str(root / 'summary.md'),
                'RUNNER_TEMP': str(root),
                'FIXTURE_SCENARIO': str(root / 'scenario.json'),
                'FIXTURE_CALLS': str(root / 'calls.jsonl'),
            }
            result = subprocess.run(
                [shutil.which('bash'), '--noprofile', '--norc', '-e', '-o', 'pipefail'],
                input=self.script, text=True, capture_output=True,
                env=env, cwd=root, timeout=60)
            calls = ([json.loads(line) for line in (root / 'calls.jsonl').read_text().splitlines()]
                     if (root / 'calls.jsonl').exists() else [])
            summary = ((root / 'summary.md').read_text()
                       if (root / 'summary.md').exists() else '')
            mutations = [call for call in calls
                         if call[:2] in (['pr', 'comment'], ['pr', 'update-branch'])]
            return result, calls, mutations, summary

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_requested_schedule_and_credential_boundaries(self):
        workflow = self.workflow
        self.assertEqual(workflow['name'], 'Auto-Update PR Branches')
        self.assertEqual(set(workflow['on']), {'schedule', 'workflow_dispatch'})
        self.assertEqual(workflow['on']['schedule'], [{'cron': '*/30 * * * *'}])
        self.assertEqual(workflow['permissions'], {})
        self.assertEqual(workflow['concurrency'], {
            'group': 'auto-update-prs', 'cancel-in-progress': 'false'})
        job = workflow['jobs']['update-prs']
        self.assertEqual(job['runs-on'], 'ubuntu-latest')
        self.assertEqual(job['timeout-minutes'], '10')
        self.assertEqual(self.step['env']['GH_TOKEN'], '${{ secrets.GH_PAT }}')
        self.assertNotIn('gh search', self.script)
        self.assertNotIn('--limit', self.script)

    def test_paginates_repositories_and_more_than_100_prs(self):
        second = f'{OWNER}/later-private-repo'
        entries = [(REPO, {}, {}) for _ in range(101)] + [(second, {}, {})]
        scenario, urls = scenario_for(entries,
                                      repositories=[repository(), repository(second, True)])
        scenario['repo_pages'] = [[repository()], [repository(second, True)]]
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', url] for url in urls])
        api_calls = [call for call in calls if call[0] == 'api']
        self.assertEqual(len(api_calls), 3)
        self.assertTrue(all('--paginate' in call for call in api_calls))

    def test_owner_filter_is_case_insensitive_and_excludes_other_accounts(self):
        upper = f'{OWNER.upper()}/another-repo'
        foreign = 'another-owner/foreign-repo'
        scenario, urls = scenario_for([(upper, {}, {}), (foreign, {}, {})],
                                      repositories=[repository(upper), repository(foreign)])
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
        self.assertFalse(any(foreign in ' '.join(call) for call in calls))

    def test_bot_routes_and_only_latest_dependabot_comment_controls_deduplication(self):
        authors = ['dependabot[bot]', 'app/dependabot', 'dependabot',
                   'renovate[bot]', 'app/renovate', 'renovate', 'human-author']
        entries = [(REPO, {'author': {'login': author}}, {}) for author in authors]
        entries += [
            (REPO, {'author': {'login': 'app/dependabot'},
                    'comments': [{'body': 'earlier'}, {'body': '@dependabot rebase'}]}, {}),
            (REPO, {'author': {'login': 'app/dependabot'},
                    'comments': [{'body': '@dependabot rebase'}, {'body': 'later'}]}, {}),
        ]
        scenario, urls = scenario_for(entries)
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        expected = [['pr', 'comment', url, '--body', '@dependabot rebase'] for url in urls[:3]]
        expected += [['pr', 'update-branch', url, '--rebase'] for url in urls[3:6]]
        expected += [['pr', 'update-branch', urls[6]],
                     ['pr', 'comment', urls[8], '--body', '@dependabot rebase']]
        self.assertEqual(mutations, expected)

    def test_ineligible_or_stale_search_results_do_not_update(self):
        changes = [
            {'autoMergeRequest': None}, {'autoMergeRequest': False},
            {'mergeable': 'CONFLICTING'}, {'mergeable': 'UNKNOWN'},
            {'mergeStateStatus': 'CLEAN'}, {'mergeStateStatus': 'BLOCKED'},
            {'state': 'CLOSED'}, {'state': 'MERGED'}, {'state': None},
            {'isDraft': True}, {'isDraft': None},
        ]
        scenario, urls = scenario_for([(REPO, change, {}) for change in changes] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_nonterminal_unknown_or_malformed_ci_is_skipped(self):
        checks = [[{'status': state}] for state in
                  ('IN_PROGRESS', 'QUEUED', 'PENDING', 'WAITING', 'REQUESTED', 'NEW_STATE')]
        checks += [[{'state': state}] for state in ('PENDING', 'EXPECTED', 'NEW_STATE')]
        checks += [[{}], [None], ['unexpected'], [{'status': 1}], None, {}]
        checks += [[{'status': 'COMPLETED'}, {'state': 'PENDING'}]]
        scenario, urls = scenario_for(
            [(REPO, {'statusCheckRollup': check}, {}) for check in checks] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_terminal_checks_need_not_have_passed_to_update_the_branch(self):
        checks = [[], [{'status': 'COMPLETED', 'conclusion': 'FAILURE'}]]
        checks += [[{'state': state}] for state in ('SUCCESS', 'FAILURE', 'ERROR')]
        scenario, urls = scenario_for([(REPO, {'statusCheckRollup': check}, {}) for check in checks])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', url] for url in urls])

    def test_malformed_author_or_dependabot_comments_cannot_stop_the_sweep(self):
        changes = [{'author': author} for author in
                   (None, 'unexpected', {}, {'login': None}, {'login': 1}, {'login': ''})]
        changes += [{'author': {'login': 'app/dependabot'}, 'comments': comments}
                    for comments in (None, {}, ['unexpected'], [{'body': 1}], [{}])]
        scenario, urls = scenario_for([(REPO, change, {}) for change in changes] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_invalid_json_and_failed_inspection_continue_to_the_next_pr(self):
        controls = [{'raw': value} for value in ('not json', '', '[]', 'null')]
        controls += [{'view_error': True}]
        scenario, urls = scenario_for([(REPO, {}, control) for control in controls] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])
        self.assertIn('::warning::', result.stdout)

    def test_each_failed_mutation_continues_to_a_later_healthy_pr(self):
        authors = ('app/dependabot', 'app/renovate', 'human-author')
        entries = []
        for author in authors:
            entries.extend([(REPO, {'author': {'login': author}}, {'mutation_error': True}),
                            (REPO, {}, {})])
        scenario, urls = scenario_for(entries)
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(len(mutations), len(entries))
        self.assertEqual(mutations[-1], ['pr', 'update-branch', urls[-1]])
        self.assertIn('::warning::', result.stdout)

    def test_private_or_unknown_visibility_never_reveals_raw_cli_details(self):
        confidential = f'{OWNER}/confidential-repo'
        for visibility in (True, None, 'false'):
            with self.subTest(visibility=visibility):
                scenario, urls = scenario_for([(confidential, {}, {})],
                                              repositories=[repository(confidential, visibility)])
                result, _, mutations, summary = self.run_workflow(scenario)
                self.assert_success(result)
                self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
                rendered = result.stdout + result.stderr + summary
                self.assertNotIn('confidential-repo', rendered)
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', rendered)
                identifier = hashlib.sha256(urls[0].encode()).hexdigest()[:12]
                self.assertIn(identifier, result.stdout)

    def test_missing_token_fails_before_api_calls(self):
        scenario, _ = scenario_for([])
        result, calls, mutations, _ = self.run_workflow(scenario, token='')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls, [])
        self.assertEqual(mutations, [])
        self.assertIn('GH_PAT', result.stdout)

    def test_no_open_nondraft_prs_exits_successfully(self):
        scenario, _ = scenario_for([(REPO, {}, {'listed_draft': True})])
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [])
        self.assertFalse(any(call[:2] == ['pr', 'view'] for call in calls))

    def test_partial_repository_discovery_is_not_treated_as_complete(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        scenario['discovery_error'] = True
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(mutations, [])
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)

    def test_partial_pr_listing_is_discarded_and_other_repositories_continue(self):
        later = f'{OWNER}/later-repo'
        scenario, urls = scenario_for([(REPO, {}, {}), (later, {}, {})],
                                      repositories=[repository(), repository(later)])
        scenario['listing_errors'] = [REPO]
        result, calls, mutations, summary = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[1]]])
        self.assertFalse(any(call[:3] == ['pr', 'view', urls[0]] for call in calls))
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)

    def test_summary_distinguishes_requests_updates_skips_and_failures(self):
        entries = [
            (REPO, {}, {}),
            (REPO, {'author': {'login': 'app/dependabot'}}, {}),
            (REPO, {'autoMergeRequest': None}, {}),
            (REPO, {'author': 'unavailable'}, {}),
            (REPO, {}, {'mutation_error': True}),
        ]
        scenario, _ = scenario_for(entries)
        result, _, _, summary = self.run_workflow(scenario)
        self.assert_success(result)
        rows = {}
        for line in summary.splitlines():
            cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
            if len(cells) == 2:
                rows[cells[0]] = cells[1]
        expected = {
            'Repositories discovered': '1', 'Repositories scanned': '1',
            'PRs discovered': '5', 'PRs inspected': '5',
            'Branches updated': '1', 'Dependabot rebase requests': '1',
            'PRs skipped': '1', 'PR operations failed': '2',
            'Repository listings failed': '0',
        }
        for label, value in expected.items():
            with self.subTest(label=label):
                self.assertEqual(rows.get(label), value, summary)
        self.assertIn('complete=true', result.stdout)


if __name__ == '__main__':
    unittest.main()
