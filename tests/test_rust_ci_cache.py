"""Rust cache identity, read-only PR execution and isolated coverage upload."""

import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/rust-ci.yml'
CACHE_SHA = '55cc8345863c7cc4c66a329aec7e433d2d1c52a9'
TRUSTED_PUSH = (
    "github.event_name == 'push' && "
    "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
)


def workflow():
    return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)


def step(identifier, job='test'):
    return next(item for item in workflow()['jobs'][job]['steps']
                if item.get('id') == identifier)


def outputs(path):
    return dict(line.split('=', 1) for line in path.read_text().splitlines())


class RustCiCacheTests(unittest.TestCase):
    def test_distinct_projects_in_one_caller_do_not_cancel_each_other(self):
        concurrency = workflow()['concurrency']
        context = {'github.workflow': 'Consumer checks',
                   'github.ref': 'refs/pull/42/merge'}

        def group(artifact):
            values = {**context, 'inputs.coverage-artifact-name': artifact}
            return re.sub(r'\$\{\{\s*([\w.-]+)\s*\}\}',
                          lambda match: values[match[1]],
                          concurrency['group']).casefold()

        self.assertNotEqual(group('library-coverage'), group('cli-coverage'))
        self.assertEqual(group('library-coverage'), group('library-coverage'))
        self.assertEqual(concurrency['cancel-in-progress'],
                         "${{ github.event_name == 'pull_request' }}")

    def run_shell(self, programme, directory, **extra):
        return subprocess.run(
            ['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', programme],
            cwd=directory, env={'PATH': os.defpath, **extra},
            text=True, capture_output=True, timeout=10)

    def fixture(self, directory):
        root = Path(directory)
        workspace = root / 'workspace'
        workspace.mkdir()
        runner = root / 'runner'
        runner.mkdir()
        binaries = root / 'bin'
        binaries.mkdir()
        for binary, variable in [('rustc', 'RUSTC_VERSION'), ('cargo', 'CARGO_VERSION')]:
            executable = binaries / binary
            executable.write_text(
                '#!/bin/sh\n'
                'test "${FAIL_COMPILER:-false}" != true || exit 17\n'
                f'printf "%s\\n" "${variable}"\n')
            executable.chmod(0o755)
        subprocess.run(['git', 'init', '--quiet', str(workspace)], check=True)
        self.project(workspace)
        return workspace, {
            'PATH': str(binaries) + os.pathsep + os.defpath,
            'GITHUB_WORKSPACE': str(workspace), 'RUNNER_TEMP': str(runner),
            'GITHUB_OUTPUT': str(root / 'output'), 'GITHUB_ENV': str(root / 'environment'),
            'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64',
            'CI_CONFIG_HASH': 'c' * 64, 'CI_TOOL_VERSION': '0.8.7',
            'CARGO_INCREMENTAL': '0', 'ImageOS': 'ubuntu24', 'ImageVersion': 'test-image',
            'RUSTC_VERSION': 'rustc 1.100.1\ncommit-hash: compiler-a\nhost: x86_64-unknown-linux-gnu',
            'CARGO_VERSION': 'cargo 1.100.1',
        }

    def project(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'Cargo.lock').write_text('version = 4\n')
        (directory / 'Cargo.toml').write_text('[workspace]\nmembers = []\n')
        subprocess.run(['git', 'add', '--', 'Cargo.lock', 'Cargo.toml'],
                       cwd=directory, check=True)

    def identity(self, workspace, environment):
        for name in ['GITHUB_OUTPUT', 'GITHUB_ENV']:
            Path(environment[name]).unlink(missing_ok=True)
        result = self.run_shell(step('cache-identity')['run'], workspace, **environment)
        return result, outputs(Path(environment['GITHUB_OUTPUT'])) if result.returncode == 0 else {}

    def test_pr_execution_is_token_enforced_read_only_and_trusted_steps_are_shared(self):
        document = workflow()
        self.assertEqual(document['permissions'], {'contents': 'read'})
        build, trusted = (document['jobs'][name] for name in ['test', 'trusted-test'])
        self.assertEqual(build['if'], '${{ !(' + TRUSTED_PUSH + ') }}')
        self.assertEqual(trusted['if'], '${{ ' + TRUSTED_PUSH + ' }}')
        self.assertEqual(build['cache-mode'], 'read')
        # A trusted push uses the provider default, so an explicit caller cap remains effective.
        self.assertNotIn('cache-mode', trusted)
        self.assertFalse(any(item.get('uses', '').startswith('actions/cache/save@')
                             for item in build['steps']))
        trusted_checks = [item for item in trusted['steps']
                          if not item.get('uses', '').startswith('actions/cache/save@')]
        self.assertEqual(len(build['steps']), len(trusted_checks))
        for read_step, trusted_step in zip(build['steps'], trusted_checks):
            self.assertIs(read_step, trusted_step)
        self.assertIs(build['env'], trusted['env'])
        self.assertIs(build['defaults'], trusted['defaults'])
        for job in (build, trusted):
            self.assertEqual(job['permissions'], {'contents': 'read'})
            self.assertNotIn('secrets', job)
            self.assertNotIn('continue-on-error', job)
            self.assertEqual(job['defaults']['run']['working-directory'],
                             '${{ inputs.working-directory }}')
        self.assertEqual(document['on']['workflow_call']['inputs']['working-directory']['default'], '.')
        self.assertEqual(build['env']['CI_TOOL_VERSION'], '0.8.7')

    def test_cache_saves_require_successful_default_branch_push_and_exact_layout(self):
        for restore_id, save_id, prefix, result_name in [
            ('cargo-cache', 'save-cargo-cache', 'cargo-', 'cargo'),
            ('coverage-tool-cache', 'save-coverage-tool-cache', 'tools-', 'tool'),
        ]:
            with self.subTest(cache=restore_id):
                restore, save = step(restore_id), step(save_id, job='trusted-test')
                self.assertEqual(restore['uses'], 'actions/cache/restore@' + CACHE_SHA)
                self.assertEqual(save['uses'], 'actions/cache/save@' + CACHE_SHA)
                self.assertNotIn('restore-keys', restore['with'])
                self.assertEqual(restore['with']['enableCrossOsArchive'], 'false')
                self.assertEqual(save['with'], restore['with'])
                self.assertEqual(save['with']['key'], prefix + '${{ steps.cache-identity.outputs.key }}')
                self.assertEqual(save['if'], '${{ success() && ' + TRUSTED_PUSH +
                                 " && steps.cache-observations.outputs." + result_name +
                                 " != 'exact_hit' }}")
        paths = step('cargo-cache')['with']['path'].splitlines()
        self.assertEqual(paths, ['${{ env.CARGO_HOME }}/registry/index',
                                 '${{ env.CARGO_HOME }}/registry/cache',
                                 '${{ env.CARGO_HOME }}/git/db', '${{ env.CARGO_TARGET_DIR }}'])
        self.assertEqual(step('coverage-tool-cache')['with']['path'], '${{ env.CI_TOOL_ROOT }}')
        for item in workflow()['jobs']['test']['steps']:
            if 'uses' in item:
                self.assertRegex(item['uses'], r'^[\w./-]+@[0-9a-f]{40}$')
            self.assertNotIn('continue-on-error', item)
        self.assertIn("'**/Cargo.toml'", step('cache-identity')['env']['CI_CONFIG_HASH'])
        for name in ['**/.cargo/config', '**/.cargo/config.toml', '**/rust-toolchain',
                     '**/rust-toolchain.toml']:
            self.assertIn(repr(name), step('cache-identity')['env']['CI_CONFIG_HASH'])

    def test_actual_compiler_lock_configuration_and_execution_environment_bind_key(self):
        with TemporaryDirectory() as temporary:
            workspace, environment = self.fixture(temporary)
            result, original = self.identity(workspace, environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertLessEqual(len(original['key']), 500)
            self.assertRegex(original['key'], r'^rust-ci-v1-Linux-X64-(?:[0-9a-f]{64}-){4}llvm-cov-0\.8\.7$')
            self.assertEqual(self.identity(workspace, environment)[1], original)
            for variable, value in {
                'RUSTC_VERSION': 'rustc 1.100.1\ncommit-hash: compiler-b',
                'CARGO_VERSION': 'cargo 1.100.2', 'CI_CONFIG_HASH': 'd' * 64,
                'CI_TOOL_VERSION': '0.8.8', 'RUNNER_OS': 'macOS', 'RUNNER_ARCH': 'ARM64',
                'RUSTFLAGS': '-Ctarget-cpu=native', 'CARGO_ENCODED_RUSTFLAGS': '-C\x1ftarget-cpu=native',
                'RUSTDOCFLAGS': '-Dwarnings', 'CARGO_BUILD_TARGET': 'aarch64-unknown-linux-gnu',
                'CARGO_INCREMENTAL': '1', 'ImageVersion': 'other-image',
            }.items():
                with self.subTest(variable=variable):
                    changed, observed = self.identity(workspace, {**environment, variable: value})
                    self.assertEqual(changed.returncode, 0, changed.stderr)
                    self.assertNotEqual(observed['key'], original['key'])
            (workspace / 'Cargo.lock').write_text('version = 4\n# new dependency resolution\n')
            self.assertNotEqual(self.identity(workspace, environment)[1]['key'], original['key'])

    def test_nested_project_has_distinct_cache_paths_and_no_checkout_paths_are_cached(self):
        with TemporaryDirectory() as temporary:
            workspace, environment = self.fixture(temporary)
            _, first = self.identity(workspace, environment)
            first_paths = outputs(Path(environment['GITHUB_ENV']))
            project = workspace / 'templates/rust'
            self.project(project)
            result, nested = self.identity(project, environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            nested_paths = outputs(Path(environment['GITHUB_ENV']))
            self.assertNotEqual(first['key'], nested['key'])
            for variable in ['CARGO_HOME', 'CARGO_TARGET_DIR', 'CI_TOOL_ROOT']:
                self.assertNotEqual(first_paths[variable], nested_paths[variable])
                self.assertTrue(Path(nested_paths[variable]).is_relative_to(environment['RUNNER_TEMP']))
                self.assertFalse(Path(nested_paths[variable]).is_relative_to(workspace))

    def test_missing_untracked_linked_lock_outside_project_and_compiler_failure_refuse_cache(self):
        for scenario in ['missing', 'untracked', 'symlink', 'outside', 'compiler-failure']:
            with self.subTest(scenario=scenario), TemporaryDirectory() as temporary:
                workspace, environment = self.fixture(temporary)
                lock = workspace / 'Cargo.lock'
                if scenario == 'missing':
                    lock.unlink()
                elif scenario == 'untracked':
                    subprocess.run(['git', 'rm', '--cached', '--quiet', '--', 'Cargo.lock'],
                                   cwd=workspace, check=True)
                elif scenario == 'symlink':
                    target = Path(temporary) / 'external.lock'
                    target.write_text(lock.read_text())
                    lock.unlink()
                    lock.symlink_to(target)
                elif scenario == 'outside':
                    workspace = Path(temporary)
                else:
                    environment['FAIL_COMPILER'] = 'true'
                result, observed = self.identity(workspace, environment)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(observed, {})
                self.assertFalse(Path(environment['GITHUB_OUTPUT']).exists())

    def test_only_exact_matches_are_retained_and_unavailable_is_not_reported_as_miss(self):
        for hit, matched, expected, retained in [
            ('true', 'key', 'exact_hit', True),
            ('', '', 'not_restored', False),
            ('false', '', 'not_restored', False),
            ('false', 'key-prefix', 'nonexact_discarded', False),
            ('true', 'other-key', 'nonexact_discarded', False),
        ]:
            with self.subTest(hit=hit, matched=matched), TemporaryDirectory() as temporary:
                root = Path(temporary)
                cargo_home, target, tool = [root / name for name in ['cargo', 'target', 'tool']]
                directories = [cargo_home / 'registry/index', cargo_home / 'registry/cache',
                               cargo_home / 'git/db', target, tool]
                for directory in directories:
                    directory.mkdir(parents=True)
                    (directory / 'retained').write_text('synthetic cached bytes')
                output = root / 'output'
                result = self.run_shell(step('cache-observations')['run'], root,
                                        CARGO_HOME=str(cargo_home), CARGO_TARGET_DIR=str(target),
                                        CI_TOOL_ROOT=str(tool), GITHUB_OUTPUT=str(output),
                                        CI_CACHE_KEY='key', CI_CARGO_HIT=hit, CI_TOOL_HIT=hit,
                                        CI_CARGO_MATCHED='cargo-' + matched if matched else '',
                                        CI_TOOL_MATCHED='tools-' + matched if matched else '')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(outputs(output), {'cargo': expected, 'tool': expected})
                for directory in directories:
                    self.assertEqual((directory / 'retained').exists(), retained)

    def test_tool_install_is_exact_locked_and_skipped_only_after_exact_restore(self):
        install = step('install-coverage-tool')
        self.assertEqual(install['if'], "${{ steps.cache-observations.outputs.tool != 'exact_hit' }}")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            cargo = root / 'cargo'
            cargo.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGUMENTS"\n')
            cargo.chmod(0o755)
            result = self.run_shell(install['run'], root, CI_TOOL_VERSION='0.8.7',
                                    CI_TOOL_ROOT=str(root / 'isolated tools'),
                                    PATH=str(root) + os.pathsep + os.defpath,
                                    ARGUMENTS=str(root / 'arguments'))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / 'arguments').read_text().splitlines(),
                             ['install', 'cargo-llvm-cov', '--version', '=0.8.7', '--locked',
                              '--root', str(root / 'isolated tools')])

    def test_wrong_cached_tool_version_and_command_failures_are_fatal(self):
        for version, exit_code in [('0.8.7', 0), ('0.8.6', 0), ('0.8.7', 7)]:
            with self.subTest(version=version, exit_code=exit_code), TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / 'bin').mkdir()
                tool = root / 'bin/cargo-llvm-cov'
                tool.write_text('#!/bin/sh\n'
                                'test "$1" = llvm-cov && test "$2" = --version || exit 9\n'
                                f'printf "cargo-llvm-cov {version}\\n"\nexit {exit_code}\n')
                tool.chmod(0o755)
                result = self.run_shell(step('verify-coverage-tool')['run'], root,
                                        CI_TOOL_ROOT=str(root), CI_TOOL_VERSION='0.8.7')
                self.assertEqual(result.returncode == 0, version == '0.8.7' and exit_code == 0)

    def test_locked_checks_and_byte_identity_guard_remain_active(self):
        self.assertEqual(step('format')['run'], 'cargo fmt --all --check')
        self.assertEqual(step('clippy')['run'],
                         'cargo clippy --locked --workspace --all-targets --all-features -- -D warnings')
        coverage = step('coverage-tests')['run']
        self.assertIn('"$CI_TOOL_ROOT/bin/cargo-llvm-cov" llvm-cov --locked', coverage)
        self.assertIn('--workspace --all-features --lcov --output-path lcov.info', coverage)
        self.assertEqual(step('verify-lock')['if'],
                         "${{ always() && steps.cache-identity.outcome == 'success' }}")
        with TemporaryDirectory() as temporary:
            workspace, environment = self.fixture(temporary)
            self.assertEqual(self.identity(workspace, environment)[0].returncode, 0)
            programme = step('verify-lock')['run']
            result = self.run_shell(programme, workspace, **environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            (workspace / 'Cargo.lock').write_text('changed during tests\n')
            self.assertNotEqual(self.run_shell(programme, workspace, **environment).returncode, 0)

    def test_uploader_has_oidc_only_and_accepts_one_digest_checked_report_from_completed_tests(self):
        document = workflow()
        upload = document['jobs']['coverage']
        self.assertEqual(upload['needs'], ['test', 'trusted-test'])
        self.assertEqual(upload['if'], "${{ !cancelled() && (needs.test.result == 'success' || "
                         "needs.trusted-test.result == 'success') }}")
        self.assertEqual(upload['permissions'], {'contents': 'read', 'id-token': 'write'})
        self.assertEqual(upload['cache-mode'], 'none')
        for key in ['env', 'defaults', 'services', 'container', 'continue-on-error']:
            self.assertNotIn(key, upload)
        self.assertEqual([item.get('uses', '').split('@')[0] for item in upload['steps']],
                         ['actions/checkout', 'actions/download-artifact', 'codecov/codecov-action'])
        for item in upload['steps']:
            for key in ['run', 'env', 'continue-on-error']:
                self.assertNotIn(key, item)
            self.assertRegex(item['uses'], r'^[\w/-]+@[0-9a-f]{40}$')
        checkout, download, codecov = [item['with'] for item in upload['steps']]
        self.assertEqual(checkout['persist-credentials'], 'false')
        self.assertEqual(checkout['submodules'], 'false')
        self.assertEqual(download['artifact-ids'], '${{ needs.test.outputs.coverage-artifact-id || '
                         "needs.trusted-test.outputs.coverage-artifact-id || '0' }}")
        self.assertEqual(download['digest-mismatch'], 'error')
        self.assertEqual(download['path'], '${{ runner.temp }}/ci-coverage')
        for key in ['pattern', 'run-id', 'github-token', 'repository']:
            self.assertNotIn(key, download)
        for key in ['use_oidc', 'cleanup', 'disable_search', 'disable_file_fixes', 'fail_ci_if_error']:
            self.assertEqual(codecov[key], 'true')
        self.assertEqual(codecov['plugins'], 'noop')
        self.assertEqual(codecov['files'], '${{ runner.temp }}/ci-coverage/lcov.info')
        self.assertNotIn('binary', codecov)
        self.assertNotIn('skip_validation', codecov)

    def test_report_is_attempt_scoped_and_missing_output_fails(self):
        document = workflow()
        report = step('coverage-report')['with']
        self.assertEqual(report['name'], '${{ inputs.coverage-artifact-name }}-'
                         '${{ github.run_id }}-${{ github.run_attempt }}')
        self.assertEqual(report['path'], '${{ runner.temp }}/lcov.info')
        self.assertEqual(report['if-no-files-found'], 'error')
        self.assertEqual(report['retention-days'], '1')
        self.assertNotIn('overwrite', report)
        for name in ['test', 'trusted-test']:
            self.assertEqual(document['jobs'][name]['outputs']['coverage-artifact-id'],
                             '${{ steps.coverage-report.outputs.artifact-id }}')
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            project, runner = root / 'project', root / 'runner'
            project.mkdir()
            runner.mkdir()
            programme = step('stage-coverage')['run']
            self.assertNotEqual(self.run_shell(programme, project, RUNNER_TEMP=str(runner)).returncode, 0)
            (project / 'lcov.info').write_text('synthetic report\n')
            self.assertEqual(self.run_shell(programme, project, RUNNER_TEMP=str(runner)).returncode, 0)
            self.assertEqual((runner / 'lcov.info').read_text(), 'synthetic report\n')


if __name__ == '__main__':
    unittest.main()
