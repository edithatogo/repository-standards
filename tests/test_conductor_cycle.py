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
import conductor_cycle_runtime as runtime


def write_regular(path, text):
    """Create a Git-representable fixture inside the private temporary repository."""
    path.write_text(text)
    path.chmod(0o644)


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


class NativeScriptedAdapter(ScriptedAdapter):
    """Synthetic semantics with native on-disk evidence; never runs a model."""

    def __init__(self, config, values=None, reviews=None):
        super().__init__(values=values, reviews=reviews)
        self.native = runtime.CodexAdapter(config['runtime'], config['skills'])

    def bind_runtime(self, root, expected=None):
        return self.native.bind_runtime(root, expected=expected)

    def run(self, role, root, packet, output_dir, timeout_seconds):
        result = super().run(role, root, packet, output_dir, timeout_seconds)
        output = Path(output_dir)
        output.chmod(0o700)
        _, protocol = self.native._protocol(root, role)
        log = b'Synthetic native-shaped fixture; no model inference.\n'
        process = {'status': 'passed', 'returncode': 0, 'timed_out': False, 'output_limited': False,
                   'output_path': str(output / 'process.log'), 'output_sha256': hashlib.sha256(log).hexdigest()}
        records = {'invocation.json': {'role': role, 'packet': packet, 'protocol': protocol,
                                      'runtime': self.native.bind_runtime(root)},
                   'schema.json': runtime.RESULT_SCHEMA, 'process.json': process, 'result.json': result}
        for name, value in records.items():
            (output / name).write_bytes(runtime._json_bytes(value))
        (output / 'process.log').write_bytes(log)
        (output / 'prompt.txt').write_text('Synthetic selected issue/phase fixture; no inference.\n')
        return result


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.root = self.directory / 'repo'
        self.root.mkdir()
        self.state = self.directory / 'state'
        self.git('init', '-q', '-b', 'candidate/phase')
        # A host filesystem monitor can create a Unix socket in the disposable
        # repository. The native snapshot correctly refuses non-regular entries.
        self.git('config', '--local', 'core.fsmonitor', 'false')
        # Detached post-commit maintenance must not race read-only observations.
        self.git('config', 'maintenance.auto', 'false')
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
        write_regular(self.root / 'value.txt', 'bad\n')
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

    def issue_binding(self, starting_attempts=1, max_attempts=4):
        executable = self.directory / 'runtime/codex'
        executable.parent.mkdir()
        executable.write_text('#!/bin/sh\nexit 97\n')
        executable.chmod(0o755)
        self.config['runtime']['command'] = [str(executable)]
        self.save_config()
        self.checkpoint()
        self.base = self.git('rev-parse', 'HEAD')
        packet = cycle.plan_cycle(self.root, self.config_path)
        execution = {'kind': 'conductor_cycle', 'config_path': self.config_path,
                     'config_digest': cycle._digest(self.config), 'unit_id': packet['unit_id'],
                     'unit': packet['scope']['mode'], 'phase': packet['scope']['heading'],
                     'branch': packet['branch'], 'plan_path': packet['plan_path'],
                     'plan_sha256': cycle._digest((self.track / 'plan.md').read_bytes()),
                     'pending_lines': packet['scope']['pending_lines'],
                     'control_digest': cycle._digest(packet['control_digests']),
                     'scope_digest': cycle._digest(packet['scope']), 'owned_paths': sorted(packet['owned_paths'])}
        return {'schema_version': 1, 'executor': 'issue_lifecycle', 'repository': 'fixture/repo',
                'repository_id': 12, 'issue_id': 34, 'issue_number': 5, 'issue_digest': 'a' * 64,
                'work_item_sha256': 'b' * 64, 'policy_digest': 'c' * 64, 'claim_fence': 7,
                'claimant': 'fixture-worker', 'starting_attempts': starting_attempts,
                'max_attempts': max_attempts, 'source_sha': self.base, 'track_id': 'demo',
                'package_id': 'WP-1', 'execution': execution,
                'issue_context': {'snapshot': {'title': 'Make the value good'},
                                  'acceptance': ['The selected value is good']}}

    def authorizer(self, binding, observed=None):
        def authorize(role, packet, unit):
            common = Path(self.git('rev-parse', '--path-format=absolute', '--git-common-dir'))
            self.assertTrue((common / 'conductor-cycle.lock').is_dir())
            self.assertEqual(packet['issue_context'], binding['issue_context'])
            self.assertEqual(packet['execution_binding_sha256'], cycle._digest(binding))
            attempt = unit['attempts'] + 1
            charge = {'schema_version': 1, 'execution_binding_sha256': cycle._digest(binding),
                      'work_item_sha256': binding['work_item_sha256'], 'claim_fence': binding['claim_fence'],
                      'claim_version': 10 + attempt, 'issue_attempt': binding['starting_attempts'] + attempt,
                      'cycle_attempt': attempt, 'role': role}
            if observed is not None:
                observed.append(copy.deepcopy(charge))
            return charge
        return authorize

    def run_bound(self, binding, adapter=None, before_dispatch=None):
        return self.run_cycle(adapter or NativeScriptedAdapter(self.config), execution_binding=binding,
                              before_dispatch=before_dispatch or self.authorizer(binding))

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

    def test_disposable_repository_keeps_native_special_file_refusal(self):
        self.assertEqual(self.git('config', '--local', '--get', 'core.fsmonitor'), 'false')
        if not hasattr(os, 'mkfifo'):
            self.skipTest('POSIX special file support is required for the snapshot refusal check')
        os.mkfifo(self.root / '.git' / 'fixture-pipe')
        adapter = ScriptedAdapter()
        result = self.run_cycle(adapter)
        self.assertEqual((result['status'], result['reason']), ('held', 'unsafe_candidate_entry'))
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
        adapter.mutate = lambda role, root, packet: write_regular(root / 'unowned.txt', 'Unrelated')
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
                write_regular(root / '.cache/accepted', 'Uncommitted check dependency\n')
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
            write_regular(root / '.cache/result', 'A check wrote this\n')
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
                write_regular(root / '.cache/reviewer-write', 'The review wrote this\n')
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

    def test_committed_file_check_does_not_admit_a_matching_short_hash_claim(self):
        before = cycle._files_snapshot(self.root, [0, 0])
        (self.root / 'value.txt').write_text('different fixture bytes\n')
        changed = cycle._files_snapshot(self.root, [0, 0])
        row = changed['value.txt']
        changed['value.txt'] = (*row[:2], before['value.txt'][2], row[3])
        # A synthetic misleading legacy identity must not replace the
        # independent comparison with actual committed bytes.
        with patch.object(cycle, '_files_snapshot', return_value=changed):
            with self.assertRaisesRegex(cycle.CycleError, 'candidate_bytes_differ_from_commit'):
                cycle._committed_source_matches(self.root)

    def test_committed_link_check_does_not_admit_a_matching_short_hash_claim(self):
        link = self.root / 'fixture-link'
        link.symlink_to('value.txt')
        self.checkpoint()
        expected = self.git('rev-parse', 'HEAD:fixture-link')
        link.unlink()
        link.symlink_to('different-fixture.txt')
        with patch.object(cycle.hashlib, 'new') as legacy_hash:
            legacy_hash.return_value.hexdigest.return_value = expected
            with self.assertRaisesRegex(cycle.CycleError, 'candidate_bytes_differ_from_commit'):
                cycle._committed_source_matches(self.root)

    def test_committed_blob_stream_retains_the_snapshot_size_contract(self):
        (self.root / 'large-fixture.bin').write_bytes(b'x' * (16 * 1024 * 1024 + 1))
        self.checkpoint()
        cycle._committed_source_matches(self.root)

    def test_committed_blob_stream_rejects_short_extra_and_failed_reads(self):
        revision = self.git('rev-parse', 'HEAD:value.txt')
        for size in (3, 5):
            with self.subTest(size=size):
                with self.assertRaisesRegex(cycle.CycleError, 'candidate_blob_size_mismatch'):
                    cycle._committed_blob_digest(self.root, revision, size, cycle.time.monotonic() + 10)
        with self.assertRaisesRegex(cycle.CycleError, 'git_command_failed'):
            cycle._committed_blob_digest(self.root, '0' * 40, 4, cycle.time.monotonic() + 10)

    def test_committed_blob_stream_refuses_an_expired_budget_before_dispatch(self):
        with patch.object(cycle.subprocess, 'Popen') as native:
            with self.assertRaisesRegex(cycle.CycleError, 'git_command_failed'):
                cycle._committed_blob_digest(self.root, '0' * 40, 4, 0)
            native.assert_not_called()

    def test_committed_blob_inventory_refuses_an_oversized_object_before_reading(self):
        listing = (f'100644 blob {"0" * 40} {cycle.MAX_SNAPSHOT_BYTES + 1}\tvalue.txt\0').encode()
        with patch.object(cycle, '_git', return_value=listing), patch.object(cycle.subprocess, 'Popen') as native:
            with self.assertRaisesRegex(cycle.CycleError, 'candidate_snapshot_limit'):
                cycle._committed_source_matches(self.root)
            native.assert_not_called()

    def test_committed_byte_checks_support_native_sha256_repositories_and_links(self):
        self.root = self.directory / 'sha256-repo'
        self.root.mkdir()
        self.git('init', '-q', '--object-format=sha256')
        self.git('config', 'user.name', 'Conductor fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.root / 'file.txt').write_bytes(b'fixture bytes\n')
        (self.root / 'link').symlink_to('file.txt')
        self.checkpoint()
        self.assertEqual(len(self.git('rev-parse', 'HEAD')), 64)
        cycle._committed_source_matches(self.root)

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
                write_regular(root / 'docs/new.md', 'The reviewed addition.\n')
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
        self.git('-c', 'core.fsmonitor=false', '-c', 'protocol.file.allow=always',
                 'submodule', 'add', str(module), 'deps/module')
        self.git('-C', 'deps/module', 'config', '--local', 'core.fsmonitor', 'false')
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

    def test_issue_bound_candidate_requires_complete_native_evidence(self):
        binding = self.issue_binding()
        charges = []
        adapter = NativeScriptedAdapter(self.config)
        def reserved_before_operation(role, root, packet):
            if role == 'implement':
                saved = json.loads(next(self.state.glob('cycle-*.json')).read_bytes())
                self.assertEqual(saved['units'][0]['attempts'], 1)
                self.assertEqual(saved['units'][0]['dispatch_authorizations'], charges)
                self.assertIn('untrusted task data', packet['issue_context_notice'])
        adapter.mutate = reserved_before_operation
        result = self.run_bound(binding, adapter, self.authorizer(binding, charges))
        self.assertEqual(result['status'], 'candidate_ready')
        evidence = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(evidence['candidate_head'], self.git('rev-parse', 'HEAD'))
        self.assertEqual(evidence['candidate_tree'], self.git('rev-parse', 'HEAD^{tree}'))
        self.assertEqual(evidence['base_sha'], binding['source_sha'])
        self.assertEqual(evidence['attempts'], 1)
        self.assertEqual(evidence['checks'][0]['argv'], self.config['checks'][0]['argv'])
        self.assertEqual(evidence['checks'][0]['stage'], 'candidate-head')
        self.assertEqual(evidence['review']['role'], 'review')
        self.assertEqual(evidence['patch_sha256'], hashlib.sha256(evidence['patch'].encode()).hexdigest())
        supplied_digest = evidence.pop('evidence_sha256')
        self.assertEqual(supplied_digest, cycle._digest(evidence))
        for field in ('receiving_verified', 'merge_authorized', 'write_authorized', 'close_authorized'):
            self.assertIs(evidence[field], False)
        self.assertIn('- [ ] Document the capability', (self.track / 'plan.md').read_text())

    def test_bound_replay_cannot_omit_change_or_reuse_issue_authorization(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        for supplied, callback in ((None, None), (binding, None),
                                   ({**binding, 'claim_fence': 8}, self.authorizer(binding)),
                                   (binding, self.authorizer(binding))):
            with self.subTest(binding=supplied is not None, callback=callback is not None):
                adapter = NativeScriptedAdapter(self.config)
                with self.assertRaises(cycle.CycleError):
                    self.run_cycle(adapter, execution_binding=supplied, before_dispatch=callback)
                self.assertEqual(adapter.calls, [])
        self.assertEqual(cycle.candidate_evidence(self.root, self.config_path, self.state, binding)['attempts'], 1)

    def test_binding_locator_prevents_downgrade_after_private_binding_loss(self):
        binding = self.issue_binding()
        charges = []
        self.run_bound(binding, before_dispatch=self.authorizer(binding, charges))
        charged = copy.deepcopy(charges)
        self.assertEqual([charge['issue_attempt'] for charge in charged], [binding['starting_attempts'] + 1])
        head = self.git('rev-parse', 'HEAD')
        plan = (self.track / 'plan.md').read_bytes()
        path = next(self.state.glob('cycle-*.json'))
        locator = next((self.root / '.git').glob('conductor-cycle-*.json'))
        location = json.loads(locator.read_bytes())
        saved = json.loads(path.read_bytes())
        del saved['execution_binding']
        path.write_text(json.dumps(saved))
        for remove_locator_binding in (False, True):
            with self.subTest(remove_locator_binding=remove_locator_binding):
                if remove_locator_binding:
                    del location['execution_binding_sha256']
                    locator.write_text(json.dumps(location))
                locator_bytes = locator.read_bytes()
                history = {str(item.relative_to(self.state)): item.read_bytes()
                           for item in self.state.rglob('*') if item.is_file()}
                for adapter in (ScriptedAdapter(), NativeScriptedAdapter(self.config)):
                    with self.assertRaisesRegex(cycle.CycleError, 'execution_binding_mismatch'):
                        self.run_cycle(adapter)
                    self.assertEqual(adapter.calls, [])
                with self.assertRaises(cycle.CycleError):
                    cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
                self.assertEqual({str(item.relative_to(self.state)): item.read_bytes()
                                  for item in self.state.rglob('*') if item.is_file()}, history)
                self.assertEqual(locator.read_bytes(), locator_bytes)
                self.assertEqual(charges, charged)
                self.assertEqual(self.git('rev-parse', 'HEAD'), head)
                self.assertEqual((self.track / 'plan.md').read_bytes(), plan)

    def test_issue_binding_rejects_source_contract_drift_before_dispatch(self):
        binding = self.issue_binding()
        for key, value in (('source_sha', 'f' * 40), ('repository', 'fixture/other')):
            adapter = NativeScriptedAdapter(self.config)
            changed = {**binding, key: value}
            with self.subTest(key=key), self.assertRaisesRegex(cycle.CycleError, 'execution_binding_mismatch'):
                self.run_bound(changed, adapter)
            self.assertEqual(adapter.calls, [])
        changed = copy.deepcopy(binding)
        changed['execution']['pending_lines'] = [8]
        with self.assertRaisesRegex(cycle.CycleError, 'execution_binding_mismatch'):
            self.run_bound(changed)
        self.assertEqual((self.track / 'plan.md').read_text(), self.original_plan)

    def test_denied_issue_guard_holds_without_counting_or_dispatching(self):
        binding = self.issue_binding()
        adapter = NativeScriptedAdapter(self.config)
        def deny(role, packet, unit):
            self.assertEqual(unit['attempts'], 0)
            self.assertEqual((self.track / 'plan.md').read_text(), self.original_plan)
            raise ValueError('private issue admission failure')
        result = self.run_bound(binding, adapter, deny)
        self.assertEqual((result['status'], result['reason'], result['attempts']),
                         ('held', 'dispatch_authorization_failed', 0))
        self.assertEqual(adapter.calls, [])
        self.assertEqual((self.track / 'plan.md').read_text(), self.original_plan)

    def test_repair_requires_another_issue_charge_before_its_attempt(self):
        binding = self.issue_binding()
        charges = []
        authorize = self.authorizer(binding, charges)
        def deny_repair(role, packet, unit):
            if role == 'repair':
                self.assertEqual(unit['attempts'], 1)
                raise ValueError('claim was revoked')
            return authorize(role, packet, unit)
        adapter = NativeScriptedAdapter(self.config, values=['bad\n', 'good\n'])
        result = self.run_bound(binding, adapter, deny_repair)
        self.assertEqual(result['reason'], 'dispatch_authorization_failed')
        self.assertEqual((result['attempts'], result['repair_rounds']), (1, 0))
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(len(charges), 1)

    def test_native_evidence_reconstructs_charged_repair_and_fresh_review(self):
        binding = self.issue_binding()
        charges = []
        adapter = NativeScriptedAdapter(self.config, values=['bad\n', 'good\n'])
        result = self.run_bound(binding, adapter, self.authorizer(binding, charges))
        self.assertEqual(result['status'], 'candidate_ready')
        evidence = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(evidence['attempts'], 2)
        self.assertEqual([item['issue_attempt'] for item in charges], [2, 3])
        self.assertEqual([item['role'] for item in charges], ['implement', 'repair'])

    def test_invalid_charge_receipt_does_not_authorize_native_operation(self):
        binding = self.issue_binding()
        valid = self.authorizer(binding)
        def wrong_charge(role, packet, unit):
            return {**valid(role, packet, unit), 'issue_attempt': 1}
        adapter = NativeScriptedAdapter(self.config)
        result = self.run_bound(binding, adapter, wrong_charge)
        self.assertEqual(result['reason'], 'invalid_dispatch_authorization')
        self.assertEqual(result['attempts'], 0)
        self.assertEqual(adapter.calls, [])
        with self.assertRaises(cycle.CycleError):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

    def test_authorized_but_not_executed_attempt_remains_spent(self):
        binding = self.issue_binding()
        charges = []
        adapter = NativeScriptedAdapter(self.config)
        with patch.object(cycle, '_mark', side_effect=cycle.CycleError('marker_write_failed')):
            result = self.run_bound(binding, adapter, self.authorizer(binding, charges))
        self.assertEqual((result['status'], result['attempts']), ('held', 1))
        self.assertEqual(adapter.calls, [])
        saved = json.loads(next(self.state.glob('cycle-*.json')).read_bytes())['units'][0]
        self.assertEqual(saved['dispatch_authorizations'], charges)
        self.assertEqual(saved['calls'], [])
        with self.assertRaisesRegex(cycle.CycleError, 'bound_cycle_already_started'):
            self.run_bound(binding)

    def test_lost_native_reservation_never_replays_an_external_charge(self):
        binding = self.issue_binding()
        charges = []
        original = cycle._save
        def interrupt_reservation(path, value):
            if value.get('units') and value['units'][0]['attempts'] == 1:
                raise KeyboardInterrupt()
            return original(path, value)
        adapter = NativeScriptedAdapter(self.config)
        with patch.object(cycle, '_save', side_effect=interrupt_reservation), self.assertRaises(KeyboardInterrupt):
            self.run_bound(binding, adapter, self.authorizer(binding, charges))
        self.assertEqual(len(charges), 1)
        self.assertEqual(adapter.calls, [])
        with self.assertRaisesRegex(cycle.CycleError, 'bound_cycle_already_started'):
            self.run_bound(binding)
        with self.assertRaises(cycle.CycleError):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

    def test_partial_native_publication_cannot_import_a_ready_summary(self):
        binding = self.issue_binding()
        original = cycle._exclusive_artifact
        def incomplete(path, raw):
            if path.name == 'candidate.patch':
                path.write_bytes(raw[:9])
                raise cycle.CycleError('candidate_artifact_publication_failed')
            return original(path, raw)
        with patch.object(cycle, '_exclusive_artifact', side_effect=incomplete):
            result = self.run_bound(binding)
        self.assertEqual(result['status'], 'held')
        saved = json.loads(next(self.state.glob('cycle-*.json')).read_bytes())['units'][0]
        directory = Path(saved['calls'][0]['output_dir']).parent
        self.assertEqual(json.loads((directory / 'receipt.json').read_bytes())['status'], 'candidate_ready')
        self.assertTrue((directory / 'held-receipt.json').is_file())
        self.assertNotIn('candidate_artifacts', saved)
        self.assertIn('- [!] Implement good value', (self.track / 'plan.md').read_text())
        with self.assertRaises(cycle.CycleError):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

    def test_missing_native_agent_artifact_is_not_a_successful_call(self):
        binding = self.issue_binding()
        adapter = NativeScriptedAdapter(self.config)
        original = adapter.run
        def missing(role, root, packet, output, timeout):
            result = original(role, root, packet, output, timeout)
            (output / 'process.json').unlink()
            return result
        adapter.run = missing
        result = self.run_bound(binding, adapter)
        self.assertEqual((result['status'], result['reason']), ('held', 'incomplete_native_call_evidence'))
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])

    def test_native_reader_rejects_substituted_final_and_call_artifacts(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        unit = json.loads(next(self.state.glob('cycle-*.json')).read_bytes())['units'][0]
        directory = Path(unit['calls'][0]['output_dir']).parent
        paths = [directory / 'receipt.json', directory / 'candidate.patch',
                 Path(unit['calls'][-1]['output_dir']) / 'process.log',
                 Path(unit['calls'][-1]['output_dir']) / 'result.json']
        for path in paths:
            raw = path.read_bytes()
            with self.subTest(path=path.name):
                path.write_bytes(raw + b'\nsubstituted\n')
                with self.assertRaises(cycle.CycleError):
                    cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
            path.write_bytes(raw)
        self.assertEqual(cycle.candidate_evidence(self.root, self.config_path, self.state, binding)['status'], 'verified')

    def test_native_reader_rejects_hidden_or_unversioned_candidate_bytes(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        path = self.root / 'value.txt'
        path.write_text('evil\n')
        self.forge_index_stat_cache('value.txt')
        with self.assertRaisesRegex(cycle.CycleError, 'candidate_bytes_differ_from_commit'):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.git('checkout', '--', 'value.txt')
        (self.root / 'extra-input.txt').write_text('Unversioned input\n')
        with self.assertRaises(cycle.CycleError):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

    def test_native_reader_rejects_summary_check_review_and_charge_substitution(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        path = next(self.state.glob('cycle-*.json'))
        raw = path.read_bytes()
        mutations = {
            'missing check': lambda unit: unit.update(checks=[]),
            'extra check': lambda unit: unit['checks'].append(copy.deepcopy(unit['checks'][0])),
            'wrong stage': lambda unit: unit['checks'][0].update(stage='working-tree'),
            'wrong argv': lambda unit: unit['calls'][-2]['check'].update(argv=['different-check']),
            'missing review call': lambda unit: unit['calls'].pop(),
            'wrong review role': lambda unit: unit['review'].update(role='implement'),
            'wrong charge': lambda unit: unit['dispatch_authorizations'][0].update(claim_fence=99),
            'wrong unit': lambda unit: unit.update(unit_id='different-unit'),
        }
        for label, mutate in mutations.items():
            value = json.loads(raw)
            mutate(value['units'][0])
            path.write_text(json.dumps(value))
            with self.subTest(label=label), self.assertRaises(cycle.CycleError):
                cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        path.write_bytes(raw)
        self.assertEqual(cycle.candidate_evidence(self.root, self.config_path, self.state, binding)['status'], 'verified')

    def test_native_reader_reconstructs_only_selected_base_plan_markers(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        plan = self.track / 'plan.md'
        plan.write_text(plan.read_text().replace('- [ ] Document', '- [x] Document'))
        self.checkpoint()
        path = next(self.state.glob('cycle-*.json'))
        saved = json.loads(path.read_bytes())
        saved['head_sha'] = saved['units'][0]['head_sha'] = self.git('rev-parse', 'HEAD')
        path.write_text(json.dumps(saved))
        with self.assertRaisesRegex(cycle.CycleError, 'native_selected_plan_mismatch'):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

    def test_native_evidence_follows_failed_candidate_check_into_repair(self):
        counter = self.directory / 'check-count'
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nimport sys\n"
            "assert Path('value.txt').read_text().strip() == 'good'\n"
            "p = Path(sys.argv[1])\nn = int(p.read_text()) + 1 if p.exists() else 1\n"
            "p.write_text(str(n))\nassert n != 2\n")
        self.config['checks'][0]['argv'].append(str(counter))
        binding = self.issue_binding()
        result = self.run_bound(binding, NativeScriptedAdapter(self.config, values=['good\n', 'good\n\n']))
        self.assertEqual(result['status'], 'candidate_ready')
        evidence = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(evidence['attempts'], 2)
        self.assertEqual(counter.read_text(), '4')

    def test_bound_cycle_refuses_preexisting_unbound_history(self):
        binding = self.issue_binding()
        self.run_cycle()
        adapter = NativeScriptedAdapter(self.config)
        with self.assertRaisesRegex(cycle.CycleError, 'unbound_cycle_history_refused'):
            self.run_bound(binding, adapter)
        self.assertEqual(adapter.calls, [])

    def test_authorizer_cannot_modify_candidate_before_dispatch(self):
        binding = self.issue_binding()
        authorize = self.authorizer(binding)
        def mutate(role, packet, unit):
            charge = authorize(role, packet, unit)
            (self.root / 'value.txt').write_text('Unexpected guard mutation\n')
            return charge
        adapter = NativeScriptedAdapter(self.config)
        result = self.run_bound(binding, adapter, mutate)
        self.assertEqual(result['reason'], 'dispatch_authorizer_mutated_candidate')
        self.assertEqual(adapter.calls, [])

    def test_bound_native_evidence_rejects_reviewed_permission_drift(self):
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nimport stat\n"
            "assert Path('value.txt').read_text().strip() == 'good'\n"
            "assert stat.S_IMODE(Path('value.txt').stat().st_mode) == 0o644\n")
        binding = self.issue_binding()
        self.run_bound(binding)
        accepted = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        state = next(self.state.glob('cycle-*.json'))
        saved = state.read_bytes()
        value = self.root / 'value.txt'
        value.chmod(0o600)
        self.assertEqual(self.git('rev-parse', 'HEAD'), accepted['candidate_head'])
        self.assertEqual(self.git('status', '--porcelain'), '')
        check = subprocess.run(self.config['checks'][0]['argv'], cwd=self.root, capture_output=True)
        self.assertNotEqual(check.returncode, 0)
        with self.assertRaisesRegex(cycle.CycleError, 'candidate_changed_since_review'):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(state.read_bytes(), saved)
        value.chmod(0o644)
        check = subprocess.run(self.config['checks'][0]['argv'], cwd=self.root, capture_output=True)
        self.assertEqual(check.returncode, 0)
        restored = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(restored['evidence_sha256'], accepted['evidence_sha256'])

    def test_bound_native_evidence_rejects_reviewed_local_git_config_drift(self):
        self.git('config', 'cycle.fixture', 'accepted')
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nimport subprocess\n"
            "assert Path('value.txt').read_text().strip() == 'good'\n"
            "assert subprocess.check_output(['git', 'config', '--get', 'cycle.fixture'], "
            "text=True).strip() == 'accepted'\n")
        binding = self.issue_binding()
        self.run_bound(binding)
        accepted = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        config_path = self.root / '.git/config'
        saved_config = config_path.read_bytes()
        state = next(self.state.glob('cycle-*.json'))
        saved_state = state.read_bytes()
        self.git('config', 'cycle.fixture', 'changed')
        self.assertEqual(self.git('rev-parse', 'HEAD'), accepted['candidate_head'])
        self.assertEqual(self.git('status', '--porcelain'), '')
        check = subprocess.run(self.config['checks'][0]['argv'], cwd=self.root, capture_output=True)
        self.assertNotEqual(check.returncode, 0)
        with self.assertRaisesRegex(cycle.CycleError, 'candidate_changed_since_review'):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(state.read_bytes(), saved_state)
        config_path.write_bytes(saved_config)
        check = subprocess.run(self.config['checks'][0]['argv'], cwd=self.root, capture_output=True)
        self.assertEqual(check.returncode, 0)
        restored = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(restored['evidence_sha256'], accepted['evidence_sha256'])

    def test_bound_native_evidence_requires_saved_review_acceptance_binding(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        state = next(self.state.glob('cycle-*.json'))
        original = state.read_bytes()
        saved = json.loads(original)
        saved['units'][0].pop('acceptance_binding')
        state.write_text(json.dumps(saved))
        missing = state.read_bytes()
        with self.assertRaisesRegex(cycle.CycleError, 'acceptance_binding_missing'):
            cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(state.read_bytes(), missing)
        state.write_bytes(original)
        self.assertEqual(cycle.candidate_evidence(self.root, self.config_path, self.state, binding)['status'], 'verified')

    def test_bound_native_acceptance_survives_linked_worktree_observation_and_fetch(self):
        binding = self.issue_binding()
        primary = self.root
        candidate = self.directory / 'linked'
        self.git('config', 'extensions.worktreeConfig', 'true')
        self.git('switch', '-c', 'fixture/source')
        self.git('worktree', 'add', str(candidate), 'candidate/phase')
        self.root = candidate
        self.track = candidate / 'conductor/tracks/demo'
        self.run_bound(binding)
        accepted = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)

        def primary_git(*args):
            return subprocess.check_output(['git', '-C', str(primary), *args], stderr=subprocess.PIPE)
        primary_git('switch', '-c', 'fixture/unrelated')
        primary_git('update-index', '--refresh')
        primary_git('config', '--worktree', 'user.name', 'Unrelated primary checkout')
        (primary / 'unrelated.txt').write_text('Different branch; outside this candidate.\n')
        primary_git('add', 'unrelated.txt')
        primary_git('commit', '-qm', 'Unrelated remote observation')
        self.git('fetch', '--no-tags', str(primary),
                 'refs/heads/fixture/unrelated:refs/remotes/observation/primary')
        self.git('status', '--porcelain')
        self.git('update-index', '--refresh')
        self.git('pack-refs', '--all', '--prune')
        observed = cycle.candidate_evidence(self.root, self.config_path, self.state, binding)
        self.assertEqual(observed['evidence_sha256'], accepted['evidence_sha256'])
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])
        self.assertEqual(self.git('rev-parse', 'HEAD'), accepted['candidate_head'])

    def read_status_without_writes(self):
        """Observe independent filesystem evidence around the public status API."""
        def files():
            result = {}
            for directory in (self.root, self.state):
                result[str(directory)] = directory.exists()
                for path in directory.rglob('*'):
                    details = path.lstat()
                    content = (os.readlink(path) if path.is_symlink() else
                               path.read_bytes() if path.is_file() else None)
                    result[str(path)] = (details.st_mode, details.st_mtime_ns, content)
            return result
        before = files()
        try:
            with patch('conductor_cycle_runtime.CodexAdapter.run', side_effect=AssertionError('status dispatched an agent')):
                with patch('conductor_cycle_runtime.run_check', side_effect=AssertionError('status dispatched a check')):
                    return cycle.status_cycle(self.root, self.config_path, self.state)
        finally:
            after = files()
            changed = {path: (before.get(path), after.get(path)) for path in before.keys() | after.keys()
                       if before.get(path) != after.get(path)}
            self.assertEqual(changed, {}, f'status changed these paths: {sorted(changed)}')

    def test_status_not_started_does_not_create_state(self):
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'not_started')
        self.assertFalse(result['candidate_verified'])
        self.assertFalse(self.state.exists())

    def test_status_freshly_verifies_candidate_without_advancing_phase(self):
        accepted = self.run_cycle()
        result = self.read_status_without_writes()
        self.assertTrue(result['candidate_verified'])
        self.assertEqual(result['recorded_status'], 'candidate_ready')
        self.assertIsNone(result['recorded_reason'])
        self.assertEqual({key: result[key] for key in accepted}, accepted)
        self.assertIn('- [ ] Document the capability', (self.track / 'plan.md').read_text())
        for key in ('receiving_verified', 'merge_authorized', 'track_completed', 'remote_state_verified'):
            self.assertFalse(result[key])

    def test_status_requires_consistent_issue_binding_in_ledger_and_locator(self):
        binding = self.issue_binding()
        accepted = self.run_bound(binding)
        state = next(self.state.glob('cycle-*.json'))
        locator = next((self.root / '.git').glob('conductor-cycle-*.json'))
        original_state, original_locator = state.read_bytes(), locator.read_bytes()
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])
        for change in ('missing_ledger_binding', 'changed_ledger_binding', 'null_ledger_binding',
                       'missing_locator_binding', 'changed_locator_binding', 'both_bindings_missing'):
            with self.subTest(change=change):
                ledger, location = json.loads(original_state), json.loads(original_locator)
                if change in {'missing_ledger_binding', 'both_bindings_missing'}:
                    ledger.pop('execution_binding')
                elif change == 'changed_ledger_binding':
                    ledger['execution_binding']['claim_fence'] += 1
                elif change == 'null_ledger_binding':
                    ledger['execution_binding'] = None
                if change in {'missing_locator_binding', 'both_bindings_missing'}:
                    location.pop('execution_binding_sha256')
                elif change == 'changed_locator_binding':
                    location['execution_binding_sha256'] = 'f' * 64
                state.write_text(json.dumps(ledger))
                locator.write_text(json.dumps(location))
                result = self.read_status_without_writes()
                self.assertEqual(result['status'], 'held')
                self.assertEqual(result['reason'], 'execution_binding_mismatch')
                self.assertEqual(result['recorded_status'], 'candidate_ready')
                self.assertFalse(result['candidate_verified'])
                self.assertEqual(result['attempts'], accepted['attempts'])
                self.assertEqual(result['head_sha'], accepted['head_sha'])
        state.write_bytes(original_state)
        locator.write_bytes(original_locator)
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])

    def test_status_rechecks_issue_locator_after_candidate_scan(self):
        binding = self.issue_binding()
        self.run_bound(binding)
        state = next(self.state.glob('cycle-*.json'))
        saved_state = state.read_bytes()
        locator = next((self.root / '.git').glob('conductor-cycle-*.json'))
        location = json.loads(locator.read_bytes())
        location['execution_binding_sha256'] = 'f' * 64
        changed_locator = json.dumps(location).encode()
        operation_changes = cycle._operation_changes

        def concurrent_locator_change(root, before):
            changes = operation_changes(root, before)
            locator.write_bytes(changed_locator)
            return changes

        with patch.object(cycle, '_operation_changes', side_effect=concurrent_locator_change):
            result = cycle.status_cycle(self.root, self.config_path, self.state)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_during_status')
        self.assertEqual(result['recorded_status'], 'candidate_ready')
        self.assertFalse(result['candidate_verified'])
        self.assertEqual(state.read_bytes(), saved_state)
        self.assertEqual(locator.read_bytes(), changed_locator)

    def test_status_accepts_history_after_multiple_reviewed_phases(self):
        first = self.run_cycle()
        last = self.run_cycle()
        result = self.read_status_without_writes()
        self.assertNotEqual(first['unit_id'], last['unit_id'])
        self.assertEqual(result['unit_id'], last['unit_id'])
        self.assertEqual(result['head_sha'], last['head_sha'])
        self.assertTrue(result['candidate_verified'])

    def test_status_preserves_held_diagnostics_and_dirty_plan(self):
        self.config['limits']['max_repair_rounds'] = 0
        self.save_config()
        self.checkpoint()
        held = self.run_cycle(ScriptedAdapter(values=['bad\n']))
        self.assertEqual(held['status'], 'held')
        self.assertIn('[!]', (self.track / 'plan.md').read_text())
        result = self.read_status_without_writes()
        self.assertEqual({key: result[key] for key in held}, held)
        self.assertFalse(result['candidate_verified'])

    def test_status_preserves_interrupted_dispatch_without_reconciling_it(self):
        adapter = ScriptedAdapter()
        def interrupt(*_args):
            raise KeyboardInterrupt()
        adapter.mutate = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.run_cycle(adapter)
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'running')
        self.assertEqual(result['attempts'], 1)
        self.assertEqual(result['repair_rounds'], 0)
        self.assertFalse(result['candidate_verified'])
        self.assertIn('[~]', (self.track / 'plan.md').read_text())

    def test_status_holds_a_changed_head_and_retains_reviewed_identity(self):
        accepted = self.run_cycle()
        (self.root / 'value.txt').write_text('A later unreviewed candidate\n')
        self.checkpoint()
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_head_changed')
        self.assertEqual(result['recorded_status'], 'candidate_ready')
        self.assertEqual(result['head_sha'], accepted['head_sha'])
        self.assertEqual(result['attempts'], accepted['attempts'])
        self.assertFalse(result['candidate_verified'])

    def test_status_holds_a_renamed_candidate_branch(self):
        self.run_cycle()
        self.git('branch', '-m', 'candidate/unreviewed')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'persistent_contract_changed')
        self.assertFalse(result['candidate_verified'])

    def test_status_holds_a_changed_config_without_replenishing_limits(self):
        accepted = self.run_cycle(ScriptedAdapter(values=['bad\n', 'good\n']))
        self.config['limits']['max_repair_rounds'] = 10
        self.save_config()
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'persistent_contract_changed')
        self.assertEqual(result['repair_rounds'], accepted['repair_rounds'])
        self.assertEqual(result['attempts'], accepted['attempts'])
        self.assertFalse(result['candidate_verified'])

    def test_status_holds_dirty_committed_files(self):
        self.run_cycle()
        (self.root / 'value.txt').write_text('Changed after review\n')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'clean_candidate_required')
        self.assertFalse(result['candidate_verified'])

    def test_status_holds_untracked_inputs(self):
        self.run_cycle()
        (self.root / 'unpublished.txt').write_text('Absent from the reviewed commit\n')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'unversioned_candidate_input')
        self.assertFalse(result['candidate_verified'])

    def test_status_holds_ignored_inputs(self):
        self.ignore_cache()
        self.run_cycle()
        (self.root / '.cache').mkdir()
        (self.root / '.cache/helper').write_text('Absent from the reviewed commit\n')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'unversioned_candidate_input')
        self.assertFalse(result['candidate_verified'])

    def test_status_does_not_trust_a_forged_index_stat_cache(self):
        self.run_cycle()
        (self.root / 'value.txt').write_text('evil\n')
        self.forge_index_stat_cache('value.txt')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_bytes_differ_from_commit')
        self.assertFalse(result['candidate_verified'])

    def test_status_validates_pinned_submodule_despite_ignore_setting(self):
        module = self.add_submodule()
        self.run_cycle()
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])
        self.git('config', 'submodule.deps/module.ignore', 'all')
        (module / 'pinned.txt').write_text('Changed after review\n')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'clean_candidate_required')
        self.assertFalse(result['candidate_verified'])

    def test_status_refuses_readiness_while_writer_lock_exists(self):
        self.run_cycle()
        lock = self.root / '.git/conductor-cycle.lock'
        lock.mkdir()
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'conductor_writer_lock_held')
        self.assertFalse(result['candidate_verified'])
        self.assertTrue(lock.is_dir())

    def test_status_requires_the_existing_git_state_location_binding(self):
        self.run_cycle()
        binding = next((self.root / '.git').glob('conductor-cycle-*.json'))
        binding.unlink()
        with self.assertRaisesRegex(ValueError, 'unbound_state_file'):
            self.read_status_without_writes()

    def test_status_rejects_malformed_history_before_emitting_a_receipt(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        original = json.loads(state.read_text())
        for field, invalid in (('attempts', True), ('repair_rounds', -1), ('head_sha', 'f' * 40),
                               ('status', {}), ('base_sha', 'not-a-commit')):
            with self.subTest(field=field):
                changed = copy.deepcopy(original)
                changed['units'][-1][field] = invalid
                state.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, 'invalid_persistent_state'):
                    self.read_status_without_writes()

    def test_status_refuses_evidence_for_a_different_or_unpassed_candidate(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        original = json.loads(state.read_text())
        mutations = (
            lambda unit: unit['review'].update(head_sha='f' * 40),
            lambda unit: unit['review'].update(base_sha='f' * 40),
            lambda unit: unit['review'].update(status='changes_required'),
            lambda unit: unit.update(review=None),
            lambda unit: unit.update(checks=[]),
            lambda unit: unit['checks'][0].update(head_sha='f' * 40),
            lambda unit: unit['checks'][0].update(status='failed'),
            lambda unit: unit['checks'][0].update(stage='working-tree'),
            lambda unit: unit['checks'][0].update(returncode=False),
            lambda unit: unit['checks'][0].update(timed_out=True),
        )
        for number, mutate in enumerate(mutations):
            with self.subTest(mutation=number):
                changed = copy.deepcopy(original)
                mutate(changed['units'][-1])
                state.write_text(json.dumps(changed))
                result = self.read_status_without_writes()
                self.assertEqual(result['status'], 'held')
                self.assertEqual(result['reason'], 'invalid_candidate_readiness')
                self.assertFalse(result['candidate_verified'])

    def test_status_refuses_foreign_contract_or_stale_protected_context(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        original = json.loads(state.read_text())
        for field, invalid, reason in (
                ('repository', 'fixture/foreign', 'persistent_contract_changed'),
                ('track_id', 'foreign', 'persistent_contract_changed'),
                ('package_id', 'WP-OTHER', 'persistent_contract_changed'),
                ('contract_digest', 'f' * 64, 'persistent_context_changed')):
            with self.subTest(field=field):
                changed = copy.deepcopy(original)
                changed[field] = invalid
                state.write_text(json.dumps(changed))
                result = self.read_status_without_writes()
                self.assertEqual(result['status'], 'held')
                self.assertEqual(result['reason'], reason)
                self.assertFalse(result['candidate_verified'])

    def test_status_detects_source_change_during_inspection(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        saved = state.read_bytes()
        original = cycle._clean_execution_source
        def concurrent_edit(root):
            original(root)
            (root / 'value.txt').write_text('Concurrent writer changed the candidate\n')
        with patch.object(cycle, '_clean_execution_source', side_effect=concurrent_edit):
            result = cycle.status_cycle(self.root, self.config_path, self.state)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_during_status')
        self.assertFalse(result['candidate_verified'])
        self.assertEqual(state.read_bytes(), saved)
        self.assertIn('Concurrent writer', (self.root / 'value.txt').read_text())

    def test_status_detects_state_change_during_inspection(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        original = cycle.plan_cycle
        changed = json.loads(state.read_text())
        changed['units'][-1].update(status='held', reason='concurrent_observer')
        def concurrent_state(root, config_path):
            result = original(root, config_path)
            state.write_text(json.dumps(changed))
            return result
        with patch.object(cycle, 'plan_cycle', side_effect=concurrent_state):
            result = cycle.status_cycle(self.root, self.config_path, self.state)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_during_status')
        self.assertFalse(result['candidate_verified'])
        self.assertEqual(json.loads(state.read_text()), changed)

    def test_status_cli_returns_nonzero_for_stale_readiness(self):
        self.run_cycle()
        (self.root / 'value.txt').write_text('Unreviewed change\n')
        result = subprocess.run([sys.executable, '-B', cycle.__file__, 'status', '--root', str(self.root),
                                 '--config', self.config_path, '--state-dir', str(self.state)],
                                check=False, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stderr, '')
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['status'], 'held')
        self.assertEqual(receipt['recorded_status'], 'candidate_ready')
        self.assertFalse(receipt['candidate_verified'])

    def test_status_binds_permissions_observed_by_the_successful_review(self):
        (self.root / 'check.py').write_text(
            "from pathlib import Path\nimport stat\n"
            "assert Path('value.txt').read_text().strip() == 'good'\n"
            "assert stat.S_IMODE(Path('value.txt').stat().st_mode) == 0o644\n")
        self.checkpoint()
        self.run_cycle()
        (self.root / 'value.txt').chmod(0o600)
        self.assertEqual(self.git('status', '--porcelain'), '')
        check = subprocess.run([sys.executable, '-B', 'check.py'], cwd=self.root, capture_output=True)
        self.assertNotEqual(check.returncode, 0)
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_since_review')
        self.assertFalse(result['candidate_verified'])
        adapter = ScriptedAdapter()
        with self.assertRaisesRegex(ValueError, 'candidate_changed_since_review'):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])

    def test_status_binds_git_configuration_observed_at_review(self):
        self.run_cycle()
        self.git('config', 'core.hooksPath', str(self.directory / 'later-hooks'))
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_since_review')
        self.assertFalse(result['candidate_verified'])

    def test_status_binds_local_hooks_observed_at_review(self):
        self.run_cycle()
        hook = self.root / '.git/hooks/pre-push'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o755)
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_since_review')
        self.assertFalse(result['candidate_verified'])

    def test_status_binds_local_attributes_and_exclusions_observed_at_review(self):
        self.run_cycle()
        exclude = self.root / '.git/info/exclude'
        exclude.write_text(exclude.read_text() + '\nnew-hidden-input\n')
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'candidate_changed_since_review')
        self.assertFalse(result['candidate_verified'])

    def test_legacy_ready_state_cannot_be_requalified_by_reading_or_replaying(self):
        self.run_cycle()
        state = next(self.state.glob('cycle-*.json'))
        saved = json.loads(state.read_text())
        saved['units'][-1].pop('acceptance_binding')
        state.write_text(json.dumps(saved))
        result = self.read_status_without_writes()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'acceptance_binding_missing')
        self.assertEqual(result['recorded_status'], 'candidate_ready')
        self.assertFalse(result['candidate_verified'])
        adapter = ScriptedAdapter()
        with self.assertRaisesRegex(ValueError, 'acceptance_binding_missing'):
            self.run_cycle(adapter)
        self.assertEqual(adapter.calls, [])
        self.assertEqual(json.loads(state.read_text()), saved)

    def test_normal_git_observation_and_remote_bookkeeping_preserve_readiness(self):
        self.run_cycle()
        self.git('status', '--porcelain')
        self.git('update-index', '--refresh')
        self.git('update-ref', 'refs/remotes/origin/observed', self.base)
        self.git('pack-refs', '--all', '--prune')
        (self.root / '.git/FETCH_HEAD').write_text(self.base + '\t\tread-only observation\n')
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])
        # A fresh unit can still use the same retained budget and state after
        # harmless Git observations; no migration or reset is performed.
        self.assertEqual(self.run_cycle()['status'], 'candidate_ready')

    def test_status_acceptance_binding_supports_linked_worktrees(self):
        primary = self.root
        candidate = self.directory / 'linked'
        self.git('config', 'extensions.worktreeConfig', 'true')
        self.git('switch', '-c', 'fixture/source')
        self.git('worktree', 'add', str(candidate), 'candidate/phase')
        self.root = candidate
        self.track = candidate / 'conductor/tracks/demo'
        self.run_cycle()
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])
        subprocess.check_output(['git', '-C', str(primary), 'switch', '-c', 'fixture/unrelated'],
                                stderr=subprocess.PIPE)
        subprocess.check_output(['git', '-C', str(primary), 'update-index', '--refresh'],
                                stderr=subprocess.PIPE)
        subprocess.check_output(['git', '-C', str(primary), 'config', '--worktree', 'user.name', 'Primary checkout only'],
                                stderr=subprocess.PIPE)
        self.assertTrue(self.read_status_without_writes()['candidate_verified'])


if __name__ == '__main__':
    unittest.main()
