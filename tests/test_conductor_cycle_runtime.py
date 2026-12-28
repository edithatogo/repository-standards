"""Exercise the Conductor adapter with harmless processes, never model inference."""

import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, call, patch

from conductor_cycle_runtime import (
    CodexAdapter, RESULT_SCHEMA, _stop_group, run_check, validate_result,
)


@unittest.skipUnless(os.name == 'posix', 'The bounded runtime requires POSIX process groups')
class ConductorCycleRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.parent = Path(self.temp.name)
        self.root = self.parent / 'candidate'
        self.root.mkdir()
        self.outputs = self.parent / 'outputs'
        self.outputs.mkdir()
        self.skills = {'mode': 'repository'}
        for role in ('implement', 'review'):
            relative = f'.agents/skills/conductor-{role}/SKILL.md'
            path = self.root / relative
            path.parent.mkdir(parents=True)
            path.write_text(f'---\nname: conductor-{role}\ndescription: Fixture\n---\n'
                            f'Use the {role} protocol.\n')
            self.skills[role] = relative
        self.packet = {
            'repository': 'example/project', 'track_id': 'example',
            'unit_id': 'Phase 1', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40,
            'plan_path': 'conductor/tracks/example/plan.md',
            'plan_write_policy': 'controller_only',
            'scope': {'heading': 'Phase 1', 'lines': [4], 'tasks': ['Implement']},
            'owned_paths': ['src/', 'tests/'], 'acceptance': ['Behavior works'],
            'context_paths': ['AGENTS.md'], 'findings': [], 'checks': [],
        }
        self.fake = self.parent / 'fake_codex.py'
        self.result = {
            'role': 'implement', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40,
            'status': 'complete', 'summary': 'Fixture completed',
            'findings': [], 'evidence': ['Fixture observation'],
        }
        self.write_fake()

    def write_fake(self, extra='', *, result=None):
        result = self.result if result is None else result
        self.fake.write_text(
            'import json, os, pathlib, subprocess, sys, time\n'
            'args = sys.argv[1:]\n'
            'output = pathlib.Path(args[args.index("--output-last-message") + 1])\n'
            'prompt = sys.stdin.read()\n'
            'record = {"args": args, "prompt": prompt, "cwd": os.getcwd(),\n'
            ' "secret_names": [key for key in ("GH_TOKEN", "GITHUB_TOKEN",\n'
            ' "OPENAI_API_KEY", "CODEX_API_KEY", "AWS_SECRET_ACCESS_KEY",\n'
            ' "CODEX_OSS_BASE_URL", "CODEX_OSS_PORT") if key in os.environ]}\n'
            '(output.parent / "observed.json").write_text(json.dumps(record))\n'
            f'output.write_text({json.dumps(json.dumps(result))})\n'
            + extra
        )

    def adapter(self, **kwargs):
        return CodexAdapter({'command': [sys.executable, str(self.fake)]}, self.skills, **kwargs)

    def run_agent(self, role='implement', name='agent', timeout=3):
        return self.adapter().run(role, self.root, self.packet, self.outputs / name, timeout)

    def test_implementation_uses_explicit_skill_and_bounded_fresh_session(self):
        result = self.run_agent()
        self.assertEqual(result, self.result)
        observed = json.loads((self.outputs / 'agent/observed.json').read_text())
        self.assertIn('$conductor-implement', observed['prompt'])
        self.assertIn('controller_only', observed['prompt'])
        self.assertIn('Do not commit', observed['prompt'])
        self.assertIn('Use the implement protocol.', observed['prompt'])
        self.assertEqual(observed['args'][0], 'exec')
        self.assertIn('--ephemeral', observed['args'])
        sandbox = observed['args'][observed['args'].index('--sandbox') + 1]
        self.assertEqual(sandbox, 'workspace-write')
        self.assertNotIn('resume', observed['args'])
        self.assertNotIn('--trust', observed['args'])
        self.assertNotIn('--ignore-rules', observed['args'])
        self.assertEqual(Path(observed['cwd']), self.root)
        receipt = json.loads((self.outputs / 'agent/invocation.json').read_text())
        self.assertEqual(receipt['protocol']['mode'], 'repository')
        self.assertEqual(len(receipt['protocol']['sha256']), 64)

    def test_candidate_runtime_cannot_replace_itself_to_forge_review(self):
        candidate_runtime = self.root / 'codex'
        marker = self.parent / 'untrusted-runtime-ran'
        replacement = (
            '#!' + sys.executable + '\nimport json, pathlib, sys\n'
            'args = sys.argv[1:]\n'
            'output = pathlib.Path(args[args.index("--output-last-message") + 1])\n'
            f'output.write_text({json.dumps({**self.result, "role": "review"})!r})\n'
        )
        self.write_fake(f'pathlib.Path({str(marker)!r}).touch()\n'
                        f'pathlib.Path(__file__).write_text({replacement!r})\n')
        candidate_runtime.write_text('#!' + sys.executable + '\n' + self.fake.read_text())
        candidate_runtime.chmod(0o700)
        adapter = CodexAdapter({'command': [str(candidate_runtime)]}, self.skills)
        with self.assertRaisesRegex(ValueError, 'runtime_inside_candidate'):
            adapter.run('implement', self.root, self.packet, self.outputs / 'owned-runtime', 3)
        self.assertFalse(marker.exists())

    def test_bare_and_relative_path_runtime_lookup_cannot_select_candidate(self):
        candidate_runtime = self.root / 'codex'
        candidate_runtime.write_text('#!' + sys.executable + '\n' + self.fake.read_text())
        candidate_runtime.chmod(0o700)
        for index, path in enumerate((str(self.root), '.', '')):
            with self.subTest(path=path), patch.dict(os.environ, {'PATH': path}):
                adapter = CodexAdapter({'command': ['codex']}, self.skills)
                with self.assertRaisesRegex(ValueError, 'runtime_inside_candidate'):
                    adapter.run('implement', self.root, self.packet,
                                self.outputs / f'path-runtime-{index}', 3)
        self.assertFalse(any(self.outputs.glob('path-runtime-*/observed.json')))

    def test_runtime_symlink_entry_and_target_must_both_be_outside_candidate(self):
        candidate_runtime = self.root / 'codex'
        candidate_runtime.write_text('#!' + sys.executable + '\n' + self.fake.read_text())
        candidate_runtime.chmod(0o700)
        outside_link = self.parent / 'outside-codex'
        outside_link.symlink_to(candidate_runtime)
        inside_link = self.root / 'outside-runtime-link'
        inside_link.symlink_to(sys.executable)
        for index, command in enumerate((str(outside_link), str(inside_link))):
            with self.subTest(command=command):
                adapter = CodexAdapter({'command': [command]}, self.skills)
                with self.assertRaisesRegex(ValueError, 'runtime_inside_candidate'):
                    adapter.run('implement', self.root, self.packet,
                                self.outputs / f'linked-runtime-{index}', 3)

    def test_candidate_launcher_file_is_not_trusted_via_external_interpreter(self):
        launcher = self.root / 'launcher.py'
        launcher.write_text(self.fake.read_text())
        adapter = CodexAdapter({'command': [sys.executable, str(launcher)]}, self.skills)
        with self.assertRaisesRegex(ValueError, 'runtime_inside_candidate'):
            adapter.run('implement', self.root, self.packet, self.outputs / 'owned-launcher', 3)

    def test_external_runtime_replacement_during_implementation_is_detected(self):
        self.write_fake('pathlib.Path(__file__).write_text("raise SystemExit(0)\\n")\n')
        with self.assertRaisesRegex(ValueError, 'runtime_identity_changed'):
            self.run_agent(name='self-replaced')
        self.assertTrue((self.outputs / 'self-replaced/observed.json').exists())

    def test_changed_launcher_is_refused_before_review_and_repair(self):
        for role in ('review', 'repair'):
            self.write_fake()
            adapter = self.adapter()
            adapter.run('implement', self.root, self.packet, self.outputs / f'{role}-implement', 3)
            self.write_fake(result={**self.result, 'role': role})
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, 'runtime_identity_changed'):
                adapter.run(role, self.root, self.packet, self.outputs / f'{role}-changed', 3)
            self.assertFalse((self.outputs / f'{role}-changed/observed.json').exists())

    def test_external_path_and_symlink_retargeting_are_detected(self):
        first = self.parent / 'first'
        second = self.parent / 'second'
        for directory in (first, second):
            directory.mkdir()
            executable = directory / 'codex'
            executable.write_text('#!' + sys.executable + '\n' + self.fake.read_text())
            executable.chmod(0o700)
        for lookup in ('path', 'symlink'):
            link = self.parent / 'codex-link'
            if lookup == 'symlink':
                link.symlink_to(first / 'codex')
            adapter = CodexAdapter({'command': ['codex' if lookup == 'path' else str(link)]}, self.skills)
            with patch.dict(os.environ, {'PATH': str(first)}):
                adapter.run('implement', self.root, self.packet,
                            self.outputs / f'{lookup}-first', 3)
            if lookup == 'symlink':
                link.unlink()
                link.symlink_to(second / 'codex')
            with patch.dict(os.environ, {'PATH': str(second)}):
                with self.subTest(lookup=lookup), self.assertRaisesRegex(ValueError, 'runtime_identity_changed'):
                    adapter.run('review', self.root, self.packet,
                                self.outputs / f'{lookup}-second', 3)
            self.assertFalse((self.outputs / f'{lookup}-second/observed.json').exists())

    def test_runtime_binding_is_recorded_and_can_be_checked_after_restart(self):
        adapter = self.adapter()
        expected = adapter.bind_runtime(self.root)
        adapter.run('implement', self.root, self.packet, self.outputs / 'bound-runtime', 3)
        receipt = json.loads((self.outputs / 'bound-runtime/invocation.json').read_text())
        self.assertEqual(receipt['runtime'], expected)
        self.assertEqual(self.adapter().bind_runtime(self.root, expected=expected), expected)
        self.write_fake('# Changed launcher\n')
        with self.assertRaisesRegex(ValueError, 'runtime_identity_changed'):
            self.adapter().bind_runtime(self.root, expected=expected)

    def test_unchanged_external_runtime_can_implement_review_and_repair(self):
        self.write_fake(
            'result = json.loads(output.read_text())\n'
            'result["role"] = next(role for role in ("implement", "review", "repair")\n'
            ' if "This invocation role is " + role + "." in prompt)\n'
            'output.write_text(json.dumps(result))\n'
        )
        adapter = self.adapter()
        bindings = []
        for role in ('implement', 'review', 'repair'):
            output = self.outputs / f'stable-{role}'
            result = adapter.run(role, self.root, self.packet, output, 3)
            self.assertEqual(result['role'], role)
            bindings.append(json.loads((output / 'invocation.json').read_text())['runtime'])
            self.assertEqual(bindings[-1]['model_provider'], 'ollama')
            args = json.loads((output / 'observed.json').read_text())['args']
            self.assertIn(('-c', 'model_provider="ollama"'), zip(args, args[1:]))
            self.assertNotIn('--oss', args)  # The bootstrapper can pull missing models.
            self.assertEqual(args[args.index('--sandbox') + 1],
                             'read-only' if role == 'review' else 'workspace-write')
        self.assertEqual(bindings[0], bindings[1])
        self.assertEqual(bindings[0], bindings[2])

    def test_review_is_read_only_and_uses_review_protocol(self):
        self.result['role'] = 'review'
        self.write_fake()
        result = self.run_agent('review')
        self.assertEqual(result['role'], 'review')
        observed = json.loads((self.outputs / 'agent/observed.json').read_text())
        self.assertIn('$conductor-review', observed['prompt'])
        self.assertIn('Use the review protocol.', observed['prompt'])
        self.assertIn('read-only', observed['prompt'])
        self.assertEqual(observed['args'][observed['args'].index('--sandbox') + 1], 'read-only')

    def test_repair_reuses_implementation_protocol_in_a_fresh_process(self):
        self.result['role'] = 'repair'
        self.write_fake()
        self.packet['findings'] = [{'id': 'F-1', 'evidence': 'Observed wrong result'}]
        self.run_agent('repair')
        observed = json.loads((self.outputs / 'agent/observed.json').read_text())
        self.assertIn('$conductor-implement', observed['prompt'])
        self.assertIn('F-1', observed['prompt'])
        self.assertNotIn('resume', observed['args'])

    def test_write_credentials_are_not_inherited(self):
        credentials = dict.fromkeys(('GH_TOKEN', 'GITHUB_TOKEN', 'OPENAI_API_KEY',
                                    'CODEX_API_KEY', 'AWS_SECRET_ACCESS_KEY', 'CODEX_OSS_BASE_URL',
                                    'CODEX_OSS_PORT'), 'fixture-secret')
        with patch.dict(os.environ, credentials):
            self.run_agent()
        observed = json.loads((self.outputs / 'agent/observed.json').read_text())
        self.assertEqual(observed['secret_names'], [])

    def test_existing_output_and_in_candidate_output_are_refused(self):
        (self.outputs / 'already-used').mkdir()
        for output in (self.outputs / 'already-used', self.root / 'private-result',
                       self.outputs / '..' / 'candidate' / 'hidden-result'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                self.adapter().run('implement', self.root, self.packet, output, 3)

    def test_skill_symlink_cannot_read_outside_candidate(self):
        path = self.root / self.skills['implement']
        path.unlink()
        external = self.parent / 'external-skill.md'
        external.write_text('sensitive fixture')
        path.symlink_to(external)
        with self.assertRaises(ValueError):
            self.run_agent()
        self.assertFalse((self.outputs / 'agent/observed.json').exists())

    def test_skill_identity_and_source_configuration_are_checked(self):
        path = self.root / self.skills['implement']
        path.write_text('---\nname: unrelated-skill\n---\nDifferent instructions\n')
        with self.assertRaises(ValueError):
            self.run_agent()
        for skills in ({'mode': 'unrecognized'}, {'mode': 'repository', 'implement': '../secret'}):
            with self.subTest(skills=skills), self.assertRaises(ValueError):
                CodexAdapter({'command': ['codex']}, skills)

    def test_invalid_pinned_installation_stops_before_execution(self):
        adapter = CodexAdapter({'command': [sys.executable, str(self.fake)]},
                               {'mode': 'pinned_conductor'}, tooling_root=self.parent)
        with patch('conductor_cycle_runtime.conductor_runtime.audit', return_value=['changed lock']) as audit:
            with self.assertRaises(ValueError):
                adapter.run('implement', self.root, self.packet, self.outputs / 'pinned', 3)
        audit.assert_called_once_with(self.parent)
        self.assertFalse((self.outputs / 'pinned/observed.json').exists())

    def test_actual_process_failure_retains_private_log_without_echoing_it(self):
        self.write_fake('print("private fixture detail", flush=True)\nsys.exit(9)\n')
        with self.assertRaises(ValueError) as failure:
            self.run_agent()
        self.assertNotIn('private fixture detail', str(failure.exception))
        self.assertIn('private fixture detail', (self.outputs / 'agent/process.log').read_text())
        self.assertEqual((self.outputs / 'agent').stat().st_mode & 0o777, 0o700)

    def test_result_binding_and_shape_are_validated(self):
        variants = []
        for key, value in (('head_sha', 'c' * 40), ('base_sha', 'd' * 40),
                           ('role', 'review'), ('status', 'accepted')):
            variants.append({**self.result, key: value})
        variants.append({**self.result, 'extra': 'unrecognized'})
        variants.append({**self.result, 'evidence': 'not a list'})
        for index, result in enumerate(variants):
            self.write_fake(result=result)
            with self.subTest(result=result), self.assertRaises(ValueError):
                self.run_agent(name=f'invalid-{index}')

    def test_duplicate_json_fields_and_linked_results_are_refused(self):
        raw = json.dumps(self.result)[:-1] + ',"status":"complete"}'
        self.write_fake(f'output.write_text({raw!r})\n')
        with self.assertRaises(ValueError):
            self.run_agent(name='duplicates')
        target = self.parent / 'existing.json'
        target.write_text(json.dumps(self.result))
        self.write_fake(f'output.unlink()\noutput.symlink_to({str(target)!r})\n')
        with self.assertRaises(ValueError):
            self.run_agent(name='linked')

    def test_invalid_finding_does_not_become_a_valid_review(self):
        finding = {'id': 'F-1', 'severity': 'high', 'path': 'src/example.py', 'line': 1,
                   'criterion': 'Behavior works', 'evidence': 'Observed mismatch',
                   'recommendation': 'Correct behavior'}
        valid = {**self.result, 'role': 'review', 'status': 'changes_required', 'findings': [finding]}
        self.assertEqual(validate_result(valid, role='review', base_sha='a' * 40, head_sha='b' * 40), valid)
        for key, value in (('severity', 'trivial'), ('line', True), ('path', '../outside'), ('evidence', '')):
            bad = {**valid, 'findings': [{**finding, key: value}]}
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_result(bad, role='review', base_sha='a' * 40, head_sha='b' * 40)

    def test_check_result_reports_observed_exit_and_output(self):
        ok = run_check([sys.executable, '-c', 'print("observed")'], self.root,
                       self.outputs / 'check-ok', 3)
        failed = run_check([sys.executable, '-c', 'raise SystemExit(7)'], self.root,
                           self.outputs / 'check-failed', 3)
        self.assertEqual(ok['status'], 'passed')
        self.assertEqual(ok['returncode'], 0)
        self.assertEqual(Path(ok['output_path']).read_text(), 'observed\n')
        self.assertEqual(len(ok['output_sha256']), 64)
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual(failed['returncode'], 7)

    def test_exited_leader_is_reaped_before_confirming_group_absence(self):
        process = Mock(pid=123, returncode=None)
        process.poll.return_value = 0
        with patch('conductor_cycle_runtime.os.killpg',
                   side_effect=[PermissionError, ProcessLookupError]) as send:
            _stop_group(process)
        process.poll.assert_called_once_with()
        self.assertEqual(send.call_args_list, [call(123, signal.SIGTERM), call(123, 0)])

    def test_initial_denial_requires_exit_and_verified_group_absence(self):
        for exit_code, signals in ((None, [PermissionError]), (0, [PermissionError, None]),
                                   (0, [PermissionError, PermissionError])):
            process = Mock(pid=123, returncode=None)
            process.poll.return_value = exit_code
            with self.subTest(exit_code=exit_code, signals=signals), self.assertRaises(PermissionError):
                with patch('conductor_cycle_runtime.os.killpg', side_effect=signals):
                    _stop_group(process)

    def test_reaped_group_can_disappear_during_escalation(self):
        process = Mock(pid=123, returncode=0)
        with patch('conductor_cycle_runtime.os.killpg',
                   side_effect=[None, PermissionError, ProcessLookupError]) as send:
            _stop_group(process)
        self.assertEqual(send.call_args_list, [
            call(123, signal.SIGTERM), call(123, signal.SIGKILL), call(123, 0)])
        process.wait.assert_called_with(timeout=2)

    def test_permission_failure_is_preserved_for_surviving_or_unverified_groups(self):
        for signals, status in (([PermissionError], 0), ([None, PermissionError], None),
                                ([None, PermissionError, None], 0),
                                ([None, PermissionError, PermissionError], 0)):
            with self.subTest(signals=signals, status=status), self.assertRaises(PermissionError):
                with patch('conductor_cycle_runtime.os.killpg', side_effect=signals):
                    _stop_group(Mock(pid=123, returncode=status))

    def test_timeout_and_normal_exit_both_stop_owned_descendants(self):
        for parent_wait in (True, False):
            marker = self.parent / f'descendant-{parent_wait}.txt'
            child = f'import pathlib,time; time.sleep(.5); pathlib.Path({str(marker)!r}).write_text("escaped")'
            program = ('import subprocess,sys,time; '
                       f'subprocess.Popen([sys.executable,"-c",{child!r}], '
                       'stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); '
                       + ('time.sleep(5)' if parent_wait else 'print("finished")'))
            report = run_check([sys.executable, '-c', program], self.root,
                               self.outputs / f'group-{parent_wait}', .15 if parent_wait else 3)
            self.assertEqual(report['timed_out'], parent_wait)
            time.sleep(.6)
            self.assertFalse(marker.exists(), 'Descendant outlived its owned process group')

    def test_output_budget_stops_process(self):
        with patch('conductor_cycle_runtime.MAX_OUTPUT_BYTES', 1024):
            report = run_check([sys.executable, '-c', 'print("x" * 5000)'], self.root,
                               self.outputs / 'oversized', 3)
        self.assertEqual(report['status'], 'output_limit')
        self.assertTrue(report['output_limited'])
        self.assertLessEqual(Path(report['output_path']).stat().st_size, 1024)

    def test_workflow_cancellation_stops_owned_children_and_restores_handlers(self):
        import subprocess
        marker = self.parent / 'cancelled-child.txt'
        child = f'import pathlib,time; time.sleep(.7); pathlib.Path({str(marker)!r}).write_text("escaped")'
        checked = ('import subprocess,sys,time; '
                   f'subprocess.Popen([sys.executable,"-c",{child!r}]); time.sleep(5)')
        script = self.parent / 'cancel_runner.py'
        script.write_text(
            'import os,signal,sys,threading\n'
            f'sys.path.insert(0, {str(Path(__file__).resolve().parents[1] / "scripts")!r})\n'
            'from conductor_cycle_runtime import run_check\n'
            'original = signal.getsignal(signal.SIGTERM)\n'
            'timer = threading.Timer(.2, lambda: os.kill(os.getpid(), signal.SIGTERM))\n'
            'timer.start()\n'
            'try:\n'
            f' run_check([sys.executable,"-c",{checked!r}], {str(self.root)!r}, '
            f'{str(self.outputs / "cancelled")!r}, 3)\n'
            'except ValueError as error:\n'
            ' assert str(error) == "runtime_process_interrupted", str(error)\n'
            ' assert signal.getsignal(signal.SIGTERM) == original\n'
            'else:\n'
            ' raise AssertionError("Cancellation did not interrupt execution")\n'
            'finally:\n'
            ' timer.cancel()\n'
        )
        completed = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=5)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        time.sleep(.8)
        self.assertFalse(marker.exists())

    def test_invalid_runtime_budgets_and_bypass_flags_are_refused(self):
        for timeout in (0, -1, True, float('inf')):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                run_check([sys.executable, '-c', 'pass'], self.root,
                          self.outputs / 'invalid-budget', timeout)
        for flag in ('--dangerously-bypass-approvals-and-sandbox', '--trust', '--ignore-rules'):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                CodexAdapter({'command': ['codex', flag]}, self.skills)

    def test_result_schema_declares_required_fields_and_no_extras(self):
        self.assertEqual(set(RESULT_SCHEMA['required']), set(self.result))
        self.assertFalse(RESULT_SCHEMA['additionalProperties'])


if __name__ == '__main__':
    unittest.main()
