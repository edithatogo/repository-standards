"""Independent synthetic oracles for the composed Git/repair/rollback path."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import merge_conflict_canary as canary
from merge_conflict_canary import run_canary
from merge_conflict_repair import propose_repair


class MergeConflictCanaryTests(unittest.TestCase):
    def test_actual_conflict_is_repaired_and_transaction_controls_hold(self):
        receipt = run_canary('a' * 40)
        self.assertTrue(receipt['passed'], receipt)
        for check in ('native_conflict_observed', 'both_intents_preserved',
                      'main_unchanged', 'candidate_parents_bound',
                      'repeat_apply_refused', 'rollback_restored_tree',
                      'stale_compensation_refused', 'stale_base_refused',
                      'batch_two_candidates', 'batch_both_intents_preserved',
                      'batch_refs_unchanged', 'batch_mixed_hold_accounted',
                      'batch_repeat_output_refused', 'batch_grants_no_authority'):
            with self.subTest(check=check):
                self.assertIs(receipt['checks'][check], True)
        self.assertFalse(receipt['write_authorized'])
        self.assertFalse(receipt['remote_canary_verified'])
        self.assertFalse(receipt['model_inference_executed'])
        self.assertRegex(receipt['fixture_sha256'], r'^[0-9a-f]{64}$')

    def test_independent_oracle_rejects_discarding_the_other_branch(self):
        def broken(**kwargs):
            result = propose_repair(**kwargs)
            candidate = result['candidate']
            candidate['content'] = kwargs['head'].decode()
            candidate['content_sha256'] = hashlib.sha256(kwargs['head']).hexdigest()
            return result
        receipt = run_canary('a' * 40, repair=broken)
        self.assertFalse(receipt['passed'])
        self.assertFalse(receipt['checks']['both_intents_preserved'])
        self.assertNotIn('transaction_applied', receipt['checks'])

    def test_missing_candidate_is_a_failed_receipt_not_a_false_pass(self):
        receipt = run_canary('a' * 40, repair=lambda **_: {'disposition': 'hold'})
        self.assertFalse(receipt['passed'])
        self.assertEqual(receipt['failure'], 'candidate_unavailable')

    def test_oracle_distinguishes_boolean_and_float_from_integer_intent(self):
        for content in ('{"alpha":true,"beta":2}\n', '{"alpha":1.0,"beta":2}\n'):
            def changed_type(**kwargs):
                result = propose_repair(**kwargs)
                result['candidate']['content'] = content
                result['candidate']['content_sha256'] = hashlib.sha256(content.encode()).hexdigest()
                return result
            with self.subTest(content=content):
                receipt = run_canary('a' * 40, repair=changed_type)
                self.assertFalse(receipt['passed'])
                self.assertFalse(receipt['checks']['both_intents_preserved'])
                self.assertNotIn('transaction_applied', receipt['checks'])

    def test_batch_oracle_rejects_a_candidate_that_discards_branch_intent(self):
        def broken(**kwargs):
            summary = canary.run_batch(**kwargs)
            path = kwargs['output_dir'] / 'first.candidate.json'
            receipt = json.loads(path.read_bytes())
            candidate = receipt['candidate_files'][0]
            candidate['content'] = '{"alpha":1,"beta":0}\n'
            candidate['content_sha256'] = hashlib.sha256(candidate['content'].encode()).hexdigest()
            raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
            path.write_bytes(raw)
            summary['targets'][0].update(receipt_sha256=hashlib.sha256(raw).hexdigest(),
                                         receipt_bytes=len(raw))
            return summary
        receipt = run_canary('a' * 40, batch=broken)
        self.assertFalse(receipt['passed'])
        self.assertEqual(receipt['failure'], 'batch_both_intents_preserved')
        self.assertNotIn('transaction_applied', receipt['checks'])

    def test_revision_is_immutable_and_provider_errors_are_not_echoed(self):
        with self.assertRaises(ValueError):
            run_canary('main')
        def broken(**_):
            raise ValueError('untrusted provider body')
        receipt = run_canary('a' * 40, repair=broken)
        self.assertFalse(receipt['passed'])
        self.assertNotIn('untrusted provider body', str(receipt))

    def test_report_is_private_and_cannot_overwrite_or_follow_a_link(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'receipt.json'
            canary.save_report(report, {'passed': True})
            original = report.read_bytes()
            self.assertEqual(report.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(OSError):
                canary.save_report(report, {'passed': False})
            self.assertEqual(report.read_bytes(), original)
            link = Path(directory) / 'linked.json'
            link.symlink_to(report)
            with self.assertRaises(OSError):
                canary.save_report(link, {'passed': False})
            self.assertEqual(report.read_bytes(), original)

    def test_report_cannot_be_written_inside_the_source_checkout(self):
        path = Path(canary.__file__).resolve().parents[1] / 'canary-test-report.json'
        with self.assertRaises(ValueError):
            canary.save_report(path, {'passed': True})


if __name__ == '__main__':
    unittest.main()
