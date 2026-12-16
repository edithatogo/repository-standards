import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from maintenance_track_patch import TRACK, build_track_patch

REVISION = 'a' * 40
TASKS = [{'id': 'one', 'issue': 19, 'pr': 285, 'line': 'Receive reviewed source.'},
         {'id': 'two', 'issue': 192, 'pr': 286, 'line': 'Keep the operational gate open.'}]
TEXT = '# Track\n\n- [ ] Receive reviewed source.\n- [ ] Keep the operational gate open.\n\nUnrelated text.\n'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def receipt():
    rows = []
    for task in TASKS:
        rows.append({**{k: task[k] for k in ('id', 'issue', 'pr')},
                     'outcome': 'eligible_completion', 'merged_revision': 'b' * 40,
                     'evidence_run_ids': [123],
                     'track_change': {'path': TRACK, 'revision': REVISION, 'body_sha256': digest(TEXT),
                                      'before': '- [ ] ' + task['line'], 'after': '- [x] ' + task['line']}})
    return {'schema_version': 1, 'scope': 'central_source_criteria_only', 'revision': REVISION,
            'observation_complete': True, 'write_authorized': False, 'close_authorized': False,
            'operational_acceptance_verified': False, 'criteria': rows}


class TrackPatchTests(unittest.TestCase):
    def test_patch_applies_only_two_exact_lines_with_native_git(self):
        result = build_track_patch(receipt(), TASKS, TEXT, REVISION)
        self.assertEqual(result['status'], 'proposed')
        self.assertEqual(result['criteria'], ['one', 'two'])
        self.assertFalse(result['write_authorized'])
        self.assertNotIn('Unrelated text.', result['patch'])
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / TRACK
            path.parent.mkdir(parents=True)
            path.write_text(TEXT)
            subprocess.run(['git', 'init', '-q', d], check=True)
            subprocess.run(['git', '-C', d, 'apply', '--unidiff-zero', '-'], input=result['patch'].encode(), check=True)
            new = path.read_text()
        self.assertEqual(new, TEXT.replace('- [ ]', '- [x]'))
        self.assertEqual(result['result_sha256'], digest(new))

    def test_held_criterion_remains_unchecked_and_recorded_is_noop(self):
        report = receipt()
        report['criteria'][1]['outcome'] = 'held_source_changed'
        report['criteria'][1]['track_change'] = None
        result = build_track_patch(report, TASKS, TEXT, REVISION)
        self.assertEqual(result['criteria'], ['one'])
        self.assertNotIn(TASKS[1]['line'], result['patch'])
        report['criteria'][0].update(outcome='recorded', track_change=None)
        result = build_track_patch(report, TASKS, TEXT, REVISION)
        self.assertEqual(result['status'], 'no_change')
        self.assertEqual(result['patch'], '')

    def test_stale_digest_revision_wrong_target_and_reordered_criterion_hold(self):
        for mode in ('digest', 'revision', 'path', 'after', 'before', 'identity', 'run', 'duplicate', 'incomplete', 'scope'):
            with self.subTest(mode=mode):
                report = receipt()
                text = TEXT
                task = report['criteria'][0]
                change = task['track_change']
                if mode == 'digest':
                    change['body_sha256'] = 'c' * 64
                elif mode == 'revision':
                    report['revision'] = 'd' * 40
                elif mode == 'path':
                    change['path'] = 'AGENTS.md'
                elif mode == 'after':
                    change['after'] += ' forged'
                elif mode == 'before':
                    change['before'] = '- [ ] unrelated'
                elif mode == 'identity':
                    task['issue'] = 42
                elif mode == 'run':
                    task['evidence_run_ids'] = []
                elif mode == 'duplicate':
                    text += '- [ ] Receive reviewed source.\n'
                    for row in report['criteria']:
                        row['track_change']['body_sha256'] = digest(text)
                elif mode == 'incomplete':
                    report['observation_complete'] = False
                else:
                    report['write_authorized'] = True
                result = build_track_patch(report, TASKS, text, REVISION)
                self.assertEqual(result['status'], 'held')
                self.assertNotIn('patch', result)
                self.assertFalse(result['write_authorized'])

    def test_malformed_or_duplicate_task_inventory_holds(self):
        for tasks in ([TASKS[0], TASKS[0]], [], [None], [{'id': 'x'}]):
            with self.subTest(tasks=tasks):
                self.assertEqual(build_track_patch(receipt(), tasks, TEXT, REVISION)['status'], 'held')
