"""Native-shaped provider observations for the advisory watchdog, no network."""

import base64
import copy
import hashlib
import unittest
from urllib.parse import parse_qs, urlsplit

from merge_conflict_watchdog import assess_health
from merge_conflict_watchdog_provider import observe_provider

ROOT = '/repos/owner/example'
PATH = '.github/workflows/observe.yml'
RAW = b'name: synthetic observer\n'
NOW = '2026-12-06T02:10:00Z'
EXPECTED = dict(repository_id=12, workflow_id=34, revision='a' * 40,
                ref='refs/heads/main', workflow_sha256=hashlib.sha256(RAW).hexdigest(),
                policy_sha256='b' * 64, event='schedule')
BLOB = hashlib.sha1(b'blob ' + str(len(RAW)).encode() + b'\0' + RAW,
                    usedforsecurity=False).hexdigest()


class ProviderFixture:
    def __init__(self):
        self.repo = dict(id=12, full_name='owner/example', default_branch='main',
                         archived=False, disabled=False)
        self.ref = dict(ref='refs/heads/main', object=dict(type='commit', sha='a' * 40))
        self.workflow = dict(id=34, path=PATH, state='active')
        self.blob = dict(type='file', path=PATH, sha=BLOB, size=len(RAW),
                         encoding='base64', content=base64.b64encode(RAW).decode())
        self.run = dict(id=56, workflow_id=34, path=PATH, head_branch='main',
                        head_sha='a' * 40, event='schedule', run_attempt=1,
                        status='completed', conclusion='startup_failure',
                        created_at='2026-12-06T02:05:00Z',
                        updated_at='2026-12-06T02:06:00Z',
                        repository=dict(id=12, full_name='owner/example'),
                        head_repository=dict(id=12, full_name='owner/example'))
        self.listing = dict(total_count=1, workflow_runs=[self.run])
        self.jobs = dict(total_count=0, jobs=[])
        self.calls = []
        self.changes = {}
        self.counts = {}

    def get(self, path):
        self.calls.append(path)
        url = urlsplit(path)
        assert not url.scheme and not url.netloc and not url.fragment
        if url.path == ROOT:
            kind, result = 'repo', self.repo
        elif url.path == ROOT + '/git/ref/heads/main':
            kind, result = 'ref', self.ref
        elif url.path == ROOT + '/actions/workflows/34':
            kind, result = 'workflow', self.workflow
        elif url.path == ROOT + '/contents/' + PATH:
            assert parse_qs(url.query) == {'ref': ['a' * 40]}
            kind, result = 'blob', self.blob
        elif url.path == ROOT + '/actions/workflows/34/runs':
            query = parse_qs(url.query)
            assert query == {'branch': ['main'], 'event': ['schedule'],
                             'created': ['>=2026-12-05T02:10:00Z'],
                             'per_page': ['100'], 'page': ['1']}
            kind, result = 'listing', self.listing
        elif url.path == ROOT + '/actions/runs/56':
            kind, result = 'run', self.run
        elif url.path == ROOT + '/actions/runs/56/attempts/1/jobs':
            assert parse_qs(url.query) == {'per_page': ['100'], 'page': ['1']}
            kind, result = 'jobs', self.jobs
        else:
            raise AssertionError('unexpected endpoint')
        self.counts[kind] = self.counts.get(kind, 0) + 1
        change = self.changes.get((kind, self.counts[kind]))
        return copy.deepcopy(result if change is None else change)


class ProviderObservationTests(unittest.TestCase):
    def observe(self, f=None, **kw):
        f = f or ProviderFixture()
        args = dict(get=f.get, expected=EXPECTED, repository='owner/example',
                    workflow_path=PATH, observed_at=NOW, trust='valid',
                    permission='allowed', watchdog='healthy', heartbeat=None,
                    scope='synthetic')
        args.update(kw)
        result = observe_provider(**args)
        for flag in ('evidence_authenticated', 'provider_authenticated',
                     'inference_authorized', 'execute_authorized', 'write_authorized',
                     'merge_authorized'):
            self.assertIs(result[flag], False)
        return result

    def test_exact_stable_native_inventory_projects_one_observation(self):
        f = ProviderFixture()
        r = self.observe(f)
        self.assertEqual(r['disposition'], 'observed_fixture', r)
        self.assertEqual(r['observation']['identity'], EXPECTED)
        self.assertEqual(r['observation']['run']['id'], 56)
        self.assertEqual(r['observation']['run']['jobs'], 0)
        self.assertEqual(assess_health(expected=EXPECTED, observations=[r['observation']],
                                       now=NOW, scope='synthetic')['state'], 'suspected_failure')
        self.assertEqual(f.counts['listing'], 2)
        self.assertEqual(f.counts['run'], 2)
        self.assertEqual(f.counts['jobs'], 2)
        self.assertEqual(f.counts['ref'], 2)
        self.assertLessEqual(len(f.calls), 14)

    def test_wrong_revision_or_workflow_bytes_held(self):
        for kind, change in (('ref', {'object': {'type': 'commit', 'sha': 'f' * 40}}),
                             ('blob', {'content': base64.b64encode(b'x').decode()}),
                             ('blob', {'sha': 'f' * 40}),
                             ('workflow', {'id': 35})):
            with self.subTest(kind=kind, change=change):
                f = ProviderFixture()
                getattr(f, kind).update(change)
                self.assertIsNone(self.observe(f)['observation'])

    def test_disabled_archived_denied_and_invalid_context_hold(self):
        for kind, change in (('repo', {'archived': True}), ('repo', {'disabled': True}),
                             ('workflow', {'state': 'disabled_manually'})):
            f = ProviderFixture()
            getattr(f, kind).update(change)
            self.assertIsNone(self.observe(f)['observation'])
        for kw in ({'trust': 'revoked'}, {'permission': 'unknown'}, {'watchdog': 'failed'},
                   {'repository': 'owner/../evil'}, {'workflow_path': '../evil'},
                   {'scope': 'live'}):
            self.assertIsNone(self.observe(**kw)['observation'])

    def test_no_truncated_duplicate_or_foreign_inventory(self):
        for change in ({'total_count': 101}, {'total_count': 2},
                       {'total_count': True},
                       {'workflow_runs': [dict(ProviderFixture().run, event='push')]}):
            f = ProviderFixture()
            f.listing.update(change)
            self.assertIsNone(self.observe(f)['observation'])
        f = ProviderFixture()
        f.listing = dict(total_count=2, workflow_runs=[f.run, f.run])
        self.assertIsNone(self.observe(f)['observation'])

    def test_latest_is_not_filtered_by_old_revision(self):
        f = ProviderFixture()
        newest = dict(f.run, id=57, head_sha='d' * 40, status='queued',
                      conclusion=None, created_at='2026-12-06T02:07:00Z',
                      updated_at='2026-12-06T02:07:00Z')
        f.listing = dict(total_count=2, workflow_runs=[f.run, newest])
        self.assertIsNone(self.observe(f)['observation'])
        f.listing['workflow_runs'][1]['created_at'] = f.run['created_at']
        self.assertIsNone(self.observe(f)['observation'])

    def test_readback_race_and_attempt_job_mismatch_hold(self):
        for kind, change in (('ref', {'object': {'type': 'commit', 'sha': 'f' * 40}}),
                             ('workflow', {'state': 'disabled_manually'}),
                             ('run', {'run_attempt': 2}),
                             ('listing', {'total_count': 2}),
                             ('jobs', {'total_count': 1})):
            with self.subTest(kind=kind):
                f = ProviderFixture()
                f.changes[(kind, 2)] = dict(getattr(f, kind), **change)
                self.assertIsNone(self.observe(f)['observation'])
        f = ProviderFixture()
        f.jobs = dict(total_count=1, jobs=[dict(id=99, run_id=56, run_attempt=2,
                                               head_sha='a' * 40, status='completed')])
        self.assertIsNone(self.observe(f)['observation'])

    def test_unavailable_and_unknown_job_count_hold(self):
        def unavailable(_):
            raise OSError('provider unavailable')
        self.assertIsNone(self.observe(get=unavailable)['observation'])
        f = ProviderFixture()
        f.jobs['total_count'] = None
        self.assertIsNone(self.observe(f)['observation'])

    def test_unqualified_heartbeat_never_invented(self):
        f = ProviderFixture()
        f.run['conclusion'] = 'success'
        f.jobs = dict(total_count=1, jobs=[dict(id=99, run_id=56, run_attempt=1,
                                               head_sha='a' * 40, status='completed')])
        r = self.observe(f)
        self.assertEqual(r['disposition'], 'observed_fixture')
        self.assertIsNone(r['observation']['heartbeat'])
        h = assess_health(expected=EXPECTED, observations=[r['observation']],
                          now=NOW, scope='synthetic')
        self.assertEqual(h['state'], 'indeterminate')
