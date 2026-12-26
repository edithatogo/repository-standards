import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from duplicate_issue_report import MAX_INPUT_BYTES
from tracker_preflight import _read_strict_json, plan_legacy_closure, preflight

NOW = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'tracker_preflight.py'


def snapshot():
    return {'schema_version': 1, 'repository': 'edithatogo/repository-standards',
            'observed_at': '2026-11-30T23:59:00Z', 'snapshot_complete': True,
            'open_issue_total': 3, 'expected_parents': {'scorecard': 54, 'tooling': 61},
            'issues': [{'number': 54, 'intent': 'scorecard', 'kind': 'parent'},
                       {'number': 61, 'intent': 'tooling', 'kind': 'parent'},
                       {'number': 62, 'intent': 'tooling', 'kind': 'child'}]}


def duplicate_snapshot():
    data = snapshot()
    data['issues'].extend([
        {'number': 80, 'intent': 'scorecard', 'kind': 'parent'},
        {'number': 91, 'intent': 'tooling', 'kind': 'parent'},
    ])
    data['open_issue_total'] += 2
    return data


def make_dispositions(data, entries, now=NOW):
    digest = preflight(data, 'children', now)['snapshot_sha256']
    return {
        'schema_version': 1,
        'snapshot_sha256': digest,
        'dispositions': entries,
    }


def make_entry(intent='scorecard', issue=80, canonical=54, owner_approved=True,
               rationale='Duplicate of canonical parent #54.', reviewer='edithatogo'):
    return {
        'intent': intent,
        'issue': issue,
        'canonical': canonical,
        'owner_approved': owner_approved,
        'rationale': rationale,
        'reviewer': reviewer,
    }


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class PreflightTests(unittest.TestCase):
    def test_child_batch_reuses_canonical_parents_without_authority(self):
        result = preflight(snapshot(), 'children', NOW)
        self.assertEqual(result['decision'], 'reuse_canonical_parents')
        self.assertEqual(result['canonical_parents'], {'scorecard': 54, 'tooling': 61})
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['snapshot_verified'])
        self.assertEqual(result, preflight(snapshot(), 'children', NOW))

    def test_parent_creation_is_never_permitted(self):
        self.assertEqual(preflight(snapshot(), 'parents', NOW)['decision'], 'reject_parent_creation')

    def test_duplicate_blocks_child_batch_and_records_rationale(self):
        data = snapshot()
        data['issues'].append({'number': 80, 'intent': 'scorecard', 'kind': 'parent'})
        data['open_issue_total'] += 1
        result = preflight(data, 'children', NOW)
        self.assertEqual(result['decision'], 'hold_parent_reconciliation')
        self.assertEqual(result['closure_candidates'], [{'intent': 'scorecard', 'issue': 80, 'canonical': 54}])
        self.assertFalse(result['write_authorized'])

    def test_incomplete_missing_or_unknown_blocks_all_batches(self):
        for change in (lambda d: d.update(snapshot_complete=False),
                       lambda d: d.update(open_issue_total=5),
                       lambda d: d['issues'][0].update(kind='other', intent=None),
                       lambda d: d['issues'][-1].update(kind='unknown')):
            with self.subTest(change=change):
                data = snapshot()
                change(data)
                self.assertEqual(preflight(data, 'children', NOW)['decision'], 'hold_parent_reconciliation')

    def test_stale_future_and_wrong_policy_are_held(self):
        self.assertEqual(preflight(snapshot(), 'children', NOW + timedelta(minutes=6))['decision'], 'hold_stale_snapshot')
        self.assertEqual(preflight(snapshot(), 'children', NOW - timedelta(minutes=2))['decision'], 'hold_stale_snapshot')
        data = snapshot()
        data['repository'] = 'example/repository'
        with self.assertRaises(ValueError):
            preflight(data, 'children', NOW)
        data = snapshot()
        data['expected_parents']['scorecard'] = 62
        with self.assertRaises(ValueError):
            preflight(data, 'children', NOW)

    def test_invalid_operation_and_naive_clock_are_rejected(self):
        for operation, clock in [('close', NOW), ('children', NOW.replace(tzinfo=None))]:
            with self.assertRaises(ValueError):
                preflight(snapshot(), operation, clock)


class ClosurePlanTests(unittest.TestCase):
    def test_clean_snapshot_with_empty_dispositions_needs_no_closure(self):
        data = snapshot()
        dispositions = make_dispositions(data, [])
        result = plan_legacy_closure(data, dispositions, NOW)
        self.assertEqual(result['schema_version'], 1)
        self.assertEqual(result['operation'], 'closure-plan')
        self.assertEqual(result['decision'], 'no_closure_needed')
        self.assertEqual(result['canonical_parents'], {'scorecard': 54, 'tooling': 61})
        self.assertEqual(result['snapshot_sha256'], dispositions['snapshot_sha256'])
        self.assertEqual(result['observed_at'], data['observed_at'])
        self.assertFalse(result['snapshot_verified'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['closure_executed'])
        self.assertEqual(result['planned_closures'], [])
        self.assertEqual(result['missing_disposition_issues'], [])
        self.assertIsNone(result['evidence_note'])

    def test_clean_snapshot_with_non_empty_dispositions_mismatches(self):
        data = snapshot()
        dispositions = make_dispositions(data, [make_entry()])
        result = plan_legacy_closure(data, dispositions, NOW)
        self.assertEqual(result['decision'], 'hold_disposition_mismatch')
        self.assertEqual(result['planned_closures'], [])
        self.assertIsNone(result['evidence_note'])

    def test_ready_for_authorized_closure_is_deterministic_and_sorted(self):
        data = duplicate_snapshot()
        entries = [
            make_entry(intent='tooling', issue=91, canonical=61,
                       rationale='Duplicate tooling parent.', reviewer='owner.one'),
            make_entry(intent='scorecard', issue=80, canonical=54,
                       rationale='Duplicate scorecard parent.', reviewer='owner-two'),
        ]
        dispositions = make_dispositions(data, entries)
        first = plan_legacy_closure(data, dispositions, NOW)
        second = plan_legacy_closure(data, make_dispositions(data, list(reversed(entries))), NOW)
        self.assertEqual(first, second)
        self.assertEqual(first['decision'], 'ready_for_authorized_closure')
        self.assertFalse(first['snapshot_verified'])
        self.assertFalse(first['write_authorized'])
        self.assertFalse(first['closure_executed'])
        self.assertEqual(first['missing_disposition_issues'], [])
        self.assertEqual(
            first['planned_closures'],
            [
                {
                    'issue': 80,
                    'intent': 'scorecard',
                    'canonical': 54,
                    'reviewer': 'owner-two',
                    'rationale': 'Duplicate scorecard parent.',
                    'rationale_link': 'https://github.com/edithatogo/repository-standards/issues/54',
                    'action': 'close_as_duplicate_pending_authorized_writer',
                },
                {
                    'issue': 91,
                    'intent': 'tooling',
                    'canonical': 61,
                    'reviewer': 'owner.one',
                    'rationale': 'Duplicate tooling parent.',
                    'rationale_link': 'https://github.com/edithatogo/repository-standards/issues/61',
                    'action': 'close_as_duplicate_pending_authorized_writer',
                },
            ],
        )
        self.assertIsInstance(first['evidence_note'], str)
        self.assertIn(first['snapshot_sha256'], first['evidence_note'])
        self.assertIn(first['observed_at'], first['evidence_note'])
        self.assertIn('#80->#54', first['evidence_note'])
        self.assertIn('#91->#61', first['evidence_note'])

    def test_missing_disposition_reports_all_missing_sorted(self):
        data = duplicate_snapshot()
        data['issues'].append({'number': 85, 'intent': 'scorecard', 'kind': 'parent'})
        data['open_issue_total'] += 1
        dispositions = make_dispositions(data, [make_entry(intent='scorecard', issue=80, canonical=54)])
        result = plan_legacy_closure(data, dispositions, NOW)
        self.assertEqual(result['decision'], 'hold_missing_disposition')
        self.assertEqual(result['missing_disposition_issues'], [85, 91])
        self.assertEqual(result['planned_closures'], [])
        self.assertIsNone(result['evidence_note'])

    def test_canonical_parent_protection_mismatch_and_unapproved_hold(self):
        data = duplicate_snapshot()
        cases = (
            ('canonical_54', [make_entry(intent='scorecard', issue=54, canonical=54),
                              make_entry(intent='tooling', issue=91, canonical=61)]),
            ('canonical_61', [make_entry(intent='scorecard', issue=80, canonical=54),
                              make_entry(intent='tooling', issue=61, canonical=61)]),
            ('unknown_issue', [make_entry(intent='scorecard', issue=80, canonical=54),
                               make_entry(intent='tooling', issue=91, canonical=61),
                               make_entry(intent='scorecard', issue=99, canonical=54)]),
            ('wrong_intent', [make_entry(intent='tooling', issue=80, canonical=54),
                              make_entry(intent='tooling', issue=91, canonical=61)]),
            ('wrong_canonical', [make_entry(intent='scorecard', issue=80, canonical=61),
                                 make_entry(intent='tooling', issue=91, canonical=61)]),
            ('owner_not_approved', [make_entry(intent='scorecard', issue=80, canonical=54, owner_approved=False),
                                    make_entry(intent='tooling', issue=91, canonical=61)]),
        )
        for label, entries in cases:
            with self.subTest(case=label):
                result = plan_legacy_closure(data, make_dispositions(data, entries), NOW)
                self.assertEqual(result['decision'], 'hold_disposition_mismatch')
                self.assertEqual(result['planned_closures'], [])
                self.assertEqual(result['missing_disposition_issues'], [])
                self.assertIsNone(result['evidence_note'])

    def test_snapshot_digest_mismatch_holds(self):
        data = duplicate_snapshot()
        dispositions = make_dispositions(data, [
            make_entry(intent='scorecard', issue=80, canonical=54),
            make_entry(intent='tooling', issue=91, canonical=61),
        ])
        dispositions['snapshot_sha256'] = '0' * 64
        result = plan_legacy_closure(data, dispositions, NOW)
        self.assertEqual(result['decision'], 'hold_disposition_mismatch')
        self.assertEqual(result['planned_closures'], [])
        self.assertIsNone(result['evidence_note'])

    def test_stale_and_future_snapshots_hold(self):
        data = duplicate_snapshot()
        dispositions = make_dispositions(data, [])
        self.assertEqual(
            plan_legacy_closure(data, dispositions, NOW + timedelta(minutes=6))['decision'],
            'hold_stale_snapshot',
        )
        self.assertEqual(
            plan_legacy_closure(data, dispositions, NOW - timedelta(minutes=2))['decision'],
            'hold_stale_snapshot',
        )

    def test_incomplete_unknown_and_missing_canonical_hold_incomplete_snapshot(self):
        mutations = (
            ('incomplete_flag', lambda d: d.update(snapshot_complete=False)),
            ('count_mismatch', lambda d: d.update(open_issue_total=99)),
            ('unknown_classification', lambda d: d['issues'].append({'number': 120, 'intent': None, 'kind': 'unknown'})),
            ('missing_canonical_only', lambda d: d['issues'].__setitem__(0, {'number': 80, 'intent': 'scorecard', 'kind': 'parent'})),
            ('mixed_duplicate_and_missing_canonical', lambda d: (
                d['issues'].append({'number': 80, 'intent': 'scorecard', 'kind': 'parent'}),
                d['issues'].__setitem__(1, {'number': 91, 'intent': 'tooling', 'kind': 'parent'}),
                d.update(open_issue_total=d['open_issue_total'] + 1),
            )),
        )
        for label, mutate in mutations:
            with self.subTest(case=label):
                data = snapshot()
                mutate(data)
                dispositions = make_dispositions(data, [])
                result = plan_legacy_closure(data, dispositions, NOW)
                self.assertEqual(result['decision'], 'hold_incomplete_snapshot')
                self.assertEqual(result['planned_closures'], [])
                self.assertIsNone(result['evidence_note'])

    def test_malformed_dispositions_raise_value_error(self):
        data = duplicate_snapshot()
        valid_digest = preflight(data, 'children', NOW)['snapshot_sha256']
        base = {
            'schema_version': 1,
            'snapshot_sha256': valid_digest,
            'dispositions': [make_entry()],
        }
        invalid_envelopes = (
            None,
            [],
            {**base, 'extra': True},
            {k: v for k, v in base.items() if k != 'dispositions'},
            {**base, 'schema_version': True},
            {**base, 'schema_version': 2},
            {**base, 'snapshot_sha256': valid_digest.upper()},
            {**base, 'snapshot_sha256': valid_digest + '\n'},
            {**base, 'snapshot_sha256': 'abcd'},
            {**base, 'dispositions': {}},
            {**base, 'dispositions': [make_entry(issue=i) for i in range(10, 111)]},
            {**base, 'dispositions': [make_entry(issue=80), make_entry(issue=80)]},
        )
        for envelope in invalid_envelopes:
            with self.subTest(envelope=type(envelope).__name__), self.assertRaises(ValueError):
                plan_legacy_closure(data, envelope, NOW)

        invalid_entries = (
            'not-a-dict',
            {**make_entry(), 'extra': 1},
            {k: v for k, v in make_entry().items() if k != 'reviewer'},
            make_entry(intent='other'),
            make_entry(intent=None),
            make_entry(issue=True),
            make_entry(issue=0),
            make_entry(issue=-5),
            make_entry(canonical=False),
            make_entry(canonical=0),
            make_entry(owner_approved=1),
            make_entry(owner_approved='true'),
            make_entry(rationale=''),
            make_entry(rationale='   '),
            make_entry(rationale=' leading space'),
            make_entry(rationale='x' * 513),
            make_entry(rationale='line1\nline2'),
            make_entry(rationale='bad\x7fchar'),
            make_entry(reviewer=''),
            make_entry(reviewer='-badstart'),
            make_entry(reviewer='bad reviewer'),
            make_entry(reviewer='alice\n'),
            make_entry(reviewer='a' * 129),
        )
        for entry in invalid_entries:
            with self.subTest(entry=entry):
                envelope = {**base, 'dispositions': [entry]}
                with self.assertRaises(ValueError):
                    plan_legacy_closure(data, envelope, NOW)

    def test_inherits_preflight_policy_and_clock_errors(self):
        data = snapshot()
        dispositions = make_dispositions(data, [])
        with self.assertRaises(ValueError):
            plan_legacy_closure(data, dispositions, NOW.replace(tzinfo=None))
        bad_repo = snapshot()
        bad_repo['repository'] = 'other/repo'
        with self.assertRaises(ValueError):
            plan_legacy_closure(bad_repo, dispositions, NOW)


class StrictJsonReadTests(unittest.TestCase):
    def test_rejects_duplicate_keys_nonstandard_constants_and_bad_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, payload in (
                ('dup.json', b'{"a": 1, "a": 2}'),
                ('nan.json', b'{"a": NaN}'),
                ('inf.json', b'{"a": Infinity}'),
                ('ninf.json', b'{"a": -Infinity}'),
                ('utf8.json', b'\xff\xfe'),
            ):
                with self.subTest(name=name):
                    target = root / name
                    target.write_bytes(payload)
                    with self.assertRaises((UnicodeError, ValueError)):
                        _read_strict_json(target)

    def test_rejects_symlink_leaf_symlink_dir_hardlink_dir_and_oversized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / 'real.json'
            real.write_text('{"ok": true}', encoding='utf-8')
            self.assertEqual(_read_strict_json(real), {'ok': True})

            leaf_link = root / 'leaf_link.json'
            leaf_link.symlink_to(real)
            with self.assertRaises(OSError):
                _read_strict_json(leaf_link)

            real_dir = root / 'real_dir'
            real_dir.mkdir()
            nested = real_dir / 'nested.json'
            nested.write_text('{"ok": true}', encoding='utf-8')
            dir_link = root / 'dir_link'
            dir_link.symlink_to(real_dir)
            with self.assertRaises(OSError):
                _read_strict_json(dir_link / 'nested.json')

            hard_target = root / 'hard_target.json'
            hard_target.write_text('{"ok": true}', encoding='utf-8')
            hard_link = root / 'hard_link.json'
            os.link(hard_target, hard_link)
            with self.assertRaises(ValueError):
                _read_strict_json(hard_link)

            with self.assertRaises(ValueError):
                _read_strict_json(real_dir)

            oversized = root / 'oversized.json'
            oversized.write_bytes(b' ' * (MAX_INPUT_BYTES + 1))
            with self.assertRaises(ValueError):
                _read_strict_json(oversized)


class TrackerPreflightCliTests(unittest.TestCase):
    def _fresh_snapshot(self, with_duplicate=False):
        observed = (datetime.now(UTC) - timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        data = snapshot()
        data['observed_at'] = observed
        if with_duplicate:
            data['issues'].append({'number': 80, 'intent': 'scorecard', 'kind': 'parent'})
            data['open_issue_total'] += 1
        return data

    def test_cli_dispositions_flag_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap_path = root / 'snapshot.json'
            disp_path = root / 'dispositions.json'
            snap_path.write_text(json.dumps(self._fresh_snapshot()), encoding='utf-8')
            disp_path.write_text(json.dumps({'schema_version': 1, 'snapshot_sha256': '0' * 64, 'dispositions': []}),
                                 encoding='utf-8')

            missing_disp = run_cli('--input', str(snap_path), '--operation', 'closure-plan')
            self.assertEqual(missing_disp.returncode, 2)

            for op in ('parents', 'children'):
                with self.subTest(op=op):
                    unexpected = run_cli('--input', str(snap_path), '--operation', op,
                                         '--dispositions', str(disp_path))
                    self.assertEqual(unexpected.returncode, 2)

    def test_cli_closure_plan_exit_codes_0_1_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = datetime.now(UTC)

            clean = self._fresh_snapshot(with_duplicate=False)
            clean_path = root / 'clean.json'
            clean_path.write_text(json.dumps(clean), encoding='utf-8')
            clean_disp = root / 'clean_disp.json'
            clean_disp.write_text(json.dumps(make_dispositions(clean, [], now=now)), encoding='utf-8')
            ok_clean = run_cli('--input', str(clean_path), '--operation', 'closure-plan',
                               '--dispositions', str(clean_disp))
            self.assertEqual(ok_clean.returncode, 0, ok_clean.stderr)
            self.assertEqual(json.loads(ok_clean.stdout)['decision'], 'no_closure_needed')

            dup = self._fresh_snapshot(with_duplicate=True)
            dup_path = root / 'dup.json'
            dup_path.write_text(json.dumps(dup), encoding='utf-8')
            ready_disp = root / 'ready_disp.json'
            ready_disp.write_text(
                json.dumps(make_dispositions(dup, [make_entry(issue=80, canonical=54)], now=now)),
                encoding='utf-8',
            )
            ok_ready = run_cli('--input', str(dup_path), '--operation', 'closure-plan',
                               '--dispositions', str(ready_disp))
            self.assertEqual(ok_ready.returncode, 0, ok_ready.stderr)
            ready_payload = json.loads(ok_ready.stdout)
            self.assertEqual(ready_payload['decision'], 'ready_for_authorized_closure')
            self.assertFalse(ready_payload['closure_executed'])

            hold_disp = root / 'hold_disp.json'
            hold_disp.write_text(
                json.dumps(make_dispositions(dup, [make_entry(issue=80, canonical=54, owner_approved=False)], now=now)),
                encoding='utf-8',
            )
            held = run_cli('--input', str(dup_path), '--operation', 'closure-plan',
                           '--dispositions', str(hold_disp))
            self.assertEqual(held.returncode, 1, held.stderr)
            self.assertEqual(json.loads(held.stdout)['decision'], 'hold_disposition_mismatch')

            bad_json = root / 'bad.json'
            bad_json.write_text('{"schema_version": 1, "snapshot_sha256": NaN, "dispositions": []}',
                                encoding='utf-8')
            invalid = run_cli('--input', str(dup_path), '--operation', 'closure-plan',
                              '--dispositions', str(bad_json))
            self.assertEqual(invalid.returncode, 2)

            symlink_disp = root / 'symlink_disp.json'
            symlink_disp.symlink_to(ready_disp)
            blocked = run_cli('--input', str(dup_path), '--operation', 'closure-plan',
                              '--dispositions', str(symlink_disp))
            self.assertEqual(blocked.returncode, 2)
