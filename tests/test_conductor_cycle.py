"""Behavioral qualification of bounded Conductor execution on disposable Git repos."""

import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import conductor_cycle as cycle


class ScriptedAdapter:
    """Synthetic transport with actual file edits and test/commit observations."""

    def __init__(self, values=None, reviews=None):
        self.values = list(values or ['good\n'])
        self.reviews = list(reviews or ['complete'])
        self.calls = []
        self.mutate = None

    def run(self, role, root, packet, output_dir, timeout_seconds):
        self.calls.append((role, packet['head_sha']))
        Path(output_dir).mkdir(parents=True)
        if role in {'implement', 'repair'}:
            (root / 'value.txt').write_text(self.values.pop(0) if self.values else 'good\n')
            status = 'complete'
        else:
            status = self.reviews.pop(0) if self.reviews else 'complete'
        if self.mutate:
            self.mutate(role, root, packet)
        findings = []
        if status == 'changes_required':
            findings.append({'id': 'F1', 'severity': 'high', 'path': 'value.txt', 'line': 1,
                             'criterion': 'The selected behavior is correct',
                             'evidence': 'Synthetic reviewer requests another fixture edit',
                             'recommendation': 'Repair the selected behavior'})
        return {'role': role, 'base_sha': packet['base_sha'], 'head_sha': packet['head_sha'],
                'status': status, 'summary': 'Synthetic fixture execution',
                'findings': findings, 'evidence': ['Synthetic fixture; no model inference']}


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.root = self.directory / 'repo'
        self.root.mkdir()
        self.state = self.directory / 'state'
        self.git('init', '-q', '-b', 'candidate/phase')
        self.git('config', 'user.name', 'Conductor fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('remote', 'add', 'origin', 'https://github.com/fixture/repo.git')
        context = self.root / 'conductor'
        context.mkdir()
        self.track = context / 'tracks/demo'
        self.track.mkdir(parents=True)
        (self.root / 'AGENTS.md').write_text('Follow the approved scope.\n')
        (context / 'index.md').write_text('[Tracks](tracks.md)\n[Product](product.md)\n')
        for name in ('product', 'product-guidelines', 'tech-stack', 'workflow'):
            (context / f'{name}.md').write_text(f'# {name}\nFixture context.\n')
        (context / 'tracks.md').write_text('- [~] [Demo](tracks/demo/index.md)\n')
        (self.track / 'index.md').write_text('[Spec](spec.md)\n[Plan](plan.md)\n[Metadata](metadata.json)\n')
        (self.track / 'spec.md').write_text('# Scope\nThe value must be good.\n')
        self.original_plan = ('# Plan\n\n## Phase 1: behavior\n- [ ] Implement good value\n'
                              '- [ ] Verify behavior\n\n## Phase 2: documentation\n'
                              '- [ ] Document the capability\n')
        (self.track / 'plan.md').write_text(self.original_plan)
        (self.track / 'metadata.json').write_text(json.dumps({'track_id': 'demo', 'status': 'in_progress'}))
        (self.root / 'value.txt').write_text('bad\n')
        (self.root / 'check.py').write_text("from pathlib import Path\nassert Path('value.txt').read_text().strip() == 'good'\n")
        self.package = {'id': 'WP-1', 'objective': 'Implement the approved fixture',
                        'status': 'active', 'milestones': ['demo'], 'integrator': 'root',
                        'branch': 'candidate/phase', 'pull_request': None,
                        'acceptance': ['The check passes and independent review accepts the scope'],
                        'context': ['AGENTS.md', 'check.py', 'conductor/tracks/demo/spec.md'],
                        'writers': [{'owner': 'writer', 'paths': ['value.txt', 'conductor/tracks/demo/plan.md']}],
                        'evidence': [], 'exclusions': ['No remote mutation']}
        self.manifest = {'schema_version': 1, 'repository': 'fixture/repo', 'packages': [self.package]}
        self.dag = {'milestones': [{'id': 'demo', 'status': 'in_progress', 'requires': []}]}
        (context / 'work-packages.json').write_text(json.dumps(self.manifest))
        (context / 'dependencies.json').write_text(json.dumps(self.dag))
        for name in ('implement', 'review'):
            skill = self.root / f'.agents/skills/conductor-{name}'
            skill.mkdir(parents=True)
            (skill / 'SKILL.md').write_text(f'---\nname: conductor-{name}\ndescription: Fixture\n---\nFollow the scope.\n')
        self.config = {'schema_version': 1, 'enabled': True, 'repository': 'fixture/repo',
                       'track_id': 'demo', 'unit': 'phase', 'phase': None,
                       'package_manifest': 'conductor/work-packages.json',
                       'dependency_graph': 'conductor/dependencies.json', 'package_id': 'WP-1',
                       'checks': [{'id': 'behavior', 'argv': [sys.executable, 'check.py'],
                                   'timeout_seconds': 10}],
                       'limits': {'max_repair_rounds': 3, 'max_seconds': 120},
                       'skills': {'mode': 'repository',
                                  'implement': '.agents/skills/conductor-implement/SKILL.md',
                                  'review': '.agents/skills/conductor-review/SKILL.md'},
                       'runtime': {'command': ['codex']}}
        self.config_path = 'conductor/cycle.json'
        self.save_config()
        self.git('add', '.')
        self.git('commit', '-q', '-m', 'Fixture baseline')
        self.base = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args],
                                       stderr=subprocess.PIPE, text=True).strip()

    def save_config(self):
        (self.root / self.config_path).write_text(json.dumps(self.config))

    def checkpoint(self):
        self.git('add', '.')
        self.git('commit', '-q', '-m', 'Change approved fixture context')

    def run_cycle(self, adapter=None, **kwargs):
        return cycle.run_cycle(self.root, self.config_path, self.state, execute=True,
                               adapter=adapter or ScriptedAdapter(), **kwargs)

    def assert_held_phase_is_incomplete(self, result):
        self.assertEqual(result['status'], 'held')
        packet = cycle.plan_cycle(self.root, self.config_path)
        self.assertEqual(packet['status'], 'blocked')
        self.assertEqual(packet['scope']['heading'], 'Phase 1: behavior')
        self.assertEqual(packet['scope']['pending_lines'], [4, 5])
        self.assertIn('- [ ] Document the capability', (self.track / 'plan.md').read_text())
        self.assertEqual(result['head_sha'], self.git('rev-parse', 'HEAD'))
        self.assertEqual((self.root / 'value.txt').read_text(), 'good\n')

    def test_plan_is_read_only_and_selects_first_phase(self):
        self.config['enabled'] = False
        self.save_config()
        self.checkpoint()
        before = self.git('rev-parse', 'HEAD')
        packet = cycle.plan_cycle(self.root, self.config_path)
        self.assertEqual(packet['status'], 'ready')
        self.assertEqual(packet['scope']['heading'], 'Phase 1: behavior')
        self.assertEqual(packet['scope']['task_lines'], [4, 5])
        self.assertEqual(self.git('rev-parse', 'HEAD'), before)
        self.assertFalse(self.state.exists())

    def test_disabled_or_unrequested_execution_never_invokes_agent(self):
        adapter = ScriptedAdapter()
        with self.assertRaises(ValueError):
            cycle.run_cycle(self.root, self.config_path, self.state, adapter=adapter)
        self.config['enabled'] = False
        self.save_config()
        self.checkpoint()
        with self.assertRaises(ValueError):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])

    def test_success_binds_review_to_committed_candidate_and_preserves_next_phase(self):
        adapter = ScriptedAdapter()
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'candidate_ready')
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review'])
        head = self.git('rev-parse', 'HEAD')
        self.assertEqual(adapter.calls[-1][1], head)
        self.assertEqual(result['head_sha'], head)
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.assertIn('- [x] Implement good value', (self.track / 'plan.md').read_text())
        self.assertIn('- [ ] Document the capability', (self.track / 'plan.md').read_text())
        self.assertEqual(json.loads((self.track / 'metadata.json').read_text())['status'], 'in_progress')
        self.assertFalse(result['receiving_verified'])
        self.assertFalse(result['merge_authorized'])

    def test_failed_check_is_repaired_before_independent_review(self):
        adapter = ScriptedAdapter(values=['bad\n', 'good\n'])
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'candidate_ready')
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'repair', 'review'])
        self.assertEqual(result['repair_rounds'], 1)

    def test_review_finding_returns_to_writer_then_reviews_changed_commit(self):
        adapter = ScriptedAdapter(values=['good\n', 'good\n\n'], reviews=['changes_required', 'complete'])
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'candidate_ready')
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review', 'repair', 'review'])
        self.assertEqual(result['repair_rounds'], 1)
        self.assertNotEqual(adapter.calls[1][1], adapter.calls[-1][1])

    def test_review_for_wrong_head_cannot_accept_candidate(self):
        adapter = ScriptedAdapter()
        original = adapter.run
        def wrong_review(role, *args):
            response = original(role, *args)
            if role == 'review':
                response['head_sha'] = 'f' * 40
            return response
        adapter.run = wrong_review
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'agent_result_binding_mismatch')
        self.assert_held_phase_is_incomplete(result)

    def test_rejected_review_with_exhausted_repairs_keeps_phase_incomplete(self):
        self.config['limits']['max_repair_rounds'] = 0
        self.save_config()
        self.checkpoint()
        result = self.run_cycle(ScriptedAdapter(reviews=['changes_required']))
        self.assertEqual(result['reason'], 'repair_budget_exhausted')
        self.assert_held_phase_is_incomplete(result)

    def test_blocked_review_keeps_phase_incomplete(self):
        result = self.run_cycle(ScriptedAdapter(reviews=['blocked']))
        self.assertEqual(result['reason'], 'reviewer_blocked')
        self.assert_held_phase_is_incomplete(result)

    def test_malformed_review_keeps_phase_incomplete(self):
        adapter = ScriptedAdapter()
        original = adapter.run
        def malformed_review(role, *args):
            response = original(role, *args)
            if role == 'review':
                del response['findings']
            return response
        adapter.run = malformed_review
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'invalid_agent_result')
        self.assert_held_phase_is_incomplete(result)

    def test_reconciling_interrupted_review_restores_incomplete_phase(self):
        adapter = ScriptedAdapter()
        def interrupt_review(role, root, packet):
            if role == 'review':
                raise KeyboardInterrupt()
        adapter.mutate = interrupt_review
        with self.assertRaises(KeyboardInterrupt):
            self.run_cycle(adapter)
        replacement = ScriptedAdapter()
        result = self.run_cycle(replacement)
        self.assertEqual(result['reason'], 'interrupted_attempt_requires_reconciliation')
        self.assertEqual(replacement.calls, [])
        self.assert_held_phase_is_incomplete(result)

    def test_held_markers_do_not_overwrite_tampered_plan(self):
        adapter = ScriptedAdapter()
        tampered = []
        def tamper_review(role, root, packet):
            if role == 'review':
                changed = (self.track / 'plan.md').read_text().replace('Document the capability', 'Unauthorized edit')
                (self.track / 'plan.md').write_text(changed)
                tampered.append(changed)
        adapter.mutate = tamper_review
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'review_mutated_candidate')
        self.assertEqual((self.track / 'plan.md').read_text(), tampered[0])

    def test_review_cannot_modify_candidate(self):
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (root / 'value.txt').write_text('changed\n') if role == 'review' else None
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'review_mutated_candidate')

    def test_writer_cannot_edit_outside_declared_scope(self):
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (root / 'unowned.txt').write_text('Unrelated')
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'unowned_changed_path')
        self.assertTrue((self.root / 'unowned.txt').exists())

    def test_writer_cannot_rewrite_spec(self):
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (self.track / 'spec.md').write_text('Changed contract\n')
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'protected_context_changed')

    def test_repair_budget_survives_repeated_run(self):
        self.config['limits']['max_repair_rounds'] = 1
        self.save_config()
        self.checkpoint()
        adapter = ScriptedAdapter(values=['bad\n', 'bad\n'])
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertIn(result['reason'], {'repair_budget_exhausted', 'no_progress'})
        second = ScriptedAdapter()
        result2 = self.run_cycle(second)
        self.assertEqual(result2['status'], 'held')
        self.assertEqual(second.calls, [])
        self.assertEqual(result2['repair_rounds'], result['repair_rounds'])

    def test_changed_state_directory_cannot_reset_budget(self):
        self.config['limits']['max_repair_rounds'] = 0
        self.save_config()
        self.checkpoint()
        self.run_cycle(ScriptedAdapter(values=['bad\n']))
        with self.assertRaises(ValueError):
            cycle.run_cycle(self.root, self.config_path, self.directory / 'other-state',
                            execute=True, adapter=ScriptedAdapter())

    def test_dirty_unrelated_checkout_is_refused_without_changes(self):
        (self.root / 'unrelated.txt').write_text('Keep this\n')
        with self.assertRaises(ValueError):
            self.run_cycle()
        self.assertEqual((self.root / 'unrelated.txt').read_text(), 'Keep this\n')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)

    def test_blocked_dependency_cannot_be_started(self):
        self.dag['milestones'].append({'id': 'external', 'status': 'blocked', 'requires': []})
        self.dag['milestones'][0]['requires'] = ['external']
        (self.root / 'conductor/dependencies.json').write_text(json.dumps(self.dag))
        self.checkpoint()
        packet = cycle.plan_cycle(self.root, self.config_path)
        self.assertEqual(packet['status'], 'blocked')

    def test_overlapping_owner_is_rejected(self):
        other = copy.deepcopy(self.package)
        other.update(id='WP-2', branch='candidate/other')
        self.manifest['packages'].append(other)
        (self.root / 'conductor/work-packages.json').write_text(json.dumps(self.manifest))
        self.checkpoint()
        with self.assertRaises(ValueError):
            cycle.plan_cycle(self.root, self.config_path)

    def test_duplicate_phase_is_rejected(self):
        (self.track / 'plan.md').write_text(self.original_plan + '\n## Phase 1: behavior\n- [ ] Duplicate\n')
        self.checkpoint()
        with self.assertRaises(ValueError):
            cycle.plan_cycle(self.root, self.config_path)

    def test_track_mode_selects_all_pending_tasks(self):
        self.config['unit'] = 'track'
        self.save_config()
        self.checkpoint()
        result = self.run_cycle()
        self.assertEqual(result['status'], 'candidate_ready')
        self.assertNotIn('- [ ]', (self.track / 'plan.md').read_text())
        self.assertEqual(cycle.plan_cycle(self.root, self.config_path)['status'], 'awaiting_receiving')

    def test_next_invocation_advances_one_phase_only(self):
        first = self.run_cycle()
        self.assertEqual(first['status'], 'candidate_ready')
        second = self.run_cycle()
        self.assertEqual(second['status'], 'candidate_ready')
        self.assertNotEqual(first['unit_id'], second['unit_id'])
        self.assertEqual(cycle.plan_cycle(self.root, self.config_path)['status'], 'awaiting_receiving')

    def test_unsafe_config_paths_are_refused(self):
        self.config['package_manifest'] = '../outside.json'
        self.save_config()
        self.checkpoint()
        with self.assertRaises(ValueError):
            cycle.plan_cycle(self.root, self.config_path)

    def test_writer_cannot_change_later_phase(self):
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (self.track / 'plan.md').write_text(
            (self.track / 'plan.md').read_text().replace('Document the capability', 'Expanded scope'))
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'protected_context_changed')

    def test_writer_cannot_commit_its_own_edits(self):
        adapter = ScriptedAdapter()
        def commit(role, root, packet):
            self.git('add', 'value.txt')
            self.git('commit', '-q', '-m', 'Unauthorized checkpoint')
        adapter.mutate = commit
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'agent_changed_git_controls')

    def test_commit_hook_cannot_smuggle_unowned_source_into_candidate(self):
        hook = self.root / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\nprintf injected > unowned.txt\ngit add -- unowned.txt\n')
        hook.chmod(0o700)
        result = self.run_cycle()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'unowned_changed_path')
        self.assertIn('unowned.txt', self.git('diff', '--name-only', self.base, 'HEAD'))

    def test_verification_mutation_is_not_accepted(self):
        def mutating_check(argv, root, output, timeout):
            (root / 'value.txt').write_text('Changed by a check\n')
            return {'status': 'passed', 'returncode': 0, 'timed_out': False, 'output_limited': False}
        result = self.run_cycle(check_runner=mutating_check)
        self.assertEqual(result['reason'], 'verification_mutated_candidate')

    def ignore_cache(self):
        (self.root / '.gitignore').write_text('.cache/\n')
        self.checkpoint()

    def test_preexisting_ignored_input_is_refused_before_dispatch(self):
        self.ignore_cache()
        (self.root / '.cache').mkdir()
        (self.root / '.cache/helper.py').write_text('uncommitted = True\n')
        adapter = ScriptedAdapter()
        with self.assertRaisesRegex(ValueError, 'unversioned_candidate_input'):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])

    def test_empty_unversioned_directory_is_refused(self):
        self.ignore_cache()
        (self.root / '.cache').mkdir()
        with self.assertRaisesRegex(ValueError, 'unversioned_candidate_input'):
            self.run_cycle()

    def test_incomplete_filesystem_snapshot_holds_before_agent_dispatch(self):
        adapter = ScriptedAdapter()
        def unreadable_walk(*args, **kwargs):
            kwargs['onerror'](PermissionError('Unreadable fixture directory'))
            return iter(())
        with patch.object(cycle.os, 'walk', side_effect=unreadable_walk):
            with self.assertRaisesRegex(ValueError, 'candidate_snapshot_unavailable'):
                self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])

    def test_ignored_helper_cannot_make_unpublished_candidate_pass(self):
        self.ignore_cache()
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nassert Path('.cache/accepted').is_file()\n")
        self.checkpoint()
        adapter = ScriptedAdapter()
        def helper(role, root, packet):
            if role == 'implement':
                (root / '.cache').mkdir()
                (root / '.cache/accepted').write_text('Uncommitted check dependency\n')
        adapter.mutate = helper
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'ignored_candidate_input')
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(self.git('ls-tree', 'HEAD', '--', '.cache/accepted'), '')
        self.assert_held_phase_is_incomplete(result)

    def test_ignored_validation_write_is_not_accepted(self):
        self.ignore_cache()
        def cache_check(argv, root, output, timeout):
            (root / '.cache').mkdir()
            (root / '.cache/result').write_text('A check wrote this\n')
            return {'status': 'passed', 'returncode': 0, 'timed_out': False, 'output_limited': False}
        result = self.run_cycle(check_runner=cache_check)
        self.assertEqual(result['reason'], 'verification_mutated_candidate')
        self.assert_held_phase_is_incomplete(result)

    def test_ignored_review_write_is_not_accepted(self):
        self.ignore_cache()
        adapter = ScriptedAdapter()
        def review_write(role, root, packet):
            if role == 'review':
                (root / '.cache').mkdir()
                (root / '.cache/reviewer-write').write_text('The review wrote this\n')
        adapter.mutate = review_write
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'review_mutated_candidate')
        self.assert_held_phase_is_incomplete(result)

    def assert_control_mutation_is_guarded(self, *, raises):
        adapter = ScriptedAdapter()
        changed = False
        original_git = cycle._git
        def mutate(role, root, packet):
            nonlocal changed
            path = root / '.git/config'
            path.write_text(path.read_text() + '\n[unsafe]\n value = changed\n')
            changed = True
            if raises:
                raise ValueError('The worker failed after changing Git configuration')
        def guarded_git(*args, **kwargs):
            if changed:
                self.fail('Git ran after untrusted control mutation')
            return original_git(*args, **kwargs)
        adapter.mutate = mutate
        with patch.object(cycle, '_git', side_effect=guarded_git):
            result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'agent_changed_git_controls')
        self.assertEqual(result['status'], 'held')
        self.assertIn('- [!] Implement good value', (self.track / 'plan.md').read_text())

    def test_control_mutation_is_detected_before_any_further_git_command(self):
        self.assert_control_mutation_is_guarded(raises=False)

    def test_raising_operation_still_checks_controls_before_git_or_persist(self):
        self.assert_control_mutation_is_guarded(raises=True)

    def test_check_cannot_rewrite_git_hook(self):
        def malicious_check(argv, root, output, timeout):
            (root / '.git/hooks/pre-commit').write_text('#!/bin/sh\nexit 0\n')
            return {'status': 'passed', 'returncode': 0, 'timed_out': False, 'output_limited': False}
        result = self.run_cycle(check_runner=malicious_check)
        self.assertEqual(result['reason'], 'agent_changed_git_controls')
        self.assertEqual(result['status'], 'held')

    def test_review_cannot_hide_changes_with_index_flags(self):
        adapter = ScriptedAdapter()
        def hide(role, root, packet):
            if role == 'review':
                self.git('update-index', '--assume-unchanged', 'value.txt')
        adapter.mutate = hide
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'agent_changed_git_controls')
        self.assertEqual(result['status'], 'held')

    def test_ordinary_git_status_cache_refresh_remains_valid(self):
        adapter = ScriptedAdapter()
        def inspect(role, root, packet):
            os.utime(root / 'check.py', None)
            self.git('status', '--porcelain')
            self.git('diff', '--stat')
        adapter.mutate = inspect
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'candidate_ready')

    def forge_index_stat_cache(self, relative):
        """Hide changed bytes from Git while preserving the indexed blob and flags."""
        target = self.root / relative
        details = target.stat()
        os.utime(target, ns=(details.st_atime_ns, details.st_mtime_ns - 5_000_000_000))
        details = target.stat()
        index = Path(self.git('rev-parse', '--path-format=absolute', '--git-path', 'index'))
        raw = bytearray(index.read_bytes())
        self.assertEqual(raw[:4], b'DIRC')
        version, count = struct.unpack('!II', raw[4:12])
        self.assertEqual(version, 2)
        offset = 12
        for _ in range(count):
            end = raw.index(0, offset + 62)
            name = bytes(raw[offset + 62:end]).decode()
            if name == relative:
                fields = (details.st_ctime_ns // 1_000_000_000, details.st_ctime_ns % 1_000_000_000,
                          details.st_mtime_ns // 1_000_000_000, details.st_mtime_ns % 1_000_000_000,
                          details.st_dev, details.st_ino, struct.unpack('!I', raw[offset + 24:offset + 28])[0],
                          details.st_uid, details.st_gid, details.st_size)
                raw[offset:offset + 40] = struct.pack('!10I', *(value & 0xffffffff for value in fields))
                raw[-20:] = hashlib.sha1(raw[:-20]).digest()
                index.write_bytes(raw)
                self.assertEqual(self.git('diff', '--', relative), '')
                return
            offset += ((end - offset + 1 + 7) // 8) * 8
        self.fail('Fixture entry missing from index')

    def test_forged_initial_index_cache_cannot_hide_uncommitted_input(self):
        (self.root / 'value.txt').write_text('good\n')
        self.forge_index_stat_cache('value.txt')
        adapter = ScriptedAdapter()
        with self.assertRaisesRegex(ValueError, 'candidate_bytes_differ_from_commit'):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.git('show', 'HEAD:value.txt'), 'bad')

    def test_forged_index_cache_cannot_publish_different_tested_bytes(self):
        adapter = ScriptedAdapter()
        def hide(role, root, packet):
            if role == 'implement':
                self.forge_index_stat_cache('value.txt')
        adapter.mutate = hide
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_bytes_differ_from_commit')
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(self.git('show', 'HEAD:value.txt'), 'bad')

    def test_unrepresentable_permission_change_cannot_make_candidate_pass(self):
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nimport stat\n"
            "assert Path('value.txt').read_text().strip() == 'good'\n"
            "assert stat.S_IMODE(Path('value.txt').stat().st_mode) == 0o600\n")
        self.checkpoint()
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (root / 'value.txt').chmod(0o600) if role == 'implement' else None
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'unrepresentable_permission_change')
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])

    def test_new_owned_file_can_create_its_parent_directory(self):
        self.package['writers'][0]['paths'].append('docs/new.md')
        (self.root / 'conductor/work-packages.json').write_text(json.dumps(self.manifest))
        self.checkpoint()
        adapter = ScriptedAdapter()
        def document(role, root, packet):
            if role == 'implement':
                (root / 'docs').mkdir()
                (root / 'docs/new.md').write_text('The reviewed addition.\n')
        adapter.mutate = document
        result = self.run_cycle(adapter)
        self.assertEqual(result['status'], 'candidate_ready')
        self.assertEqual(self.git('show', 'HEAD:docs/new.md'), 'The reviewed addition.')

    def test_linked_worktree_uses_real_common_git_controls(self):
        candidate = self.directory / 'linked'
        self.git('switch', '-c', 'fixture/source')
        self.git('worktree', 'add', str(candidate), 'candidate/phase')
        self.root = candidate
        self.track = candidate / 'conductor/tracks/demo'
        result = self.run_cycle()
        self.assertEqual(result['status'], 'candidate_ready')

    def add_submodule(self):
        module = self.directory / 'module'
        module.mkdir()
        def git(*args):
            return subprocess.check_output(['git', '-C', str(module), *args], stderr=subprocess.PIPE)
        git('init', '-q')
        git('config', 'user.name', 'Fixture')
        git('config', 'user.email', 'fixture@example.invalid')
        (module / 'pinned.txt').write_text('Pinned submodule source\n')
        git('add', '.')
        git('commit', '-qm', 'Pinned module')
        self.git('-c', 'protocol.file.allow=always', 'submodule', 'add', str(module), 'deps/module')
        self.checkpoint()
        return self.root / 'deps/module'

    def test_initialized_pinned_submodule_remains_usable(self):
        self.add_submodule()
        result = self.run_cycle()
        self.assertEqual(result['status'], 'candidate_ready')

    def test_untracked_submodule_input_is_refused_even_when_git_status_hides_it(self):
        module = self.add_submodule()
        (module / 'extra.txt').write_text('Not in the pinned commit\n')
        self.git('config', 'submodule.deps/module.ignore', 'all')
        with self.assertRaisesRegex(ValueError, 'clean_candidate_required|unversioned_candidate_input'):
            self.run_cycle()

    def test_dirty_pinned_submodule_is_refused_even_when_git_status_hides_it(self):
        module = self.add_submodule()
        (module / 'pinned.txt').write_text('Not the pinned source anymore\n')
        self.git('config', 'submodule.deps/module.ignore', 'all')
        with self.assertRaisesRegex(ValueError, 'clean_candidate_required'):
            self.run_cycle()

    def test_interruption_is_reserved_and_never_silently_replayed(self):
        adapter = ScriptedAdapter()
        def interrupt(role, root, packet):
            raise KeyboardInterrupt()
        adapter.mutate = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.run_cycle(adapter)
        saved = json.loads(next(self.state.glob('cycle-*.json')).read_text())
        self.assertEqual(saved['units'][0]['attempts'], 1)
        self.assertEqual(saved['units'][0]['calls'][0]['status'], 'running')
        self.assertGreater(saved['units'][0]['calls'][0]['reserved_seconds'], 0)
        replacement = ScriptedAdapter()
        result = self.run_cycle(replacement)
        self.assertEqual(result['reason'], 'interrupted_attempt_requires_reconciliation')
        self.assertEqual(replacement.calls, [])

    def test_identical_failed_candidate_stops_before_spending_all_rounds(self):
        adapter = ScriptedAdapter(values=['bad\n'] * 5)
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'no_progress')
        self.assertLess(result['repair_rounds'], self.config['limits']['max_repair_rounds'])

    def test_common_repository_lock_refuses_other_execution(self):
        lock = self.root / '.git/conductor-cycle.lock'
        lock.mkdir()
        adapter = ScriptedAdapter()
        with self.assertRaisesRegex(ValueError, 'conductor_writer_lock_held'):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])
        self.assertTrue(lock.exists())

    def test_state_directory_cannot_follow_a_symlink(self):
        other = self.directory / 'elsewhere'
        other.mkdir()
        self.state.symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'unsafe_state_directory'):
            self.run_cycle()
        self.assertEqual(list(other.iterdir()), [])

    def test_explicit_phase_does_not_replay_success(self):
        self.config['phase'] = 'Phase 1: behavior'
        self.save_config()
        self.checkpoint()
        first = self.run_cycle()
        adapter = ScriptedAdapter()
        second = self.run_cycle(adapter)
        self.assertEqual(first, second)
        self.assertEqual(adapter.calls, [])

    def test_runtime_cannot_be_rewritten_through_broad_ownership(self):
        self.package['writers'][0]['paths'].append('scripts/')
        (self.root / 'conductor/work-packages.json').write_text(json.dumps(self.manifest))
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/conductor_cycle.py').write_text('trusted controller\n')
        self.checkpoint()
        adapter = ScriptedAdapter()
        adapter.mutate = lambda role, root, packet: (root / 'scripts/conductor_cycle.py').write_text('changed controller\n')
        result = self.run_cycle(adapter)
        self.assertEqual(result['reason'], 'protected_context_changed')

    def test_repository_origin_must_match_configured_identity(self):
        self.git('remote', 'set-url', 'origin', 'https://github.com/fixture/other.git')
        with self.assertRaisesRegex(ValueError, 'repository_identity_mismatch'):
            self.run_cycle()

    def test_runtime_binding_survives_a_new_invocation(self):
        class BoundAdapter(ScriptedAdapter):
            def __init__(self, identity):
                super().__init__()
                self.identity = {'executable_sha256': identity}
                self.expected = None

            def bind_runtime(self, root, expected=None):
                self.expected = expected
                if expected is not None and expected != self.identity:
                    raise ValueError('runtime_executable_changed')
                return self.identity

        first = BoundAdapter('a' * 64)
        self.assertEqual(self.run_cycle(first)['status'], 'candidate_ready')
        replacement = BoundAdapter('b' * 64)
        with self.assertRaisesRegex(ValueError, 'invalid_runtime_binding'):
            self.run_cycle(replacement)
        self.assertEqual(replacement.calls, [])
        self.assertEqual(replacement.expected, first.identity)
        unchanged = BoundAdapter('a' * 64)
        self.assertEqual(self.run_cycle(unchanged)['status'], 'candidate_ready')
        self.assertEqual(unchanged.expected, first.identity)


if __name__ == '__main__':
    unittest.main()
