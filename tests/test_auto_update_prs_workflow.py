"""Exercise the PR updater offline; every gh invocation reaches a local stub."""
from __future__ import annotations

from copy import deepcopy
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unittest
from urllib.parse import parse_qs, urlsplit

import yaml


ROOT = Path(__file__).resolve().parents[1]
OWNER = 'example-owner'
REPO = f'{OWNER}/example-repo'
HOME_REPO = 'edithatogo/repository-standards'
BASE_PR = {
    'author': {'login': OWNER, '__typename': 'User'},
    'labels': {'nodes': [{'name': 'automerge'}], 'pageInfo': {'hasNextPage': False}},
    'reviewThreads': {'nodes': [], 'pageInfo': {'hasNextPage': False}},
    'reviewDecision': None,
    'baseRefName': 'main',
    'headRefName': 'changes',
    'autoMergeRequest': {'enabledAt': '2026-01-01T00:00:00Z'},
    'mergeable': 'MERGEABLE',
    'mergeStateStatus': 'BEHIND',
    'statusCheckRollup': [{'__typename': 'CheckRun', 'isRequired': True,
                           'status': 'COMPLETED', 'conclusion': 'SUCCESS'}],
    'state': 'OPEN',
    'isDraft': False,
    'headRefOid': 'a' * 40,
    'baseRefOid': 'b' * 40,
}

# Pagination is simulated at the CLI boundary. Omitting --paginate returns only
# the first fixture page, so a one-page implementation cannot satisfy the tests.
GH_STUB = r"""import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ['FIXTURE_TEST_DIR'])
from test_auto_update_prs_workflow import _execute_gh_stub
scenario = json.loads(os.environ['FIXTURE_SCENARIO_JSON'])
history = Path(os.environ['FIXTURE_CALLS'])
calls = []
if history.is_file():
    calls = [json.loads(row) for row in history.read_text(encoding='utf-8').splitlines()]
rc = _execute_gh_stub(
    sys.argv[1:],
    scenario,
    os.environ.get('GH_TOKEN', ''),
    calls,
    sys.stdout,
    sys.stderr,
)
with history.open('a', encoding='utf-8') as log:
    log.write(json.dumps(calls[-1]) + '\n')
sys.exit(rc)
"""

GH_FIFO_CLIENT_TEMPLATE = """#!/bin/sh
set -eu
LC_ALL=C
dir={quoted_root}
tok=${{GH_TOKEN-}}
client=${{0##*/}}
if [ "$client" = python3 ] && [ "$3" != --query ]; then
  cat > "$dir/guard.stdin"
fi
{{
  printf '%d\\n' "${{#tok}}"
  printf '%s' "$tok"
  printf '%d\\n' "$#"
  for arg in "$@"; do
    printf '%d\\n' "${{#arg}}"
    printf '%s' "$arg"
  done
}} > "$dir/gh.req.bin"
printf '%s\\n' "$client" > "$dir/gh.req.fifo"
IFS= read -r rc < "$dir/gh.resp.fifo"
if [ -s "$dir/gh.out" ]; then cat "$dir/gh.out"; fi
if [ -s "$dir/gh.err" ]; then cat "$dir/gh.err" >&2; fi
exit "$rc"
"""


def inspection_url(args):
    fields = dict(field.split("=", 1) for field in args[3::2])
    return f"https://github.com/{fields['owner']}/{fields['name']}/pull/{fields['number']}"


def inspections(calls):
    return [inspection_url(c) for c in calls if c[:2] == ["api", "graphql"]]


def _execute_gh_stub(args, scenario, gh_token, calls, out, err):
    """In-process equivalent of GH_STUB for fast POSIX FIFO dispatch."""
    calls.append(list(args))
    if expected_tokens := scenario.get('expected_tokens'):
        is_mutation = (
            args[:2] in (['pr', 'comment'], ['pr', 'update-branch'])
            or (args[:1] == ['api'] and any(a.endswith('/update-branch') for a in args[1:]))
        )
        expected_tok = expected_tokens['write'] if is_mutation else expected_tokens['read']
        assert gh_token == expected_tok, (
            f'wrong token for {args[:3]}: got {gh_token!r}, want {expected_tok!r}'
        )
    try:
        if args[:2] == ['api', 'graphql']:
            url = inspection_url(args)
            listed = next(key for key in scenario['prs'] if key.lower() == url.lower())
            entry = scenario['prs'][listed]
            required = ('followRenames:false', 'author', 'mergeable', 'mergeStateStatus', 'autoMergeRequest',
                        'statusCheckRollup', 'isRequired(pullRequestId:$id)', 'state',
                        'checkSuites(first:100', 'defaultBranchRef', 'reviewThreads', 'labels', 'isDraft', 'headRefOid', 'baseRefOid',
                        'databaseId', 'isCrossRepository', 'contexts(first:100)', 'hasNextPage')
            assert args[3].startswith("query=query(") and all(k in args[3] for k in required)
            if entry.get('rate_limited'):
                print('HTTP 429: PRIVATE-DETAIL-SENTINEL', file=err)
                return 1
            if entry.get('view_error'):
                print('PRIVATE-DETAIL-SENTINEL ' + listed, file=err)
                return 1
            full_name = url.split('github.com/')[1].split('/pull/')[0]
            number = int(url.rsplit('/', 1)[1])
            assert args[-1] == f'id=PR_{number}'
            if calls.count(list(args)) > 1:
                entry = entry | entry.get('refresh', {})
            data = deepcopy(entry['data'])
            data.update(entry.get('overrides', {}))
            checks = data.pop('statusCheckRollup', None)
            commit = {'oid': entry.get('tip', data.get('headRefOid')), 'statusCheckRollup': {
                'state': entry.get('rollup', 'SUCCESS'),
                'contexts': {'totalCount': len(checks or []),
                             'pageInfo': {'hasNextPage': entry.get('more', False)}, 'nodes': checks}},
                'checkSuites': entry.get('suites', {'totalCount': 1, 'pageInfo': {'hasNextPage': False},
                             'nodes': [{'status': 'COMPLETED', 'conclusion': 'SUCCESS'}]})}
            for key in ('headRef', 'baseRef'):
                data.setdefault(key, {'name': data[key + 'Name'], 'prefix': 'refs/heads/',
                                      'target': {'oid': data.get(key + 'Oid')}})
            node = {'number': number, 'id': f'PR_{number}', 'isCrossRepository': False,
                    **data, 'commits': {'nodes': [{'commit': commit}]}}
            body = {'data': {'repository': {'pullRequest': node, 'nameWithOwner': full_name,
                    'defaultBranchRef': {'name': 'main', 'target': {'oid': data.get('baseRefOid')}},
                    'databaseId': repository(full_name)['id'], 'visibility': 'PUBLIC', 'isPrivate': False,
                    'isFork': False, 'isArchived': False, 'isDisabled': False, **entry.get("scope", {})}}}
            print(entry.get('raw',json.dumps(body)), file=out)
        elif args[:1] == ['api']:
            endpoint = next((arg.lstrip('/') for arg in args[1:]
                             if arg.lstrip('/').startswith(('users/', 'repos/', 'rate_limit'))), '')
            parsed = urlsplit(endpoint)
            query = parse_qs(parsed.query)
            # Include partial output before a failing page. Attempts must never concatenate it.
            incident = scenario.get('read_incident', {})
            if parsed.path == incident.get('path') and calls.count(list(args)) <= incident['failures']:
                assert args[:3] == ['api', '--method', 'GET']
                print('PRIVATE-DETAIL-SENTINEL', file=out)
                print('gh: PRIVATE-DETAIL-SENTINEL ' + incident['error'], file=err)
                return incident.get('exit', 1)
            if parsed.path == 'rate_limit':
                print(scenario.get('remaining', 5000), file=out)
            elif parsed.path.endswith('/update-branch'):
                url = 'https://github.com/' + parsed.path[len('repos/'):].replace('/pulls/', '/pull/').removesuffix('/update-branch')
                assert args[args.index('-f') + 1] == 'expected_head_sha=' + scenario['prs'][url]['data']['headRefOid']
                if scenario['prs'][url].get('head_at_update', scenario['prs'][url]['data']['headRefOid']) != scenario['prs'][url]['data']['headRefOid']:
                    print('HTTP 422: PRIVATE-DETAIL-SENTINEL stale head', file=err)
                    return 1
                if scenario['prs'][url].get('mutation_rate_limited'):
                    print('HTTP 429: PRIVATE-DETAIL-SENTINEL rate limit', file=err)
                    return 1
                if scenario['prs'][url].get('mutation_error'):
                    if scenario['prs'][url].get('mutation_error_502'):
                        print('HTTP 502: PRIVATE-DETAIL-SENTINEL bad gateway', file=err)
                    else:
                        print('gh: PRIVATE-DETAIL-SENTINEL (HTTP 503)', file=err)
                    return 1
            elif '/compare/' in parsed.path:
                print(scenario.get('compare_status', 'ahead'), file=out)
            elif parsed.path == 'repos/edithatogo/repository-standards':
                assert gh_token == 'fixture-read-only'
                if scenario.get('home_error'):
                    print('PRIVATE-DETAIL-SENTINEL', file=err)
                    return 1
                print(json.dumps(scenario['home_record']), file=out)
            elif parsed.path == f'users/{OWNER}':
                assert '--paginate' not in args and 'public_repos' in args[-1]
                count = sum(row['owner']['login'].lower() == OWNER
                            for page in scenario['repo_pages'] for row in page)
                profile = {'login': OWNER, 'id': 15080672, 'public_repos': scenario.get('public_count', count)}
                print(json.dumps(profile | scenario.get('owner_change', {})), file=out)
            elif parsed.path == f'users/{OWNER}/repos':
                assert '--jq' in args, args
                assert query.get('type') == ['owner'], args
                assert all(key in args[args.index('--jq')+1] for key in ('id','private','visibility','fork','archived','disabled','has_pull_requests'))
                assert query.get('per_page') == ['100'], args
                if scenario.get('discovery_transient_failures', 0) > 0:
                    scenario['discovery_transient_failures'] -= 1
                    print('HTTP 502: PRIVATE-DETAIL-SENTINEL bad gateway', file=err)
                    return 1
                if scenario.get('rate_limit_discovery'):
                    print('HTTP 429: PRIVATE-DETAIL-SENTINEL rate limit', file=err)
                    return 1
                pages = scenario['repo_pages']
                if '--paginate' not in args:
                    pages = pages[:1]
                for page in pages:
                    for repo in page:
                        print(json.dumps(repo | {'owner': repo['owner']['login']}), file=out)
                    if scenario.get('discovery_error'):
                        print('PRIVATE-DETAIL-SENTINEL', file=err)
                        return 1
            elif parsed.path.startswith('repos/') and parsed.path.endswith('/pulls'):
                assert query.get('state') == ['open'], args
                assert query.get('per_page') == ['100'], args
                repo = parsed.path[len('repos/'):-len('/pulls')]
                pages = scenario['pr_pages'].get(repo, [[]])
                if '--paginate' not in args:
                    pages = pages[:1]
                projection = args[args.index('--jq') + 1]
                for page in pages:
                    # Exercise the real projection, including the empty page.
                    result = subprocess.run(['jq', '-c', projection], input=json.dumps(page),
                                            capture_output=True, text=True, check=True)
                    print(result.stdout, file=out, end='')
                    if repo in scenario.get('listing_errors', []):
                        print('PRIVATE-DETAIL-SENTINEL ' + repo, file=err)
                        return 1
            elif parsed.path.startswith('repos/') and parsed.path.count('/') == 2:
                repo = next(r for page in scenario['repo_pages'] for r in page
                            if r['full_name']==parsed.path.removeprefix('repos/'))
                print(json.dumps(repo | {'owner': repo['owner']['login']} | scenario.get('live', {})), file=out)
            else:
                raise AssertionError('Unexpected API endpoint: ' + endpoint)
        elif args[:2] == ['pr', 'view']:
            assert args[args.index('--json') + 1] == 'headRefOid'
            print(scenario['prs'][args[2]].get('verified_head', 'c' * 40), file=out)
        elif args[:2] in (['pr', 'comment'], ['pr', 'update-branch']):
            if scenario['prs'][args[2]].get('mutation_rate_limited'):
                print('HTTP 429: PRIVATE-DETAIL-SENTINEL rate limit', file=err)
                return 1
            print('PRIVATE-DETAIL-SENTINEL ' + args[2], file=out)
            print('PRIVATE-DETAIL-SENTINEL branch-name', file=err)
            if scenario['prs'][args[2]].get('mutation_error'):
                return 1
        else:
            raise AssertionError('Unexpected gh command: ' + repr(args))
    except Exception:
        traceback.print_exc(file=err)
        return 1
    return 0


def _read_fifo_request(path: Path) -> tuple[str, list[str]]:
    with path.open('rb') as handle:
        tok_len = int(handle.readline().strip())
        gh_token = handle.read(tok_len).decode('utf-8')
        argc = int(handle.readline().strip())
        args = []
        for _ in range(argc):
            arg_len = int(handle.readline().strip())
            args.append(handle.read(arg_len).decode('utf-8'))
    return gh_token, args


def repository(name=REPO, private=False):
    return {'full_name': name, 'owner': {'login': name.split('/')[0]},
            'id': 1 + sum(map(ord, name)), 'owner_id': 15080672, 'private': private, 'visibility': 'public',
            'fork': False, 'archived': False, 'disabled': False, 'has_pull_requests': True}


def scenario_for(entries, *, repositories=None):
    """Build complete API pages from (repo, changes, control options) entries."""
    repos = repositories or [repository()]
    scenario = {'repo_pages': [repos], 'pr_pages': {}, 'prs': {}}
    urls = []
    for number, (name, changes, controls) in enumerate(entries, 1):
        url = f'https://github.com/{name}/pull/{number}'
        data = deepcopy(BASE_PR)
        data.update(deepcopy(changes))
        if isinstance(data['author'], dict):
            data['author'].setdefault('__typename', 'User')
        scenario['prs'][url] = {'data': data, **controls}
        pages = scenario['pr_pages'].setdefault(name, [[]])
        if len(pages[-1]) == 100:
            pages.append([])
        pages[-1].append({'html_url': url, 'number': number, 'node_id': f'PR_{number}',
                          'draft': controls.get('listed_draft', False)})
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

    def run_workflow(self, scenario, *, token='synthetic-fixture-token',
                     apply=True, scope='', requested=False, rotation=0, attempt=1,
                     pull_request='', expected_head='', mode=None, event=None,
                     dispatch_inputs=None, read_token='', home='', timeout=60, portable=False):
        with tempfile.TemporaryDirectory(prefix='auto-update-prs-test-') as directory:
            root = Path(directory)
            stub = root / 'gh'
            use_fifo = not portable and hasattr(os, 'mkfifo') and shutil.which('sh') is not None
            calls = []
            server = None
            req_fifo = root / 'gh.req.fifo'
            resp_fifo = root / 'gh.resp.fifo'
            req_bin = root / 'gh.req.bin'
            out_file = root / 'gh.out'
            err_file = root / 'gh.err'

            if use_fifo:
                # Reuse this interpreter for the real guard on the POSIX fast
                # path. Portable cases exercise the same CLI as a subprocess.
                import pr_branch_update_guard

                os.mkfifo(req_fifo, 0o600)
                os.mkfifo(resp_fifo, 0o600)

                def _serve_tools():
                    while True:
                        with req_fifo.open('r', encoding='utf-8') as rf:
                            cmd = rf.readline().strip()
                        if cmd not in ('gh', 'python3'):
                            break
                        out_buf = io.StringIO()
                        err_buf = io.StringIO()
                        try:
                            gh_token, args = _read_fifo_request(req_bin)
                            if cmd == 'gh':
                                rc = _execute_gh_stub(args, scenario, gh_token, calls, out_buf, err_buf)
                            else:
                                self.assertEqual(args[:2], [
                                    '-B', str(ROOT / 'scripts/pr_branch_update_guard.py')])
                                raw = b'' if args[2:] == ['--query'] else (root / 'guard.stdin').read_bytes()
                                rc = pr_branch_update_guard.main(args[2:], io.BytesIO(raw), out_buf)
                        except Exception:
                            traceback.print_exc(file=err_buf)
                            rc = 1
                        out_file.write_text(out_buf.getvalue(), encoding='utf-8')
                        err_file.write_text(err_buf.getvalue(), encoding='utf-8')
                        with resp_fifo.open('w', encoding='utf-8') as wf:
                            wf.write(f'{rc}\n')

                server = threading.Thread(target=_serve_tools, daemon=True)
                server.start()
                stub.write_text(
                    GH_FIFO_CLIENT_TEMPLATE.format(quoted_root=shlex.quote(str(root))),
                    encoding='utf-8',
                )
                (root / 'python3').symlink_to(stub)
            else:
                stub.write_text(f'#!{sys.executable} -B\n' + GH_STUB, encoding='utf-8')
            stub.chmod(0o700)
            pause = root / 'sleep'
            pause.write_text('#!/bin/sh\nexit 0\n')
            pause.chmod(0o700)
            event = event or ('workflow_dispatch' if requested or scope or pull_request
                             or expected_head or dispatch_inputs is not None else 'schedule')
            inputs = ({'repository': scope, 'pull_request': pull_request,
                       'expected_head': expected_head, 'apply': str(requested).lower()}
                      if dispatch_inputs is None else dispatch_inputs)
            (root / 'event.json').write_text(json.dumps({'inputs': inputs}))
            env = {
                'PATH': f'{root}:/usr/bin:/bin:/sbin',
                'LANG': 'C.UTF-8',
                'GH_TOKEN': token,
                'PR_READ_TOKEN': read_token,
                'GITHUB_REPOSITORY': home,
                'GITHUB_WORKSPACE': str(ROOT),
                'GITHUB_REPOSITORY_OWNER_ID': '15080672',
                'PR_OWNER': home.split('/')[0] if home else OWNER,
                'PR_APPLY_REQUESTED': str(requested).lower(),
                'PR_UPDATE_MODE': ('apply' if apply else '') if mode is None else mode,
                'GITHUB_EVENT_NAME': event,
                'GITHUB_EVENT_PATH': str(root / 'event.json'),
                'GITHUB_RUN_NUMBER': str(rotation),
                'GITHUB_RUN_ATTEMPT': str(attempt),
                'GITHUB_STEP_SUMMARY': str(root / 'summary.md'),
                'RUNNER_TEMP': str(root),
                'FIXTURE_SCENARIO_JSON': '' if use_fifo else json.dumps(scenario),
                'FIXTURE_CALLS': str(root / 'calls.jsonl'),
                'FIXTURE_TEST_DIR': str(Path(__file__).resolve().parent),
            }
            try:
                result = subprocess.run(
                    [shutil.which('bash'), '--noprofile', '--norc', '-e', '-o', 'pipefail'],
                    input=self.script, text=True, capture_output=True,
                    env=env, cwd=root, timeout=timeout)
            finally:
                if server is not None and server.is_alive():
                    try:
                        fd = os.open(resp_fifo, os.O_RDONLY | os.O_NONBLOCK)
                        os.close(fd)
                    except OSError:
                        pass
                    deadline = time.monotonic() + 2.0
                    while server.is_alive() and time.monotonic() < deadline:
                        try:
                            wfd = os.open(req_fifo, os.O_WRONLY | os.O_NONBLOCK)
                        except OSError:
                            time.sleep(0.01)
                            continue
                        try:
                            os.write(wfd, b'stop\n')
                        finally:
                            os.close(wfd)
                        break
                    server.join(timeout=5)
            if not use_fifo:
                calls = ([json.loads(line) for line in (root / 'calls.jsonl').read_text().splitlines()]
                         if (root / 'calls.jsonl').exists() else [])
            summary = ((root / 'summary.md').read_text()
                       if (root / 'summary.md').exists() else '')
            mutations = []
            for call in calls:
                if call[:2] in (['pr', 'comment'], ['pr', 'update-branch']):
                    mutations.append(call)
                elif call[:3] == ['api', '--method', 'PUT']:
                    url = 'https://github.com/' + call[3][len('repos/'):].replace('/pulls/', '/pull/').removesuffix('/update-branch')
                    mutations.append(['pr', 'update-branch', url])
            return result, calls, mutations, summary

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_canary_selects_one_pr_and_deduplicates_completed_listing(self):
        for duplicate in (False, True):
            scenario, urls = scenario_for([(REPO, {}, {}), (REPO, {}, {}),
                                           (REPO, {'author': {'login': 'app/dependabot'}}, {})])
            if duplicate:
                scenario['pr_pages'][REPO].append([scenario['pr_pages'][REPO][0][1]])
            with self.subTest(duplicate=duplicate):
                result, calls, mutations, summary = self.run_workflow(
                    scenario, mode='canary', requested=True, scope=REPO,
                    pull_request='2', expected_head='a' * 40)
                self.assert_success(result)
                self.assertEqual(mutations, [['pr', 'update-branch', urls[1]]])
                self.assertEqual(inspections(calls), [urls[1], urls[1]])
                self.assertIn('Scope: single-PR', summary)
                self.assertIn('| PRs discovered | 1 |', summary)

    def test_replay_refuses_writes_before_discovery_but_keeps_dry_run(self):
        scenario, urls = scenario_for([(REPO, {}, {})])
        for arguments in ({}, {'scope': REPO, 'requested': True},
                          {'mode': 'canary', 'scope': REPO, 'requested': True,
                           'pull_request': '1', 'expected_head': 'a' * 40}):
            for attempt in (2, '', '01'):
                with self.subTest(arguments=arguments, attempt=attempt):
                    result, calls, mutations, _ = self.run_workflow(scenario, attempt=attempt, **arguments)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(calls or mutations)
        result, calls, mutations, _ = self.run_workflow(scenario, attempt=2, apply=False)
        self.assert_success(result)
        self.assertEqual(inspections(calls), urls)
        self.assertFalse(mutations)

    def test_canary_selection_and_head_are_required_before_any_api_call(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        changes = ({'scope': ''}, {'pull_request': ''}, {'expected_head': ''},
                   {'pull_request': '0'}, {'pull_request': '01'}, {'pull_request': '-1'},
                   {'pull_request': '1.0'}, {'pull_request': '1; echo private'},
                   {'expected_head': 'f' * 39}, {'expected_head': 'F' * 40},
                   {'scope': REPO + '\nprivate'}, {'mode': ''}, {'mode': 'unknown'})
        for change in changes:
            args = dict(mode='canary', requested=True, scope=REPO,
                        pull_request='1', expected_head='a' * 40)
            args.update(change)
            with self.subTest(change=change):
                result, calls, mutations, _ = self.run_workflow(scenario, **args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
                self.assertEqual(mutations, [])

    def test_dispatch_selector_types_and_pairing_fail_closed(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        for inputs in ([], {'repository': None}, {'repository': 1}, {'pull_request': True},
                       {'expected_head': []}, {'repository': 'x' * 257},
                       {'pull_request': '1'}, {'expected_head': 'a' * 40}):
            with self.subTest(inputs=inputs):
                result, calls, mutations, _ = self.run_workflow(
                    scenario, apply=False, event='workflow_dispatch', dispatch_inputs=inputs)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
                self.assertEqual(mutations, [])

    def test_selected_missing_or_draft_pr_never_falls_back_to_neighbor(self):
        for missing in (False, True):
            scenario, urls = scenario_for([(REPO, {}, {'listed_draft': True}), (REPO, {}, {})])
            result, calls, mutations, summary = self.run_workflow(
                scenario, mode='canary', requested=True, scope=REPO,
                pull_request='99' if missing else '1', expected_head='a' * 40)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(mutations, [])
            self.assertFalse(inspections(calls))
            self.assertIn('| PR inspections failed | 1 |', summary)

    def test_expected_head_mismatch_and_native_race_never_retry_or_update_neighbor(self):
        for changes, controls, attempts in (({'headRefOid': 'd' * 40}, {}, 0),
                                            ({}, {'head_at_update': 'd' * 40}, 1)):
            scenario, urls = scenario_for([(REPO, changes, controls), (REPO, {}, {})])
            result, calls, mutations, summary = self.run_workflow(
                scenario, mode='canary', requested=True, scope=REPO,
                pull_request='1', expected_head='a' * 40)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(len(mutations), attempts)
            self.assertNotIn(urls[1], inspections(calls))
            self.assertIn('| Branch update requests accepted | 0 |', summary)
            self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)

    def test_canary_holds_bot_routes_without_atomic_expected_head(self):
        for author in ('app/dependabot', 'app/renovate'):
            scenario, _ = scenario_for([(REPO, {'author': {'login': author}}, {})])
            result, _, mutations, summary = self.run_workflow(
                scenario, mode='canary', requested=True, scope=REPO,
                pull_request='1', expected_head='a' * 40)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(mutations, [])
            self.assertIn('only owner PRs', result.stdout)
            self.assertIn('| PRs skipped | 1 |', summary)

    def test_canary_requires_one_confirmed_native_update_not_skip_or_pending(self):
        cases = (({'autoMergeRequest': None}, {}, 0),
                 ({'isDraft': True}, {}, 0),
                 ({'statusCheckRollup': [{'status': 'IN_PROGRESS'}]}, {}, 0),
                 ({}, {'verified_head': 'a' * 40}, 1))
        for changes, controls, accepted in cases:
            with self.subTest(changes=changes, controls=controls):
                scenario, _ = scenario_for([(REPO, changes, controls)])
                result, _, mutations, summary = self.run_workflow(
                    scenario, mode='canary', requested=True, scope=REPO,
                    pull_request='1', expected_head='a' * 40)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(mutations), accepted)
                self.assertIn('Canary qualification held', result.stdout)
                self.assertIn(f'| Branch update requests accepted | {accepted} |', summary)
                self.assertIn('| Branches updated (base ancestry observed) | 0 |', summary)
                self.assertIn(f'| Accepted updates awaiting confirmation | {accepted} |', summary)

    def test_scoped_dry_run_and_canary_schedule_never_write(self):
        scenario, urls = scenario_for([(REPO, {}, {}), (REPO, {}, {})])
        result, calls, mutations, summary = self.run_workflow(
            scenario, apply=False, scope=REPO, pull_request='2')
        self.assert_success(result)
        self.assertEqual(mutations, [])
        self.assertNotIn(urls[0], inspections(calls))
        self.assertEqual(result.stdout.count('WOULD UPDATE'), 1)
        self.assertIn('Mode: dry-run. Scope: single-PR', summary)
        result, _, mutations, _ = self.run_workflow(scenario, mode='canary', event='schedule')
        self.assert_success(result)
        self.assertEqual(mutations, [])

    def test_private_single_pr_scope_does_not_render_selector_or_head(self):
        # Even a commissioned single-PR dispatch cannot override the public boundary.
        fixture_repo = f'{OWNER}/private-canary'
        scenario, urls = scenario_for([(fixture_repo, {}, {})],
                                      repositories=[repository(fixture_repo, True)])
        result, _, mutations, summary = self.run_workflow(
            scenario, mode='canary', requested=True, scope=fixture_repo,
            pull_request='1', expected_head='a' * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(mutations, [])
        rendered = result.stdout + result.stderr + summary
        self.assertNotIn(fixture_repo, rendered)
        self.assertNotIn('a' * 40, rendered)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', rendered)
        for field in ('PR_SCOPE', 'PR_NUMBER', 'PR_EXPECTED_HEAD'):
            self.assertNotIn(field, self.step['env'])

    def test_external_guard_matches_fifo_policy_and_refresh(self):
        entries = [
            (REPO, {}, {}),
            (REPO, {}, {'refresh': {'rollup': 'PENDING'}}),
            (REPO, {'labels': None}, {}),
            (REPO, {}, {'raw': '{"data":{},"data":{}}'}),
        ]
        scenario, urls = scenario_for(entries)
        observed = []
        for portable in (True, False):
            result, calls, mutations, summary = self.run_workflow(scenario, portable=portable)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
            self.assertIn('PR inspection incomplete', summary)
            self.assertIn('branch tips or eligibility changed', result.stdout)
            observed.append((result.stdout, result.stderr, summary, calls))
        self.assertEqual(*observed)

    def test_checks_and_local_holds_block_writes(self):
        changes = [
            {'statusCheckRollup': []},
            {'statusCheckRollup': [{'status': 'COMPLETED', 'conclusion': 'FAILURE',
                                    '__typename': 'CheckRun', 'isRequired': True}]},
            {'statusCheckRollup': [{'__typename': 'StatusContext', 'state': 'FAILURE',
                                    'isRequired': True}]},
            {'labels': {'pageInfo': {'hasNextPage': False}, 'nodes': [{'name': 'hold'}]}},
        ]
        scenario, _ = scenario_for([(REPO, change, {}) for change in changes])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertFalse(mutations)

    def test_requested_schedule_and_credential_boundaries(self):
        workflow = self.workflow
        self.assertEqual(workflow['name'], 'Auto-Update PR Branches')
        self.assertEqual(set(workflow['on']), {'schedule', 'workflow_dispatch'})
        self.assertEqual(workflow['on']['schedule'], [{'cron': '7,37 * * * *'}])
        self.assertEqual(workflow['permissions'], {})
        self.assertEqual(workflow['concurrency'], {
            'group': 'auto-update-prs', 'cancel-in-progress': 'false'})
        job = workflow['jobs']['update-prs']
        self.assertEqual(job['runs-on'], 'ubuntu-latest')
        self.assertEqual(job['timeout-minutes'], '30')
        self.assertIn('github.event.repository.default_branch', job['if'])
        self.assertIn('edithatogo/repository-standards', job['if'])
        self.assertEqual(workflow['on']['workflow_dispatch']['inputs']['apply']['default'], 'false')
        self.assertIn('vars.PR_BRANCH_UPDATE_MODE', self.step['env']['PR_UPDATE_MODE'])
        self.assertEqual(self.step['env']['PR_APPLY_REQUESTED'], '${{ inputs.apply == true }}')
        self.assertIn('GITHUB_EVENT_PATH', self.script)
        self.assertEqual(self.step['env']['GH_TOKEN'], '${{ secrets.GH_PAT }}')
        self.assertNotIn('gh search', self.script)
        self.assertNotIn('--limit', self.script)

    def test_paginates_repositories_and_more_than_100_prs(self):
        second = f'{OWNER}/later-public-repo'
        entries = [(REPO, {}, {}) for _ in range(101)] + [(second, {}, {})]
        scenario, urls = scenario_for(entries,
                                      repositories=[repository(), repository(second)])
        scenario['repo_pages'] = [[repository()], [repository(second)]]
        # This stress fixture starts over 400 separate mock CLI processes.
        # Allow slow hosts more time without changing the live workflow limits.
        result, calls, mutations, _ = self.run_workflow(scenario, timeout=180)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', url] for url in urls])
        api_calls = [call for call in calls if call[0] == 'api' and '--paginate' in call]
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

    def test_leave_dependency_branches_to_their_owner(self):
        authors = ['dependabot[bot]', 'app/dependabot', 'dependabot',
                   'renovate[bot]', 'app/renovate', 'renovate', 'another-user']
        entries = [(REPO, {'author': {'login': author}}, {}) for author in authors]
        entries += [(REPO, {'author': {'login': OWNER, '__typename': 'Bot'}}, {}), (REPO, {}, {})]
        scenario, urls = scenario_for(entries)
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])
        self.assertFalse(any(c[:2] in (['pr', 'comment'], ['pr', 'update-branch']) for c in calls))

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
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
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
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_ambiguous_check_pages_and_scope_changes_prevent_updates(self):
        entries = [(REPO, {}, options) for options in (
            {'more': True}, {'tip': 'e' * 40}, {'scope': {'isPrivate': True}},
            {'scope': {'databaseId': -1}}, {'scope': {'isFork': True}},
        )] + [(REPO, {'isCrossRepository': True}, {}), (REPO, {}, {})]
        scenario, urls = scenario_for(entries)
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_required_checks_and_complete_suites_are_bound_to_the_head(self):
        success = {'__typename': 'StatusContext', 'state': 'SUCCESS', 'isRequired': True}
        optional = dict(success, isRequired=False)
        entries = [
            (REPO, {'statusCheckRollup': [optional]}, {}),
            (REPO, {'statusCheckRollup': [success, dict(optional, state='ERROR')]}, {}),
            (REPO, {'statusCheckRollup': [success]}, {'rollup': 'PENDING'}),
            (REPO, {}, {'rollup': 'FAILURE'}),
            (REPO, {}, {'suites': {'nodes': [{'status': 'COMPLETED', 'conclusion': 'STARTUP_FAILURE'}],
                                  'totalCount': 1, 'pageInfo': {'hasNextPage': False}}}),
            (REPO, {'statusCheckRollup': [success]}, {}),
        ]
        scenario, urls = scenario_for(entries)
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_local_review_and_default_ref_hold_the_update(self):
        page = {'pageInfo': {'hasNextPage': False}}
        changes = [
            {'labels': dict(page, nodes=[])},
            {'labels': dict(page, nodes=[{'name': 'automerge'}, {'name': 'AGENT:HOLD'}])},
            {'labels': {'pageInfo': {'hasNextPage': True}, 'nodes': [{'name': 'automerge'}]}},
            {'reviewThreads': dict(page, nodes=[{'isResolved': False}])},
            {'reviewDecision': 'CHANGES_REQUESTED'}, {'baseRefName': 'release'},
            {'headRef': None}, {'baseRef': None},
        ]
        scenario, urls = scenario_for([(REPO, change, {}) for change in changes] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_refresh_refuses_changed_identity_checks_or_either_branch_tip(self):
        changes = [
            {'overrides': {'headRefOid': 'e' * 40}}, {'overrides': {'baseRefOid': 'c' * 40}},
            {'overrides': {'isDraft': True}}, {'overrides': {'autoMergeRequest': None}},
            {'overrides': {'id': 'different'}}, {'overrides': {'reviewDecision': 'REVIEW_REQUIRED'}},
            {'overrides': {'labels': None}}, {'scope': {'defaultBranchRef': {'name': 'main', 'target': {'oid': 'd' * 40}}}},
            {'scope': {'isPrivate': True}}, {'rollup': 'PENDING'}, {'suites': None},
            {'more': True}, {'raw': 'not-json'},
        ]
        scenario, urls = scenario_for([(REPO, {}, {'refresh': c}) for c in changes] + [(REPO, {}, {})])
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(inspections(calls), [url for url in urls for _ in range(2)])
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_malformed_author_cannot_stop_the_sweep(self):
        changes = [{'author': author} for author in
                   (None, 'unexpected', {}, {'login': None}, {'login': 1}, {'login': ''})]
        scenario, urls = scenario_for([(REPO, change, {}) for change in changes] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])

    def test_invalid_json_and_failed_inspection_continue_to_the_next_pr(self):
        controls = [{'raw': value} for value in ('not json', '', '[]', 'null')]
        controls += [{'view_error': True}]
        scenario, urls = scenario_for([(REPO, {}, control) for control in controls] + [(REPO, {}, {})])
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[-1]]])
        self.assertIn('::warning::', result.stdout)

    def test_each_failed_mutation_continues_to_a_later_healthy_pr(self):
        entries = [(REPO, {}, {'mutation_error': True}), (REPO, {}, {})] * 3
        scenario, urls = scenario_for(entries)
        result, _, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(mutations), len(entries))
        self.assertEqual(mutations[-1], ['pr', 'update-branch', urls[-1]])
        self.assertIn('::warning::', result.stdout)

    def test_failed_update_cannot_report_a_successful_run(self):
        scenario, urls = scenario_for([(REPO, {}, {'mutation_error': True})])
        result, _, mutations, summary = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
        self.assertIn('complete=true', result.stdout)
        self.assertIn('::error::', result.stdout)
        self.assertIn('| Branch update requests accepted | 0 |', summary)
        self.assertIn('| Branches updated (base ancestry observed) | 0 |', summary)
        self.assertIn('| PR operations failed | 1 |', summary)

    def test_private_or_unknown_visibility_never_reveals_raw_cli_details(self):
        confidential = f'{OWNER}/confidential-repo'
        for visibility in (True, None, 'false'):
            with self.subTest(visibility=visibility):
                scenario, urls = scenario_for([(confidential, {}, {})],
                                              repositories=[repository(confidential, visibility)])
                result, _, mutations, summary = self.run_workflow(scenario)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(mutations, [])
                rendered = result.stdout + result.stderr + summary
                self.assertNotIn('confidential-repo', rendered)
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', rendered)
                self.assertNotIn(urls[0], rendered)

    def test_inapplicable_repos_are_excluded_before_pr_listing(self):
        inactive = [repository(f'{OWNER}/exclude-{i}') | row for i, row in enumerate([
            {'archived': True}, {'disabled': True}, {'has_pull_requests': False}, {'fork': True}])]
        scenario, _ = scenario_for([], repositories=[repository(), *inactive])
        result, calls, mutations, summary = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertFalse(mutations)
        self.assertIn('| Repositories excluded | 4 |', summary)
        self.assertIn('repositories=1/1', result.stdout)
        self.assertNotIn('exclude-', str(calls))

    def test_missing_scope_fields_or_changed_live_identity_block_writes(self):
        for key in ('id', 'has_pull_requests', 'visibility', 'fork', 'archived', 'disabled'):
            with self.subTest(key=key):
                row = repository()
                del row[key]
                scenario, _ = scenario_for([(REPO, {}, {})], repositories=[row])
                result, _, mutations, _ = self.run_workflow(scenario)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(mutations)
        for live in ({'private':True}, {'id': 808}, {'has_pull_requests':False}, {'archived':True}):
            scenario, _ = scenario_for([(REPO, {}, {})])
            scenario['live'] = live
            result, _, mutations, _ = self.run_workflow(scenario)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(mutations)

    def test_scheduled_and_explicit_home_reads_need_no_estate_secret(self):
        job = self.workflow['jobs']['update-prs']
        self.assertEqual(job['permissions'], {'contents': 'write', 'pull-requests': 'write',
                                             'checks': 'read', 'statuses': 'read'})
        self.assertEqual(self.step['env']['PR_READ_TOKEN'], '${{ github.token }}')
        rows = [(HOME_REPO, {'author': {'login': login}}, {})
                for login in ('edithatogo', 'dependabot', 'renovate')]
        scenario, urls = scenario_for(rows + [(REPO, {}, {})])
        scenario['home_record'] = repository(HOME_REPO) | {'owner': 'edithatogo'}
        for scope in ('', HOME_REPO):
            with self.subTest(scope=scope):
                result, calls, mutations, summary = self.run_workflow(
                    scenario, token='', mode='', read_token='fixture-read-only',
                    home=HOME_REPO, scope=scope)
                self.assert_success(result)
                self.assertFalse(mutations)
                self.assertEqual(inspections(calls), urls[:3])
                self.assertNotIn('user/repos', str(calls))
                self.assertNotIn('fixture-read-only', result.stdout + result.stderr + summary)
                self.assertIn('home-only', summary)
                self.assertIn('estate coverage unavailable', summary)
                self.assertIn('| Eligible PRs | 1 |', summary)
                self.assertIn('apply=false', result.stdout)

    def test_read_token_cannot_replace_estate_or_apply_credential(self):
        scenario, _ = scenario_for([])
        defaults = dict(token='', mode='', read_token='fixture-read-only', home=HOME_REPO)
        for change in ({'home': REPO}, {'mode': 'apply'}, {'mode': 'canary'},
                       {'mode': 'typo'}, {'event': 'workflow_dispatch'}, {'event': 'push'},
                       {'scope': REPO}, {'scope': HOME_REPO, 'requested': True},
                       {'scope': HOME_REPO, 'requested': True, 'mode': 'apply'},
                       {'scope': HOME_REPO, 'requested': True, 'mode': 'canary',
                        'pull_request': '1', 'expected_head': 'a' * 40}, {'read_token': ''}):
            with self.subTest(change=change):
                result, calls, mutations, _ = self.run_workflow(scenario, **(defaults | change))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
                self.assertFalse(mutations)

    def test_home_inventory_and_inspection_fail_closed(self):
        row = repository(HOME_REPO) | {'owner': 'edithatogo'}
        for overrides in ({'home_error': True}, {'home_record': row | {'owner': 'elsewhere'}},
                          {'home_record': row | {'full_name': HOME_REPO + '-other'}},
                          {'remaining': 0}, {'listing_errors': [HOME_REPO]}, {}):
            with self.subTest(overrides=overrides):
                scenario, _ = scenario_for([(HOME_REPO, {}, {'view_error': True})])
                scenario.update({'home_record': row} | overrides)
                result, calls, mutations, summary = self.run_workflow(
                    scenario, token='', mode='', read_token='fixture-read-only', home=HOME_REPO)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(mutations)
                self.assertNotIn('user/repos', str(calls))
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)
                if not overrides:
                    self.assertIn('| PR inspections failed | 1 |', summary)
                else:
                    self.assertFalse(inspections(calls))

    def test_zero_exit_before_enumeration_is_not_a_success(self):
        marker = 'trap finish EXIT'
        self.assertIn(marker, self.script)
        self.script = self.script.replace(marker, marker + '\nexit 0', 1)
        result, calls, mutations, summary = self.run_workflow(scenario_for([])[0])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Coverage: incomplete', summary)
        self.assertEqual(calls, [])
        self.assertFalse(mutations)

    def test_listing_must_match_repository_literally_before_reading_a_pr(self):
        for other in (REPO.upper(), REPO + '-other', REPO + '*'):
            with self.subTest(other=other):
                scenario, urls = scenario_for([(REPO, {}, {})])
                listed = urls[0].replace(REPO, other)
                scenario['pr_pages'][REPO][0][0]['html_url'] = listed
                scenario['prs'][listed] = scenario['prs'].pop(urls[0])
                result, calls, mutations, _ = self.run_workflow(scenario, apply=False)
                read = inspections(calls)
                if other == REPO.upper():
                    self.assert_success(result)
                    self.assertEqual(read, urls)
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(read, [])
                self.assertFalse(mutations)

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
        self.assertFalse(inspections(calls))

    def test_sweep_holds_repeated_pages_before_any_update_in_that_repository(self):
        later = f'{OWNER}/later-repo'
        scenario, urls = scenario_for([(REPO, {}, {}), (later, {}, {})],
                                      repositories=[repository(), repository(later)])
        scenario['pr_pages'][REPO].append(deepcopy(scenario['pr_pages'][REPO][0]))
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(inspections(calls), [urls[1], urls[1]])
        self.assertEqual(mutations, [['pr', 'update-branch', urls[1]]])
        self.assertIn('repositories=1/2', result.stdout)
        self.assertIn('listing failures=1; complete=false', result.stdout)

    def test_selection_holds_if_repeated_records_disagree_on_draft_state(self):
        scenario, _ = scenario_for([(REPO, {}, {}), (REPO, {}, {})])
        pages = scenario['pr_pages'][REPO]
        pages.append([pages[0][0] | {'draft': True}])
        result, calls, mutations, _ = self.run_workflow(
            scenario, mode='canary', scope=REPO, requested=True,
            pull_request='1', expected_head='a' * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(inspections(calls), [])
        self.assertEqual(mutations, [])
        self.assertIn('listing failures=1', result.stdout)

    def test_selected_pr_node_identity_must_agree_across_pages(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        pages = scenario['pr_pages'][REPO]
        pages.append([pages[0][0] | {'node_id': 'PR_other'}])
        result, calls, mutations, _ = self.run_workflow(
            scenario, mode='canary', scope=REPO, requested=True,
            pull_request='1', expected_head='a' * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(mutations or inspections(calls))

    def test_incomplete_pr_rows_hold_the_entire_listing(self):
        for change in ({'draft': None}, {'draft': 'false'}, {'number': 1.5},
                       {'number': 3}, {'number': '2'},
                       {'node_id': None}, {'node_id': 'PR_1'}, {'node_id': ''},
                       {'node_id': 'PR_2\n'}, {'node_id': 'PR_2\textra'},
                       {'html_url': 'PRIVATE-DETAIL-SENTINEL'}):
            with self.subTest(change=change):
                scenario, _ = scenario_for([(REPO, {}, {}), (REPO, {}, {})])
                scenario['pr_pages'][REPO][0][1].update(change)
                result, calls, mutations, summary = self.run_workflow(scenario)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(inspections(calls), [])
                self.assertEqual(mutations, [])
                self.assertIn('repositories=0/1', result.stdout)
                self.assertIn('listing failures=1', result.stdout)
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)

    def test_no_page_is_distinct_from_one_empty_page(self):
        for pages in ([], [[]]):
            with self.subTest(pages=pages):
                scenario, _ = scenario_for([])
                scenario['pr_pages'][REPO] = pages
                result, calls, mutations, _ = self.run_workflow(scenario, portable=True)
                self.assertEqual(result.returncode == 0, bool(pages))
                self.assertIn('repositories=' + ('1/1' if pages else '0/1'), result.stdout)
                self.assertEqual(inspections(calls), [])
                self.assertEqual(mutations, [])

    def test_listing_transient_read_discards_partial_pages_before_retry(self):
        for path, stage, error, rc in (
            (f'users/{OWNER}/repos', 'repository inventory', '(HTTP 502)', 1),
            (f'users/{OWNER}', 'public count', 'HTTP 503: busy', 1),
            (f'repos/{REPO}/pulls', 'PR listing', '', 124),
        ):
            with self.subTest(stage=stage):
                scenario, urls = scenario_for([(REPO, {}, {})])
                scenario['read_incident'] = dict(path=path, failures=1, error=error, exit=rc)
                # A separate process per call must preserve the retry history too.
                result, calls, mutations, summary = self.run_workflow(
                    scenario, portable=stage == 'public count')
                self.assert_success(result)
                self.assertEqual(inspections(calls), urls * 2)
                self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
                self.assertIn(stage, result.stderr)
                self.assertIn('attempt 1', result.stderr)
                self.assertIn('timeout' if rc == 124 else error.split('HTTP ')[1][:3], result.stderr)
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)

    def test_listing_bounds_retries_and_holds_after_exhaustion(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        scenario['read_incident'] = dict(path=f'users/{OWNER}/repos', failures=3, error='(HTTP 504)')
        result, calls, mutations, summary = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sum('--paginate' in args for args in calls), 3)
        self.assertFalse(inspections(calls) or mutations)
        self.assertIn('attempt 3', result.stderr)
        self.assertIn('Inventory: listing failed', summary)
        self.assertIn('Coverage: incomplete', summary)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)

    def test_listing_rate_limits_access_errors_and_unknown_fail_without_retry(self):
        for error in ('(HTTP 401)', '(HTTP 403)', '(HTTP 404)', '(HTTP 429)',
                      'secondary rate limit (HTTP 403)', 'unrecognized CLI error'):
            with self.subTest(error=error):
                scenario, _ = scenario_for([(REPO, {}, {})])
                scenario['read_incident'] = dict(path=f'users/{OWNER}/repos', failures=1, error=error)
                result, calls, mutations, summary = self.run_workflow(scenario)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(sum('--paginate' in args for args in calls), 1)
                self.assertIn('repository inventory', result.stderr)
                self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)
                self.assertFalse(mutations or inspections(calls))

    def test_listing_count_is_checked_before_scope_or_eligibility(self):
        for count in (None, 1, 3, '2', True, 1.5):
            with self.subTest(count=count):
                scenario, _ = scenario_for([(REPO, {}, {})], repositories=[
                    repository(), repository(f'{OWNER}/excluded') | {'has_pull_requests': False}])
                scenario['public_count'] = count
                result, calls, mutations, summary = self.run_workflow(scenario, scope=REPO)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(mutations or inspections(calls))
                self.assertIn('Coverage: incomplete', summary)

    def test_listing_holds_on_owner_rename_or_transfer(self):
        for profile, row in (({'login': 'elsewhere'}, {}), ({'id': 42}, {}), ({}, {'owner_id': 41})):
            with self.subTest(profile=profile, row=row):
                scenario, _ = scenario_for([(REPO, {}, {})], repositories=[repository() | row])
                scenario['owner_change'] = profile
                result, calls, mutations, summary = self.run_workflow(scenario)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(mutations or inspections(calls))
                self.assertIn('Coverage: incomplete', summary)

    def test_listing_does_not_retry_a_transient_mutation_failure(self):
        scenario, _ = scenario_for([(REPO, {}, {'mutation_error': True})])
        result, calls, mutations, summary = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sum('--method' in a and 'PUT' in a for a in calls), 1)
        self.assertEqual(len(mutations), 1)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr + summary)

    def test_partial_repository_discovery_is_not_treated_as_complete(self):
        scenario, _ = scenario_for([(REPO, {}, {})])
        scenario['discovery_error'] = True
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 2)  # quota preflight and failed inventory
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
        self.assertNotIn(urls[0], inspections(calls))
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
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = {}
        for line in summary.splitlines():
            cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
            if len(cells) == 2:
                rows[cells[0]] = cells[1]
        expected = {
            'Repositories discovered': '1', 'Repositories scanned': '1',
            'PRs discovered': '5', 'PR inspections attempted': '5', 'PRs inspected': '4',
            'PR inspections failed': '1', 'Eligible PRs': '2',
            'Branch update requests accepted': '1',
            'Branches updated (base ancestry observed)': '1',
            'Accepted updates awaiting confirmation': '0', 'Dependabot rebase requests': '0',
            'PRs skipped': '2', 'PR operations failed': '2',
            'Repository listings failed': '0',
        }
        for label, value in expected.items():
            with self.subTest(label=label):
                self.assertEqual(rows.get(label), value, summary)
        self.assertIn('complete=true', result.stdout)
        self.assertIn('PR inspection incomplete', summary)

    def test_dry_run_has_no_mutations_and_reports_eligible_prs(self):
        entries = [(REPO, {'author': {'login': author}}, {}) for author in
                   (OWNER, 'app/dependabot', 'app/renovate')]
        scenario, _ = scenario_for(entries)
        result, _, mutations, summary = self.run_workflow(scenario, apply=False)
        self.assert_success(result)
        self.assertEqual(mutations, [])
        self.assertEqual(result.stdout.count('WOULD UPDATE'), 1)
        self.assertIn('Mode: dry-run', summary)

    def test_scoped_apply_requires_authorization_and_visible_owned_repository(self):
        other = f'{OWNER}/other-repo'
        scenario, urls = scenario_for([(REPO, {}, {}), (other, {}, {})],
                                      repositories=[repository(), repository(other)])
        denied, calls, mutations, _ = self.run_workflow(scenario, apply=False, requested=True)
        self.assertNotEqual(denied.returncode, 0)
        self.assertEqual(calls, [])
        self.assertEqual(mutations, [])
        result, _, mutations, summary = self.run_workflow(scenario, scope=other, requested=True)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[1]]])
        self.assertIn('Scope: single-repository', summary)
        absent, _, mutations, _ = self.run_workflow(scenario, scope='foreign/missing')
        self.assertNotEqual(absent.returncode, 0)
        self.assertEqual(mutations, [])

    def test_accepted_update_without_ancestry_is_pending_not_confirmed(self):
        scenario, _ = scenario_for([(REPO, {}, {'verified_head': 'a' * 40}),
                                    (REPO, {}, {})])
        scenario['compare_status'] = 'diverged'
        result, calls, mutations, summary = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(len(mutations), 2)
        self.assertTrue(any(c[:3] == ['api', '--method', 'PUT'] and
                            'expected_head_sha=' + 'a' * 40 in c for c in calls))
        self.assertIn('| Branch update requests accepted | 2 |', summary)
        self.assertIn('| Branches updated (base ancestry observed) | 0 |', summary)
        self.assertIn('| Accepted updates awaiting confirmation | 2 |', summary)

    def test_quota_reserve_and_rate_limit_stop_without_later_mutations(self):
        scenario, _ = scenario_for([(REPO, {}, {'rate_limited': True}), (REPO, {}, {})])
        result, _, mutations, summary = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(mutations, [])
        self.assertIn('Coverage: incomplete', summary)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)
        scenario['remaining'] = 49
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(mutations, [])

    def test_native_run_number_rotates_repository_start(self):
        other = f'{OWNER}/other-repo'
        scenario, urls = scenario_for([(REPO, {}, {}), (other, {}, {})],
                                      repositories=[repository(), repository(other)])
        result, _, mutations, _ = self.run_workflow(scenario, rotation=1)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[1]], ['pr', 'update-branch', urls[0]]])

    def test_transient_discovery_retry_rate_limit_and_no_mutation_retry(self):
        if not (hasattr(os, 'mkfifo') and shutil.which('sh')):
            self.skipTest('FIFO harness required for stateful retry counts')
        scenario, urls = scenario_for([(REPO, {}, {})])
        scenario['discovery_transient_failures'] = 1
        result, calls, mutations, _ = self.run_workflow(scenario)
        self.assert_success(result)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
        discovery_calls = [c for c in calls if any(f'users/{OWNER}/repos' in a for a in c)]
        self.assertEqual(len(discovery_calls), 2)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)

        rl_scenario, _ = scenario_for([(REPO, {}, {})])
        rl_scenario['rate_limit_discovery'] = True
        result, calls, mutations, _ = self.run_workflow(rl_scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 2)
        self.assertEqual(mutations, [])
        self.assertIn('rate limit', result.stdout.lower())
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)

        mut_scenario, urls = scenario_for([(REPO, {}, {'mutation_error': True, 'mutation_error_502': True})])
        result, _, mutations, _ = self.run_workflow(mut_scenario)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
        self.assertIn('reason=http_5xx', result.stdout)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)

    def test_estate_apply_uses_read_token_for_reads_and_pat_only_for_mutations(self):
        rows = [
            (REPO, {'author': {'login': OWNER}}, {}),
            (REPO, {'author': {'login': 'renovate[bot]', '__typename': 'Bot'}}, {}),
            (REPO, {'author': {'login': 'dependabot[bot]', '__typename': 'Bot'}}, {}),
        ]
        scenario, urls = scenario_for(rows)
        scenario['expected_tokens'] = {
            'read': 'fixture-read-token',
            'write': 'fixture-write-pat',
        }
        result, calls, mutations, _ = self.run_workflow(
            scenario,
            token='fixture-write-pat',
            read_token='fixture-read-token',
            mode='apply',
            event='schedule',
        )
        self.assert_success(result)
        # Only the enrolled owner's native branch may be updated.
        self.assertEqual(mutations, [['pr', 'update-branch', urls[0]]])
        self.assertEqual(len([c for c in calls if c[:3] == ['api', '--method', 'PUT']]), 1)
        self.assertFalse(any(c[0] == 'pr' and c[1] in {'comment', 'update-branch'} for c in calls))
        self.assertTrue(any('rate_limit' in c for c in calls))
        self.assertTrue(any(f'users/{OWNER}/repos' in a for c in calls for a in c))
        self.assertTrue(any(c[:2] == ['api', 'graphql'] for c in calls))
        self.assertTrue(any(c[:2] == ['pr', 'view'] for c in calls))
        self.assertTrue(any('/compare/' in a for c in calls for a in c))
        self.assertNotIn('fixture-read-token', result.stdout + result.stderr)
        self.assertNotIn('fixture-write-pat', result.stdout + result.stderr)

    def test_failed_split_read_never_falls_back_to_the_write_client(self):
        for portable in (False, True):
            with self.subTest(portable=portable):
                scenario, _ = scenario_for([(REPO, {}, {'rate_limited': True})])
                scenario['expected_tokens'] = {'read': 'fixture-read', 'write': 'fixture-write'}
                result, calls, mutations, _ = self.run_workflow(
                    scenario, mode='apply', token='fixture-write',
                    read_token='fixture-read', portable=portable)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len([c for c in calls if c[:2] == ['api', 'graphql']]), 1)
                self.assertFalse(mutations)
                self.assertIn('rate limit', (result.stdout + result.stderr).lower())
                for marker in ('fixture-read', 'fixture-write', 'PRIVATE-DETAIL-SENTINEL'):
                    self.assertNotIn(marker, result.stdout + result.stderr)

    def test_mutation_rate_limit_stops_without_touching_next_pr(self):
        rows = [
            (REPO, {'author': {'login': 'renovate[bot]'}}, {'mutation_rate_limited': True}),
            (REPO, {}, {'mutation_rate_limited': True}),
            (REPO, {}, {}),
        ]
        scenario, urls = scenario_for(rows)
        scenario['expected_tokens'] = {
            'read': 'fixture-read-token',
            'write': 'fixture-write-pat',
        }
        result, calls, mutations, summary = self.run_workflow(
            scenario,
            token='fixture-write-pat',
            read_token='fixture-read-token',
            mode='apply',
            event='schedule',
        )
        self.assertNotEqual(result.returncode, 0)
        # Leave the bot branch alone. Limit the first eligible write to one
        # native request and stop before inspecting the following PR.
        self.assertEqual(inspections(calls), [urls[0], urls[1], urls[1]])
        self.assertEqual(mutations, [['pr', 'update-branch', urls[1]]])
        self.assertFalse(any(c[:2] in (['pr', 'comment'], ['pr', 'update-branch']) for c in calls))
        self.assertIn('complete=false', result.stdout)
        self.assertIn('| Branch update requests accepted | 0 |', summary)
        self.assertIn('rate limit', result.stdout.lower())
        self.assertNotIn('fixture-write-pat', result.stdout + result.stderr)
        self.assertNotIn('fixture-read-token', result.stdout + result.stderr)
        self.assertNotIn('PRIVATE-DETAIL-SENTINEL', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
