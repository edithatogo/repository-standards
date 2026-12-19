"""Pure anchor candidate byte-identity and acknowledgement controls."""
import hashlib
import json
import unittest

from systemone_anchor_publication import build_candidate, inspect_publication


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(kind, raw):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def fixture():
    prior = dict(schema_version=1, scope='synthetic_trial_checkpoint', ledger_id='a' * 64,
                 sequence=1, predecessor_sha256=None, captured_at='2026-12-06T05:00:00Z',
                 inventory_sha256='b' * 64, campaign_count=1, operation_count=1)
    raw = canonical(prior)
    tree = oid('tree', b'100644 checkpoint.json\0' + bytes.fromhex(oid('blob', raw)))
    commit = (f'tree {tree}\nauthor Fixture <fixture@example.invalid> 1767225600 +0000\n'
              'committer Fixture <fixture@example.invalid> 1767225600 +0000\n\nGenesis\n').encode('ascii')
    after = canonical({**prior, 'sequence': 2, 'predecessor_sha256': digest(raw),
                       'captured_at': '2026-12-06T05:01:00Z', 'inventory_sha256': 'c' * 64})
    transition = dict(disposition='consumed_fixture', scope='synthetic', operation_key='d' * 64,
                      anchor_before_sha256=digest(raw), next_checkpoint_sha256=digest(after),
                      next_checkpoint_json=after.decode('ascii'), external_anchor_update_required=True,
                      inference_authorized=False, write_authorized=False, admission_authorized=False,
                      reservation_released=False, retry_authorized=False, latest_anchor_verified=False,
                      storage_identity_verified=False, model_executed=False)
    return dict(previous_raw=raw, previous_commit_raw=commit, expected_previous_sha256=digest(raw),
                expected_old_commit=oid('commit', commit), observed_old_commit=oid('commit', commit),
                transition=transition, expected_operation_key='d' * 64, attempt_id='e' * 64)


class AnchorContractTests(unittest.TestCase):
    def test_identical_successor_distinct_attempts_have_distinct_commits(self):
        ctx = fixture()
        first = build_candidate(**ctx)
        second = build_candidate(**{**ctx, 'attempt_id': 'f' * 64})
        self.assertEqual(first['disposition'], 'publication_candidate')
        self.assertEqual(first['candidate_tree_sha'], second['candidate_tree_sha'])
        self.assertNotEqual(first['candidate_commit_sha'], second['candidate_commit_sha'])
        self.assertEqual(oid('commit', first['candidate_commit_text'].encode('ascii')),
                         first['candidate_commit_sha'])
        self.assertFalse(first['local_checkpoint_match'])
        self.assertFalse(first['write_authorized'])

    def test_predecessor_commit_and_canonical_sequence_are_required(self):
        ctx = fixture()
        for change in ({'previous_commit_raw': b'wrong'}, {'observed_old_commit': '1' * 40},
                       {'previous_raw': ctx['previous_raw'] + b' '},
                       {'transition': {**ctx['transition'], 'retry_authorized': True}}):
            self.assertEqual(build_candidate(**{**ctx, **change})['disposition'], 'hold')
        altered = json.loads(ctx['transition']['next_checkpoint_json'])
        altered['sequence'] = 3
        raw = canonical(altered)
        self.assertEqual(build_candidate(**{**ctx, 'transition': {
            **ctx['transition'], 'next_checkpoint_json': raw.decode('ascii'),
            'next_checkpoint_sha256': digest(raw)}})['disposition'], 'hold')

    def test_unchecked_candidate_cannot_qualify_publication(self):
        candidate = build_candidate(**fixture())
        ack = {k: candidate[k] for k in ('attempt_id', 'expected_old_commit', 'candidate_commit_sha')}
        receipt = inspect_publication(candidate, expected_plan_sha256=candidate['plan_sha256'],
                                      acknowledgement=ack, observed_commit=candidate['candidate_commit_sha'],
                                      commit_raw=candidate['candidate_commit_text'].encode('ascii'),
                                      checkpoint_raw=candidate['next_checkpoint_json'].encode('ascii'))
        self.assertEqual(receipt['disposition'], 'hold')
        self.assertFalse(receipt['retry_authorized'])


if __name__ == '__main__':
    unittest.main()
