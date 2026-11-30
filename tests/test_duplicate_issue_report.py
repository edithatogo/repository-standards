import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from duplicate_issue_report import build_report


def snapshot():
    return {
        'schema_version': 1,
        'repository': 'example/repository',
        'observed_at': '2026-11-30T12:00:00Z',
        'snapshot_complete': True,
        'open_issue_total': 5,
        'expected_parents': {'scorecard': 54, 'tooling': 61},
        'issues': [
            {'number': 54, 'intent': 'scorecard', 'kind': 'parent'},
            {'number': 55, 'intent': 'scorecard', 'kind': 'child'},
            {'number': 61, 'intent': 'tooling', 'kind': 'parent'},
            {'number': 62, 'intent': 'tooling', 'kind': 'child'},
            {'number': 115, 'intent': None, 'kind': 'other'},
        ],
    }


def intent(report, name):
    return next(row for row in report['intents'] if row['intent'] == name)


class DuplicateIssueReportTests(unittest.TestCase):
    def test_parents_are_distinguished_from_children_and_other_issues(self):
        report = build_report(snapshot())
        self.assertEqual(intent(report, 'scorecard')['observed_parents'], [54])
        self.assertEqual(intent(report, 'scorecard')['assessment'], 'single_observed_parent')
        self.assertEqual(intent(report, 'tooling')['observed_parents'], [61])
        self.assertEqual(intent(report, 'tooling')['potential_duplicates'], [])
        self.assertFalse(report['write_authorized'])
        self.assertFalse(report['snapshot_verified'])

    def test_duplicate_candidates_require_explicit_matching_intent_and_parent_kind(self):
        data = snapshot()
        data['issues'].append({'number': 300, 'intent': 'scorecard', 'kind': 'parent'})
        data['open_issue_total'] += 1
        report = build_report(data)
        self.assertEqual(intent(report, 'scorecard')['observed_parents'], [54, 300])
        self.assertEqual(intent(report, 'scorecard')['potential_duplicates'], [300])
        self.assertEqual(intent(report, 'scorecard')['assessment'], 'review_duplicates')
        self.assertEqual(intent(report, 'tooling')['assessment'], 'single_observed_parent')

    def test_incomplete_or_unknown_inventory_never_reports_a_single_parent(self):
        for mutate in (
            lambda d: d.update(snapshot_complete=False),
            lambda d: d.update(open_issue_total=6),
            lambda d: d['issues'].append({'number': 300, 'intent': None, 'kind': 'unknown'}),
        ):
            with self.subTest(mutate=mutate):
                data = snapshot()
                mutate(data)
                report = build_report(data)
                self.assertEqual(intent(report, 'scorecard')['assessment'], 'hold_incomplete')
                self.assertEqual(intent(report, 'tooling')['assessment'], 'hold_incomplete')

    def test_unknown_classification_holds_even_when_the_count_matches(self):
        data = snapshot()
        data['issues'][-1] = {'number': 115, 'intent': None, 'kind': 'unknown'}
        report = build_report(data)
        self.assertEqual(report['unknown_issues'], [115])
        self.assertTrue(report['inventory_complete'])
        self.assertFalse(report['classification_complete'])
        self.assertEqual(intent(report, 'scorecard')['assessment'], 'hold_incomplete')

    def test_missing_canonical_parent_does_not_turn_another_issue_into_a_duplicate(self):
        data = snapshot()
        data['issues'][0] = {'number': 300, 'intent': 'scorecard', 'kind': 'parent'}
        row = intent(build_report(data), 'scorecard')
        self.assertEqual(row['assessment'], 'hold_canonical_missing')
        self.assertEqual(row['observed_parents'], [300])
        self.assertEqual(row['potential_duplicates'], [])

    def test_output_is_deterministic_and_does_not_mutate_input(self):
        data = snapshot()
        before = copy.deepcopy(data)
        first = build_report(data)
        self.assertEqual(data, before)
        data['issues'].reverse()
        data['expected_parents'] = dict(reversed(list(data['expected_parents'].items())))
        self.assertEqual(first, build_report(data))

    def test_invalid_or_ambiguous_inputs_are_rejected(self):
        mutations = (
            lambda d: d['issues'].append(copy.deepcopy(d['issues'][0])),
            lambda d: d['issues'][0].update(number=True),
            lambda d: d['issues'][0].update(intent='toolng'),
            lambda d: d['issues'][0].update(kind='unknown_parent'),
            lambda d: d['issues'][0].update(body='private text'),
            lambda d: d.update(snapshot_complete=1),
            lambda d: d.update(observed_at='not-a-timestamp'),
            lambda d: d['expected_parents'].update(tooling=54),
            lambda d: d.update(open_issue_total=-1),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                data = snapshot()
                mutate(data)
                with self.assertRaises(ValueError):
                    build_report(data)


class DuplicateIssueReportCliTests(unittest.TestCase):
    def test_cli_writes_a_new_report_without_overwriting_input_or_existing_output(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'duplicate_issue_report.py'
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'snapshot.json'
            output = Path(directory) / 'report.json'
            original = json.dumps(snapshot())
            source.write_text(original, encoding='utf-8')
            command = [sys.executable, str(script), '--input', str(source), '--output', str(output)]
            first = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(output.read_text(encoding='utf-8')), build_report(snapshot()))
            self.assertNotEqual(subprocess.run(command, capture_output=True, check=False).returncode, 0)
            self.assertNotEqual(subprocess.run(command[:-1] + [str(source)], capture_output=True,
                                               check=False).returncode, 0)
            self.assertEqual(source.read_text(encoding='utf-8'), original)

    def test_duplicate_json_keys_cannot_silently_change_the_snapshot(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'duplicate_issue_report.py'
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'snapshot.json'
            output = Path(directory) / 'report.json'
            source.write_text('{"schema_version": 1, "schema_version": 2}', encoding='utf-8')
            result = subprocess.run([sys.executable, str(script), '--input', str(source),
                                     '--output', str(output)], capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
