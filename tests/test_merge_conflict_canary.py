"""Independent synthetic oracles for the composed Git/repair/rollback path."""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import merge_conflict_canary as canary
import merge_conflict_candidate as candidate
from merge_conflict_canary import run_canary
from merge_conflict_repair import propose_repair
from merge_conflict_verify import run as run_assembly


class MergeConflictCanaryTests(unittest.TestCase):
    def test_mixed_native_failure_retains_fixed_diagnostic_without_transaction(self):
        original = candidate._candidate
        for reason, expected in (('git_timeout', 'git_timeout'),
                                 ('private_source_marker', 'unclassified')):
            with self.subTest(reason=reason):
                def failing_first(repo, head, base, allowed_paths):
                    if Path(repo).name == 'objects.git':
                        raise candidate.CandidateError(reason)
                    return original(repo, head, base, allowed_paths)

                def batch(**kwargs):
                    if kwargs['output_dir'].name == 'batch-mixed-results':
                        with patch.object(candidate, '_candidate', failing_first):
                            return canary.run_batch(**kwargs)
                    return canary.run_batch(**kwargs)

                receipt = run_canary('a' * 40, batch=batch)
                self.assertFalse(receipt['passed'])
                self.assertEqual(receipt['failure'], 'batch_mixed_hold_accounted')
                self.assertEqual(receipt['failure_details'], {
                    'first': {'disposition': 'hold', 'reason': expected},
                    'second': {'disposition': 'hold', 'reason': 'invalid_allowlist'},
                })
                self.assertNotIn('transaction_applied', receipt['checks'])
                self.assertNotIn('private_source_marker', json.dumps(receipt))
                self.assertFalse(receipt['write_authorized'])
                self.assertFalse(receipt['merge_authorized'])

    def test_external_declared_oracle_can_reject_before_any_transaction(self):
        observed = []

        def refusing(tree, files, read_blob):
            observed.append((tree, set(files), read_blob('state.json')))
            return {'state_intents': False, 'nonconflicting_files': True,
                    'exact_inventory': True}

        receipt = run_canary('a' * 40, verifier=refusing)
        self.assertFalse(receipt['passed'])
        self.assertEqual(receipt['failure'], 'batch_full_tree_verified')
        self.assertEqual(len(observed), 2)
        self.assertEqual({tree for tree, _, _ in observed}, {observed[0][0]})
        self.assertTrue(all(files == {'state.json', 'head-only.txt', 'base-only.txt'}
                            for _, files, _ in observed))
        self.assertNotIn('transaction_applied', receipt['checks'])

    def test_actual_conflict_is_repaired_and_transaction_controls_hold(self):
        receipt = run_canary('a' * 40)
        self.assertTrue(receipt['passed'], receipt)
        for check in ('native_conflict_observed', 'both_intents_preserved',
                      'main_unchanged', 'candidate_parents_bound',
                      'repeat_apply_refused', 'rollback_restored_tree',
                      'stale_compensation_refused', 'stale_base_refused',
                      'batch_two_candidates', 'batch_both_intents_preserved',
                      'batch_refs_unchanged', 'batch_mixed_hold_accounted',
                      'batch_repeat_output_refused', 'batch_grants_no_authority',
                      'batch_two_trees_assembled', 'batch_full_tree_verified',
                      'batch_assembly_tree_bound', 'batch_verification_grants_no_authority',
                      'candidate_uses_verified_tree', 'transaction_preserves_nonconflicting_files'):
            with self.subTest(check=check):
                self.assertIs(receipt['checks'][check], True)
        self.assertFalse(receipt['write_authorized'])
        self.assertFalse(receipt['remote_canary_verified'])
        self.assertFalse(receipt['model_inference_executed'])
        self.assertRegex(receipt['fixture_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(len(receipt['checks']), 24)
        self.assertRegex(receipt['assembled_tree_sha'], r'^[0-9a-f]{40}$')
        self.assertRegex(receipt['candidate_commit_sha'], r'^[0-9a-f]{40}$')

    def test_both_real_batch_receipts_reach_assembly_before_the_verified_tree_is_used(self):
        invocations = []

        def observing(**kwargs):
            raw = kwargs['candidate_path'].read_bytes()
            self.assertEqual(kwargs['candidate_sha256'], hashlib.sha256(raw).hexdigest())
            result = run_assembly(**kwargs)
            invocations.append((kwargs['repo'], result['assembled_tree_sha']))
            return result

        receipt = run_canary('a' * 40, assemble=observing)
        self.assertTrue(receipt['passed'], receipt)
        self.assertEqual(len(invocations), 2)
        self.assertEqual(len({path for path, _ in invocations}), 2)
        self.assertEqual({tree for _, tree in invocations}, {receipt['assembled_tree_sha']})
        self.assertTrue(receipt['checks']['candidate_uses_verified_tree'])
        self.assertTrue(receipt['checks']['transaction_preserves_nonconflicting_files'])

    def test_substituted_assembled_tree_never_reaches_the_transaction(self):
        def substituted(**kwargs):
            result = run_assembly(**kwargs)
            result['assembled_tree_sha'] = 'f' * 40
            return result

        receipt = run_canary('a' * 40, assemble=substituted)
        self.assertFalse(receipt['passed'])
        self.assertEqual(receipt['failure'], 'batch_assembly_tree_bound')
        self.assertNotIn('transaction_applied', receipt['checks'])

    def test_report_hashes_exact_applied_blob_when_direct_proposal_format_differs(self):
        direct_digests, applied_digests = [], []

        def differently_formatted(**kwargs):
            result = propose_repair(**kwargs)
            proposal = result['candidate']
            proposal['content'] = json.dumps(json.loads(proposal['content']), indent=2) + '\n'
            proposal['content_sha256'] = hashlib.sha256(proposal['content'].encode()).hexdigest()
            direct_digests.append(proposal['content_sha256'])
            return result

        def observing(**kwargs):
            result = run_assembly(**kwargs)
            raw = subprocess.check_output(
                ['git', '-C', str(kwargs['repo']), 'cat-file', 'blob',
                 result['assembled_tree_sha'] + ':state.json'],
                env=canary._environment(), stderr=subprocess.DEVNULL, timeout=15)
            applied_digests.append(hashlib.sha256(raw).hexdigest())
            return result

        receipt = run_canary('a' * 40, repair=differently_formatted, assemble=observing)
        self.assertTrue(receipt['passed'], receipt)
        self.assertEqual(len(receipt['checks']), 24)
        self.assertEqual(len(applied_digests), 2)
        self.assertNotEqual(direct_digests[0], applied_digests[0])
        self.assertEqual(set(applied_digests), {receipt['candidate_sha256']})

    def test_assembly_requires_the_batch_summary_receipt_digest(self):
        def wrong_digest(**kwargs):
            summary = canary.run_batch(**kwargs)
            summary['targets'][0]['receipt_sha256'] = '0' * 64
            return summary

        receipt = run_canary('a' * 40, batch=wrong_digest)
        self.assertFalse(receipt['passed'])
        self.assertNotIn('transaction_applied', receipt['checks'])

    def test_source_binding_includes_verifier_and_its_independent_checks(self):
        self.assertIn('scripts/merge_conflict_verify.py', canary.SOURCE_PATHS)
        self.assertIn('tests/test_merge_conflict_verify.py', canary.SOURCE_PATHS)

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
