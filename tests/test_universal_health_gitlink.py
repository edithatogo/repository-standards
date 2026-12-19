"""Exact index gitlink scope tests; tool stubs do not qualify the linters."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / '.github/actions/universal-health/check.sh'


class GitlinkScopeTests(unittest.TestCase):
    def test_only_the_reviewed_index_gitlink_is_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo, tools = root / 'repo', root / 'tools'
            repo.mkdir()
            tools.mkdir()
            calls = root / 'calls'
            for name in ('actionlint', 'markdownlint-cli2', 'shellcheck', 'typos', 'lychee', 'yamllint'):
                tool = tools / name
                tool.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$CALLS"\n')
                tool.chmod(0o700)
            (tools / 'typos').write_text(
                f'#!{sys.executable}\nimport json, os, sys\n'
                'with open(os.environ["CALLS"], "a") as stream:\n'
                '    stream.write("\\n".join(sys.argv[1:]) + "\\n")\n'
                'if "--files" in sys.argv:\n'
                '    for path in sys.argv[1:]:\n'
                '        if path.startswith("./"):\n'
                '            print(json.dumps({"type": "file", "path": path}))\n'
            )
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)

            def git(*args):
                subprocess.run(['git', '-C', str(repo), *args], check=True)

            def run(allowed='', alias=''):
                calls.unlink(missing_ok=True)
                env = {**os.environ, 'PATH': str(tools) + os.pathsep + os.environ['PATH'],
                       'CALLS': str(calls), 'HEALTH_REVIEWED_GITLINK_ALIAS': alias, 'HEALTH_REVIEWED_GITLINK': allowed}
                return subprocess.run(['bash', str(CHECK)], cwd=repo, env=env,
                                      text=True, capture_output=True)

            pin = 'a' * 40
            path = 'vendor/dependency'
            (repo / 'README.md').write_text('# Readme\n')
            git('add', 'README.md')
            (repo / path).mkdir(parents=True)
            git('update-index', '--add', '--cacheinfo', f'160000,{pin},{path}')
            # Default remains fail closed; exact path and index object required.
            self.assertEqual(run().returncode, 2)
            self.assertEqual(run(f'{path}@{"b" * 40}').returncode, 2)
            self.assertEqual(run(f'vendor/other@{pin}').returncode, 2)
            result = run(f'{path}@{pin}')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f'{path}@{pin} (not scanned)', result.stdout)
            self.assertIn('./README.md', calls.read_text())
            self.assertNotIn(path, calls.read_text())
            alias = 'agent/link'
            (repo / 'agent').mkdir()
            (repo / alias).symlink_to('../vendor/dependency')
            git('add', alias)
            self.assertEqual(run(f'{path}@{pin}').returncode, 2)
            result = run(f'{path}@{pin}', alias)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            (repo / alias).unlink()
            (repo / alias).symlink_to('../README.md')
            self.assertEqual(run(f'{path}@{pin}', alias).returncode, 2)
            git('add', alias)
            self.assertEqual(run(f'{path}@{pin}', alias).returncode, 2)
            git('rm', '-qf', alias)
            self.assertEqual(run(f'{path}@{pin}', alias).returncode, 2)
            # A second unreviewed link is not hidden by the exact exclusion.
            (repo / 'vendor/other').mkdir()
            git('update-index', '--add', '--cacheinfo', f'160000,{pin},vendor/other')
            self.assertEqual(run(f'{path}@{pin}').returncode, 2)
            git('update-index', '--force-remove', 'vendor/other')
            # A missing declaration or a regular file cannot masquerade as a gitlink.
            git('update-index', '--force-remove', path)
            self.assertEqual(run(f'{path}@{pin}').returncode, 2)
            self.assertEqual(run().returncode, 0)
            self.assertEqual(run(f'README.md@{pin}').returncode, 2)
            # Existing symlink refusal remains intact.
            (repo / 'link').symlink_to('README.md')
            git('add', 'link')
            self.assertEqual(run().returncode, 2)
