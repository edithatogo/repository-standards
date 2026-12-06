"""Composed read-only recovery drill with native-shaped provider fixtures and local ledger."""

import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit
import unittest

from merge_conflict_controller import digest
from merge_conflict_recovery_drill import prepare_fixture_recovery
from remediation_ledger import check_recovery, retire_recovery
import test_merge_conflict_recovery as package_fixture
from test_merge_conflict_recovery import canonical, sha
from test_merge_conflict_watchdog_provider import ProviderFixture, EXPECTED, PATH

NOW = '2026-12-06T02:10:00Z'
STAMPS = ('2026-12-06T02:07:00Z', '2026-12-06T02:08:30Z', NOW)


class TimedProvider(ProviderFixture):
    """Reuse exact native-shaped fixtures, but bind the query to each observation."""
    def __init__(self, expected, stamp, run_id=56):
        super().__init__()
        self.expected, self.stamp = dict(expected), stamp
        self.ref['object']['sha'] = expected['revision']
        self.run.update(head_sha=expected['revision'], id=run_id)
        self.listing['workflow_runs'] = [self.run]

    def get(self, path):
        url = urlsplit(path)
        if url.path.endswith('/contents/' + PATH):
            assert parse_qs(url.query) == {'ref': [self.expected['revision']]}
            path = url.path + '?ref=' + 'a' * 40
        elif url.path.endswith('/actions/workflows/34/runs'):
            q = parse_qs(url.query)
            start = datetime.fromisoformat(self.stamp) - timedelta(hours=24)
            assert q['created'] == ['>=' + start.strftime('%Y-%m-%dT%H:%M:%SZ')]
            q['created'] = ['>=2026-12-05T02:10:00Z']
            from urllib.parse import urlencode
            path = url.path + '?' + urlencode(q, doseq=True)
        elif '/actions/runs/' in path:
            path = path.replace('/actions/runs/' + str(self.run['id']), '/actions/runs/56', 1)
        return super().get(path)


class ComposedRecoveryTests(unittest.TestCase):
    def setUp(self):
        package = package_fixture.RecoveryPackageTests()
        self.addCleanup(package.doCleanups)
        package.setUp()
        self.package = package
        self.database = package.root / 'recovery.sqlite'
        self.expected = dict(EXPECTED, revision=package.catalogue['current']['revision'],
                             policy_sha256=package.catalogue['policy_sha256'])

    def samples(self, expected=None, run_id=56):
        expected = self.expected if expected is None else expected
        providers = [TimedProvider(expected, stamp, run_id) for stamp in STAMPS]
        samples = [dict(get=p.get, observed_at=stamp, trust='valid', permission='allowed',
                        watchdog='healthy', heartbeat=None)
                   for p, stamp in zip(providers, STAMPS)]
        return providers, samples

    def prepare(self, samples=None, **kw):
        raw = canonical(self.package.catalogue)
        args = dict(expected=self.expected, repository='owner/example', workflow_path=PATH,
                    samples=self.samples()[1] if samples is None else samples,
                    catalogue_bytes=raw, expected_catalogue_sha256=sha(raw),
                    expected_runtime_contract_sha256=self.package.catalogue['runtime_contract_sha256'],
                    previous_root=self.package.previous, qualification_bytes=self.package.receipt,
                    database=self.database, claimant='primary', now=NOW, scope='synthetic')
        args.update(kw)
        r = prepare_fixture_recovery(**args)
        for flag in ('evidence_authenticated', 'runtime_qualified', 'execute_authorized',
                     'inference_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(r[flag], False)
        self.assertNotIn(str(self.package.root), repr(r))
        return r

    def target(self):
        return dict(repository_id=12, head_repository_id=12, number=None,
                    head_sha=self.expected['revision'], base_sha=self.expected['revision'],
                    base_ref='main')

    def check(self, claim, **kw):
        args = dict(snapshot=self.target(), fresh=self.target(),
                    policy_digest=self.expected['policy_sha256'],
                    claimant=claim['claimant'], fence=claim['fence'], now=NOW, scope='synthetic')
        args.update(kw)
        return check_recovery(self.database, **args)

    def retire(self, claim, **kw):
        args = dict(snapshot=self.target(), policy_digest=self.expected['policy_sha256'],
                    claimant=claim['claimant'], fence=claim['fence'], closure_digest='f' * 64,
                    closure_verified=True, closure_observer='independent-verifier',
                    now=NOW, scope='synthetic')
        args.update(kw)
        return retire_recovery(self.database, **args)

    def test_complete_chain_reserves_once_and_replays_across_restart(self):
        a = self.prepare()
        self.assertEqual(a['disposition'], 'reserved_fixture', a)
        self.assertEqual(a['selected_revision'], self.package.manifest['source_revision'])
        self.assertEqual(self.check(a['claim'])['disposition'], 'current_advisory_claim')
        # A fresh invocation has no in-memory claim and reuses the durable database.
        b = self.prepare()
        self.assertEqual(b['disposition'], 'already_reserved_fixture', b)
        self.assertEqual(a['claim']['fence'], b['claim']['fence'])
        self.assertEqual(a['evidence_digest'], b['evidence_digest'])
        self.assertEqual(self.prepare(claimant='standby')['disposition'], 'hold')

    def test_concurrent_composed_claimants_one_wins(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(lambda who: self.prepare(claimant=who),
                                 ('primary', 'standby')))
        self.assertEqual(sorted(r['disposition'] for r in rows), ['hold', 'reserved_fixture'])

    def test_provider_or_health_hold_never_creates_ledger(self):
        for idx, change in ((0, {'permission': 'unknown'}), (1, {'trust': 'revoked'}),
                            (2, {'watchdog': 'failed'}), (2, {'observed_at': STAMPS[1]})):
            with self.subTest(idx=idx, change=change):
                _, samples = self.samples()
                samples[idx].update(change)
                self.assertEqual(self.prepare(samples)['disposition'], 'hold')
                self.assertFalse(self.database.exists())

    def test_fresh_reobservation_after_package_validation_refuses_drift(self):
        for kind, change in (('workflow', {'state': 'disabled_manually'}),
                             ('run', {'run_attempt': 2}),
                             ('ref', {'object': {'type': 'commit', 'sha': 'f' * 40}})):
            with self.subTest(kind=kind, change=change):
                providers, samples = self.samples()
                providers[-1].changes[(kind, 2)] = dict(getattr(providers[-1], kind), **change)
                self.assertEqual(self.prepare(samples)['disposition'], 'hold')
                self.assertFalse(self.database.exists())

    def test_catalogue_policy_or_corrupt_package_does_not_reserve(self):
        self.assertEqual(self.prepare(expected_catalogue_sha256='0' * 64)['disposition'], 'hold')
        self.assertEqual(self.prepare(expected=dict(self.expected, policy_sha256='0' * 64))
                         ['disposition'], 'hold')
        from merge_conflict_launch import PAYLOAD_PATHS
        path = self.package.previous / PAYLOAD_PATHS[0]
        path.chmod(0o600)
        path.write_bytes(b'changed')
        path.chmod(0o400)
        self.assertEqual(self.prepare()['disposition'], 'hold')
        self.assertFalse(self.database.exists())

    def test_same_revision_changed_run_cannot_reset_reservation(self):
        a = self.prepare()
        self.assertEqual(a['disposition'], 'reserved_fixture')
        _, samples = self.samples(run_id=57)
        self.assertEqual(self.prepare(samples)['disposition'], 'hold')
        self.assertEqual(self.check(a['claim'])['disposition'], 'current_advisory_claim')

    def test_second_generation_requires_explicit_retirement_and_new_identity(self):
        a = self.prepare()
        old = self.target()
        self.assertEqual(a['disposition'], 'reserved_fixture')
        self.assertEqual(self.retire(a['claim'], closure_verified=False)['disposition'], 'held')
        self.assertEqual(self.retire(a['claim'])['disposition'], 'retired')
        self.assertEqual(self.prepare()['disposition'], 'hold')
        self.package.catalogue['current']['revision'] = 'c' * 40
        self.expected['revision'] = 'c' * 40
        b = self.prepare(claimant='standby')
        self.assertEqual(b['disposition'], 'reserved_fixture', b)
        self.assertGreater(b['claim']['fence'], a['claim']['fence'])
        self.assertEqual(self.check(a['claim'], snapshot=old, fresh=self.target())['disposition'], 'held')
        self.assertEqual(self.check(b['claim'])['disposition'], 'current_advisory_claim')

    def test_no_live_scope_or_extra_observations(self):
        _, samples = self.samples()
        self.assertEqual(self.prepare(scope='live')['disposition'], 'hold')
        self.assertEqual(self.prepare(samples + [samples[-1]])['disposition'], 'hold')
        self.assertFalse(self.database.exists())

    def test_corruption_during_final_provider_read_refuses_reservation(self):
        from merge_conflict_launch import PAYLOAD_PATHS
        _, samples = self.samples()
        original_get = samples[-1]['get']
        path = self.package.previous / PAYLOAD_PATHS[0]

        def corrupt_on_read(endpoint):
            path.chmod(0o600)
            path.write_bytes(b'changed during fresh observation')
            path.chmod(0o400)
            return original_get(endpoint)

        samples[-1]['get'] = corrupt_on_read
        self.assertEqual(self.prepare(samples)['disposition'], 'hold')
        self.assertFalse(self.database.exists())

    def test_committed_claim_survives_abrupt_child_process_exit(self):
        import json
        from pathlib import Path
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[1]
        raw = canonical(self.package.catalogue)
        context = dict(expected=self.expected, repository='owner/example', workflow_path=PATH,
                       catalogue_bytes=raw.hex(), expected_catalogue_sha256=sha(raw),
                       expected_runtime_contract_sha256=self.package.catalogue['runtime_contract_sha256'],
                       previous_root=str(self.package.previous),
                       qualification_bytes=self.package.receipt.hex(),
                       database=str(self.database), claimant='primary', now=NOW, scope='synthetic')
        script = (
            'import json,os,sys\n'
            'sys.path.extend(sys.argv[1:])\n'
            'from test_merge_conflict_recovery_drill import TimedProvider, STAMPS\n'
            'from merge_conflict_recovery_drill import prepare_fixture_recovery\n'
            'context=json.loads(sys.stdin.read())\n'
            'for key in ("catalogue_bytes","qualification_bytes"): '
            'context[key]=bytes.fromhex(context[key])\n'
            'providers=[TimedProvider(context["expected"],stamp) for stamp in STAMPS]\n'
            'context["samples"]=[dict(get=p.get,observed_at=s,trust="valid",'
            'permission="allowed",watchdog="healthy",heartbeat=None) '
            'for p,s in zip(providers,STAMPS)]\n'
            'result=prepare_fixture_recovery(**context)\n'
            'os._exit(17 if result["disposition"]=="reserved_fixture" else 2)\n'
        )
        child = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', script,
                                str(root / 'scripts'), str(root / 'tests')],
                               input=json.dumps(context), text=True, capture_output=True,
                               cwd=self.package.root, timeout=30)
        self.assertEqual(child.returncode, 17, child.stderr)
        resumed = self.prepare()
        self.assertEqual(resumed['disposition'], 'already_reserved_fixture', resumed)
        self.assertEqual(self.check(resumed['claim'])['disposition'], 'current_advisory_claim')
        self.assertEqual(self.prepare(claimant='standby')['disposition'], 'hold')
