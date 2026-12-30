"""Executable shell compatibility and authority boundaries for reusable CI."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ('python', 'data', 'node')
REPORTS = {'python': 'coverage.xml', 'data': 'coverage.xml', 'node': 'lcov.info'}


def workflow(language):
    return yaml.load((ROOT / f'.github/workflows/{language}-ci.yml').read_text(),
                     Loader=yaml.BaseLoader)


def commands(document):
    return [step for step in document['jobs']['test']['steps']
            if 'CI_COMMAND' in step.get('env', {})]


class ReusableCiSecurityTests(unittest.TestCase):
    @staticmethod
    def run_shell(script, directory, **extra):
        return subprocess.run(
            ['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', script],
            cwd=directory, env={'PATH': os.defpath, **extra},
            text=True, capture_output=True, timeout=10)

    def test_programmes_have_no_write_or_oidc_authority(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                document = workflow(language)
                self.assertEqual(document['permissions'], {'contents': 'read'})
                build = document['jobs']['test']
                self.assertEqual(build.get('permissions'), {'contents': 'read'})
                self.assertNotIn('env', build)
                self.assertNotIn('secrets', build)
                self.assertEqual(len(commands(document)), 1 if language == 'node' else 2)
                for job in document['jobs'].values():
                    for step in job['steps']:
                        self.assertNotIn('${{ inputs.', step.get('run', ''))
                        self.assertNotIn('${{ secrets.', str(step))
                        if step.get('uses', '').startswith('actions/checkout@'):
                            self.assertEqual(step['with']['persist-credentials'], 'false')
                for step in commands(document):
                    self.assertEqual(step.get('shell'), 'bash')
                    self.assertNotIn('eval', step['run'])
                    self.assertNotIn('continue-on-error', step)

    def test_upload_job_is_fresh_and_only_processes_report_data(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                upload = workflow(language)['jobs']['coverage']
                self.assertEqual(upload['needs'], 'test')
                self.assertEqual(upload['permissions'],
                                 {'contents': 'read', 'id-token': 'write'})
                for key in ('env', 'container', 'services', 'continue-on-error'):
                    self.assertNotIn(key, upload)
                self.assertEqual([s.get('uses', '').split('@')[0] for s in upload['steps']],
                                 ['actions/checkout', 'actions/download-artifact',
                                  'codecov/codecov-action'])
                for step in upload['steps']:
                    for key in ('run', 'env', 'continue-on-error'):
                        self.assertNotIn(key, step)
                    self.assertRegex(step['uses'], r'^[\w/-]+@[0-9a-f]{40}$')
                self.assertEqual(upload['steps'][0]['with'].get('submodules'), 'false')
                download = upload['steps'][1]['with']
                self.assertEqual(download['artifact-ids'],
                                 "${{ needs.test.outputs.coverage-artifact-id || '0' }}")
                self.assertEqual(download['path'], '${{ runner.temp }}/ci-coverage')
                self.assertEqual(download['digest-mismatch'], 'error')
                for key in ('github-token', 'repository', 'run-id', 'pattern'):
                    self.assertNotIn(key, download)
                options = upload['steps'][2]['with']
                self.assertEqual(options['files'],
                                 '${{ runner.temp }}/ci-coverage/' + REPORTS[language])
                for key in ('use_oidc', 'cleanup', 'disable_search', 'disable_file_fixes', 'fail_ci_if_error'):
                    self.assertEqual(options[key], 'true')
                self.assertEqual(options['plugins'], 'noop')
                self.assertNotIn('binary', options)
                self.assertNotIn('skip_validation', options)

    def test_missing_report_fails_and_artifact_identity_is_attempt_scoped(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                build = workflow(language)['jobs']['test']
                upload = next(s for s in build['steps']
                              if s.get('uses', '').startswith('actions/upload-artifact@'))
                self.assertEqual(upload['id'], 'coverage-report')
                self.assertEqual(build['outputs']['coverage-artifact-id'],
                                 '${{ steps.coverage-report.outputs.artifact-id }}')
                self.assertEqual(upload['with']['if-no-files-found'], 'error')
                self.assertNotIn('overwrite', upload['with'])
                self.assertIn('github.run_id', upload['with']['name'])
                self.assertIn('github.run_attempt', upload['with']['name'])
                self.assertEqual(upload['with']['path'],
                                 '${{ runner.temp }}/' + REPORTS[language])
                stage = next(s for s in build['steps']
                             if 'CI_COVERAGE_FILE' in s.get('env', {}))
                with TemporaryDirectory() as temporary:
                    result = self.run_shell(stage['run'], temporary,
                                            CI_COVERAGE_FILE='missing-report.xml',
                                            RUNNER_TEMP=temporary)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse((Path(temporary) / REPORTS[language]).exists())

    def test_default_commands_preserve_quoted_arguments(self):
        for language in LANGUAGES:
            document = workflow(language)
            for step in commands(document):
                key = ('install-command' if 'install-command' in
                       step['env']['CI_COMMAND'] else 'test-command')
                programme = document['on']['workflow_call']['inputs'][key]['default']
                with self.subTest(language=language, command=key), TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    stub = root / ('npm' if language == 'node' else 'python')
                    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGUMENTS"\n')
                    stub.chmod(0o755)
                    result = self.run_shell(step['run'], temporary, CI_COMMAND=programme,
                                            PATH=temporary + os.pathsep + os.defpath,
                                            ARGUMENTS=str(root / 'arguments'))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    expected = (['-m', 'pip', 'install', '-e', '.[test]']
                                if key == 'install-command' else
                                ['test'] if language == 'node' else
                                ['-m', 'pytest', '--cov', '--cov-report=xml'])
                    self.assertEqual((root / 'arguments').read_text().splitlines(), expected)

    def test_compound_multiline_commands_preserve_directory_and_literal_globs(self):
        programme = ("mkdir nested\ncd nested\nprintf '%s\\n' 'test_*.py' > result && "
                     "printf '%s\\n' 'second' >> result && printf '%s\\n' 'third' >> result")
        for language in LANGUAGES:
            for step in commands(workflow(language)):
                with self.subTest(language=language), TemporaryDirectory() as temporary:
                    result = self.run_shell(step['run'], temporary, CI_COMMAND=programme)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((Path(temporary) / 'nested/result').read_text(),
                                     'test_*.py\nsecond\nthird\n')

    def test_single_quoted_metacharacters_remain_literal(self):
        programme = """printf '%s' '$(touch marker); "quoted" *' > result"""
        for language in LANGUAGES:
            for step in commands(workflow(language)):
                with self.subTest(language=language), TemporaryDirectory() as temporary:
                    result = self.run_shell(step['run'], temporary, CI_COMMAND=programme)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((Path(temporary) / 'result').read_text(),
                                     '$(touch marker); "quoted" *')
                    self.assertFalse((Path(temporary) / 'marker').exists())

    def test_programme_and_pipeline_failures_propagate(self):
        for language in LANGUAGES:
            for step in commands(workflow(language)):
                for programme in ('exit 7', 'false | true', 'false && touch marker'):
                    with self.subTest(language=language, programme=programme), TemporaryDirectory() as temporary:
                        result = self.run_shell(step['run'], temporary, CI_COMMAND=programme)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse((Path(temporary) / 'marker').exists())

    def test_declared_report_path_with_spaces_is_copied_as_data(self):
        for language in LANGUAGES:
            stage = next(s for s in workflow(language)['jobs']['test']['steps']
                         if 'CI_COVERAGE_FILE' in s.get('env', {}))
            with self.subTest(language=language), TemporaryDirectory() as temporary:
                root = Path(temporary)
                report = root / 'report with spaces'
                report.write_text('synthetic coverage data')
                output = root / 'output'
                output.mkdir()
                result = self.run_shell(stage['run'], temporary,
                                        CI_COVERAGE_FILE=str(report), RUNNER_TEMP=str(output))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((output / REPORTS[language]).read_text(), report.read_text())


if __name__ == '__main__':
    unittest.main()
