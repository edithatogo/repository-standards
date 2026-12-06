"""Compose a disposable native Git anchor with the synthetic SQLite ledger."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from systemone_anchor_publication import prepare_publication, inspect_publication
from systemone_probe_campaign import plan_campaign
from systemone_trial_checkpoint import build_checkpoint
from systemone_trial_ledger import reserve_campaign, consume_anchored_once
from test_systemone_trial_checkpoint import LEDGER, backup
from test_systemone_trial_ledger import ledger_fixture, PREFERRED
from test_systemone_hosted_probe import NOW, evidence

ATTEMPT = '2026-12-06T05:01:00Z'
REF = 'refs/heads/anchor'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class AnchorPublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='systemone-anchor-')
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.db = root / 'ledger.sqlite'
        self.repo = root / 'independent-anchor.git'
        self.repo.mkdir()
        self.env = {k: os.environ[k] for k in ('PATH', 'SYSTEMROOT', 'WINDIR') if k in os.environ}
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
                        GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                        GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid',
                        GIT_AUTHOR_DATE='2026-01-01T00:00:00Z',
                        GIT_COMMITTER_DATE='2026-01-01T00:00:00Z', LC_ALL='C')
        self.git('init', '--bare', '--initial-branch=anchor', '--template=', '--object-format=sha1')
        ledger_fixture(self.db)
        cfg = dict(campaign_id='a' * 64, evidence_by_model={PREFERRED: evidence()},
                   approved_cap_microusd=173, now=NOW)
        manifest = plan_campaign(**cfg)
        self.args = dict(expected_manifest_sha256=manifest['manifest_sha256'], **cfg)
        self.key = manifest['models'][PREFERRED]['operation_key']
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'reserved_fixture')
        self.context = dict(ledger_id=LEDGER, sequence=1, predecessor_sha256=None, captured_at=NOW)
        self.anchor = build_checkpoint(self.db, **self.context)
        tree = self.tree(self.anchor)
        self.old = self.git('commit-tree', tree, '-m', 'synthetic anchor genesis').stdout.strip().decode()
        self.git('update-ref', REF, self.old, '0' * 40)

    def git(self, *args, data=b'', check=True):
        return subprocess.run(['git', '-C', str(self.repo), *args], input=data,
                              capture_output=True, timeout=15, env=self.env, check=check)

    def tree(self, raw):
        blob = self.git('hash-object', '-w', '--stdin', data=raw).stdout.strip()
        return self.git('mktree', data=b'100644 blob ' + blob + b'\tcheckpoint.json\n').stdout.strip().decode()

    def head(self):
        return self.git('rev-parse', REF).stdout.strip().decode()

    def consume(self, db):
        result = consume_anchored_once(db, model=PREFERRED, operation_key=self.key,
                                      observed_now=ATTEMPT, anchor_raw=self.anchor,
                                      expected_checkpoint_sha256=sha(self.anchor),
                                      anchor_context=self.context, **self.args)
        self.assertEqual(result['disposition'], 'consumed_fixture')
        return result

    def prepare(self, db, result, attempt='b' * 64, **overrides):
        return prepare_publication(db, **{
            'previous_raw': self.anchor, 'expected_previous_sha256': sha(self.anchor),
            'previous_commit_raw': self.git('cat-file', 'commit', self.old).stdout,
            'expected_old_commit': self.old, 'observed_old_commit': self.head(),
            'transition': result, 'expected_operation_key': self.key,
            'attempt_id': attempt, **overrides})

    def create_candidate(self, proposal):
        self.assertEqual(proposal['disposition'], 'publication_candidate')
        raw = proposal['next_checkpoint_json'].encode('ascii')
        tree = self.tree(raw)
        self.assertEqual(tree, proposal['candidate_tree_sha'])
        made = self.git('hash-object', '-w', '-t', 'commit', '--stdin',
                        data=proposal['candidate_commit_text'].encode('ascii')).stdout.strip().decode()
        self.assertEqual(made, proposal['candidate_commit_sha'])
        self.assertEqual(self.git('rev-parse', f'{made}^').stdout.strip().decode(), self.old)
        return made

    def cas(self, proposal):
        result = self.git('update-ref', REF, proposal['candidate_commit_sha'],
                          proposal['expected_old_commit'], check=False)
        if result.returncode != 0:
            return None
        return {key: proposal[key] for key in ('attempt_id', 'expected_old_commit', 'candidate_commit_sha')}

    def inspect(self, proposal, acknowledgement):
        head = self.head()
        return inspect_publication(
            proposal, expected_plan_sha256=proposal['plan_sha256'],
            acknowledgement=acknowledgement, observed_commit=head,
            commit_raw=self.git('cat-file', 'commit', head).stdout,
            checkpoint_raw=self.git('show', f'{head}:checkpoint.json').stdout)

    def test_native_cas_preserves_successor_and_denies_restored_ledger(self):
        restored = self.db.with_name('restored.sqlite')
        backup(self.db, restored)
        proposal = self.prepare(self.db, self.consume(self.db))
        candidate = self.create_candidate(proposal)
        receipt = self.inspect(proposal, self.cas(proposal))
        self.assertEqual(receipt['disposition'], 'fixture_publication_observed')
        self.assertEqual(self.head(), candidate)
        for key in ('inference_authorized', 'write_authorized', 'latest_anchor_verified',
                    'provider_cas_qualified', 'retry_authorized'):
            self.assertFalse(receipt[key])
        new = self.git('show', f'{candidate}:checkpoint.json').stdout
        context = {k: json.loads(new)[k] for k in self.context}
        outcome = consume_anchored_once(restored, model=PREFERRED, operation_key=self.key,
                                       observed_now=ATTEMPT, anchor_raw=new,
                                       expected_checkpoint_sha256=sha(new), anchor_context=context,
                                       **self.args)
        self.assertEqual(outcome['disposition'], 'hold')

    def test_identical_restored_ledgers_have_only_one_external_cas_winner(self):
        clone = self.db.with_name('clone.sqlite')
        backup(self.db, clone)
        first = self.prepare(self.db, self.consume(self.db), 'b' * 64)
        second = self.prepare(clone, self.consume(clone), 'c' * 64)
        self.assertEqual(first['next_checkpoint_json'], second['next_checkpoint_json'])
        self.assertNotEqual(self.create_candidate(first), self.create_candidate(second))
        proposals = [first, second]
        with ThreadPoolExecutor(max_workers=2) as pool:
            acknowledgements = list(pool.map(self.cas, proposals))
        self.assertEqual(sum(a is not None for a in acknowledgements), 1)
        outcomes = [self.inspect(p, a) for p, a in zip(proposals, acknowledgements)]
        self.assertEqual(sorted(o['disposition'] for o in outcomes),
                         ['fixture_publication_observed', 'hold'])
        self.assertIsNone(self.cas(first))
        self.assertIsNone(self.cas(second))

    def test_lost_acknowledgement_holds_even_when_candidate_is_current(self):
        proposal = self.prepare(self.db, self.consume(self.db))
        candidate = self.create_candidate(proposal)
        self.assertIsNotNone(self.cas(proposal))
        self.assertEqual(self.head(), candidate)
        result = self.inspect(proposal, None)
        self.assertEqual(result['disposition'], 'hold')
        self.assertFalse(result['retry_authorized'])
        self.assertIsNone(self.cas(proposal))

    def test_wrong_anchor_operation_or_current_inventory_cannot_prepare(self):
        result = self.consume(self.db)
        for changes in ({'observed_old_commit': '1' * 40},
                        {'previous_commit_raw': b'wrong'},
                        {'expected_previous_sha256': '0' * 64},
                        {'expected_operation_key': '0' * 64},
                        {'transition': {**result, 'next_checkpoint_sha256': '0' * 64}},
                        {'transition': {**result, 'inference_authorized': True}},
                        {'attempt_id': 'not-an-identity'}):
            self.assertEqual(self.prepare(self.db, result, **changes)['disposition'], 'hold')
        self.assertEqual(self.head(), self.old)

    def test_wrong_acknowledgement_or_readback_cannot_qualify_publication(self):
        proposal = self.prepare(self.db, self.consume(self.db))
        candidate = self.create_candidate(proposal)
        ack = self.cas(proposal)
        self.assertIsNotNone(ack)
        self.assertEqual(self.inspect(proposal, {**ack, 'attempt_id': 'e' * 64})['disposition'], 'hold')
        args = dict(expected_plan_sha256=proposal['plan_sha256'], acknowledgement=ack,
                    observed_commit=candidate, commit_raw=self.git('cat-file', 'commit', candidate).stdout,
                    checkpoint_raw=self.git('show', f'{candidate}:checkpoint.json').stdout)
        for mutation in ({'expected_plan_sha256': '0' * 64}, {'observed_commit': self.old},
                         {'checkpoint_raw': self.anchor}, {'commit_raw': b'wrong'}):
            self.assertEqual(inspect_publication(proposal, **{**args, **mutation})['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
