import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / '.github/actions/universal-health/check.sh'


class ImmutableMarkdownTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / 'repo'
        self.root.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.write('README.md', '# Active source\n\nA current guide.\n')
        self.write('release.md', '#Retained original notice\n')
        self.declaration = 'health-immutable-markdown.json'
        self.document = {'schema_version': 1, 'files': [self.entry('release.md')]}
        self.write_declaration()
        self.stage()
        self.bin = Path(self.directory.name) / 'bin'
        self.bin.mkdir()
        self.log = Path(self.directory.name) / 'tools.log'
        for tool in ('actionlint', 'markdownlint-cli2', 'shellcheck',
                     'typos', 'lychee', 'yamllint'):
            executable = self.bin / tool
            executable.write_text(
                '#!/usr/bin/env bash\nset -euo pipefail\n'
                'printf "%s" "${0##*/}" >> "$HEALTH_TEST_LOG"\n'
                'printf "\\t%s" "$@" >> "$HEALTH_TEST_LOG"\n'
                'printf "\\n" >> "$HEALTH_TEST_LOG"\n'
                'if [[ "${0##*/}" == markdownlint-cli2 ]]; then\n'
                '  for path in "$@"; do\n'
                '    [[ "$path" == --no-globs ]] && continue\n'
                '    if grep -Eq "^#[^ #]" "$path"; then exit 1; fi\n'
                '  done\n'
                'fi\n'
            )
            executable.chmod(0o755)
        # Scope stubs mirror the new native census response, not native spelling.
        (self.bin / 'typos').write_text(
            f'#!{sys.executable}\nimport json, os, sys\n'
            'with open(os.environ["HEALTH_TEST_LOG"], "a") as stream:\n'
            '    stream.write("typos\\t" + "\\t".join(sys.argv[1:]) + "\\n")\n'
            'if "--files" in sys.argv:\n'
            '    for path in sys.argv[1:]:\n'
            '        if path.startswith("./"):\n'
            '            print(json.dumps({"type": "file", "path": path}))\n'
        )

    def write(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def entry(self, path):
        return {'path': path, 'sha256': hashlib.sha256((self.root / path).read_bytes()).hexdigest()}

    def write_declaration(self):
        self.write(self.declaration, json.dumps(self.document) + '\n')

    def stage(self):
        subprocess.run(['git', '-C', str(self.root), 'add', '.'], check=True)

    def run_check(self, declaration=None):
        env = os.environ.copy()
        env.pop('HEALTH_REVIEWED_GITLINK', None)
        env.pop('HEALTH_REVIEWED_IMMUTABLE_MARKDOWN', None)
        env.update(PATH=os.pathsep.join((str(self.bin), str(Path(sys.executable).parent), env['PATH'])),
                   HEALTH_TEST_LOG=str(self.log))
        if declaration is not None:
            env['HEALTH_REVIEWED_IMMUTABLE_MARKDOWN'] = declaration
        return subprocess.run(['bash', str(CHECK)], cwd=self.root, env=env,
                              text=True, capture_output=True, check=False)

    def test_only_the_reviewed_current_bytes_leave_markdown_scope(self):
        self.assertEqual(self.run_check().returncode, 1)
        accepted = self.run_check(self.declaration)
        self.assertEqual(accepted.returncode, 0, accepted.stderr + accepted.stdout)
        self.assertIn('markdownlint coverage: 1 scanned, 1 reviewed immutable (not linted)', accepted.stdout)
        lines = self.log.read_text().splitlines()
        markdown = [line for line in lines if line.startswith('markdownlint-cli2\t')][-1]
        self.assertIn('./README.md', markdown)
        self.assertNotIn('./release.md', markdown)
        spelling = [line for line in lines if line.startswith('typos\t')][-1]
        links = [line for line in lines if line.startswith('lychee\t')][-1]
        self.assertIn('./release.md', spelling)
        self.assertIn('./release.md', links)
        self.write('README.md', '#Invalid active document\n')
        self.stage()
        self.assertEqual(self.run_check(self.declaration).returncode, 1)

    def test_wrong_hash_or_changed_current_or_index_bytes_are_rejected(self):
        self.document['files'][0]['sha256'] = '0' * 64
        self.write_declaration()
        self.stage()
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('SHA256 differs', result.stderr)
        self.document['files'][0] = self.entry('release.md')
        self.write_declaration()
        self.stage()
        self.write('release.md', '#Changed original notice\n')
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('differs from the Git index', result.stderr)
        self.stage()
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('SHA256 differs', result.stderr)

    def test_invalid_declarations_fail_closed(self):
        original = self.entry('release.md')
        cases = [
            {'schema_version': True, 'files': [original]},
            {'schema_version': 2, 'files': [original]},
            {'schema_version': 1, 'files': []},
            {'schema_version': 1, 'files': [original, original]},
            {'schema_version': 1, 'files': [dict(original, rule='MD013')]},
            {'schema_version': 1, 'files': [original], 'config': {}},
        ]
        for path in ('../release.md', '/release.md', './release.md', 'a/../release.md',
                     '*.md', 'release?.md', '[release].md', 'release\\.md', 'missing.md',
                     'README.md\n', 'health-immutable-markdown.json'):
            cases.append({'schema_version': 1, 'files': [dict(original, path=path)]})
        for digest in ('a' * 63, 'A' * 64, 'g' * 64, None, 0):
            cases.append({'schema_version': 1, 'files': [dict(original, sha256=digest)]})
        for document in cases:
            with self.subTest(document=document):
                self.document = document
                self.write_declaration()
                self.stage()
                result = self.run_check(self.declaration)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('immutable Markdown:', result.stderr)

    def test_duplicate_json_keys_and_non_data_inputs_are_rejected(self):
        for content in ('{', '{"schema_version": 1, "schema_version": 1, "files": []}',
                        'throw new Error("must not execute")'):
            self.write(self.declaration, content)
            self.stage()
            result = self.run_check(self.declaration)
            self.assertEqual(result.returncode, 2)
            self.assertIn('immutable Markdown:', result.stderr)
        for path in ('missing.json', '../outside.json', '*.json', '.markdownlint.cjs'):
            result = self.run_check(path)
            self.assertEqual(result.returncode, 2)

    def test_untracked_missing_symlink_and_directory_artifacts_are_rejected(self):
        for kind in ('untracked', 'missing', 'symlink', 'directory'):
            with self.subTest(kind=kind):
                path = self.root / 'release.md'
                if path.is_dir():
                    path.rmdir()
                elif path.exists() or path.is_symlink():
                    path.unlink()
                path.write_text('#Retained original notice\n')
                subprocess.run(['git', '-C', str(self.root), 'add', 'release.md'], check=True)
                if kind == 'untracked':
                    subprocess.run(['git', '-C', str(self.root), 'update-index', '--force-remove', 'release.md'], check=True)
                elif kind == 'missing':
                    path.unlink()
                elif kind == 'symlink':
                    path.unlink()
                    path.symlink_to('README.md')
                    subprocess.run(['git', '-C', str(self.root), 'add', 'release.md'], check=True)
                elif kind == 'directory':
                    path.unlink()
                    path.mkdir()
                result = self.run_check(self.declaration)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('immutable Markdown:', result.stderr)
        path.rmdir()
        self.write('published/notice.md', '#Retained original notice\n')
        self.document['files'] = [self.entry('published/notice.md')]
        self.write_declaration()
        self.stage()
        (self.root / 'published').rename(self.root / 'original-directory')
        (self.root / 'published').symlink_to('original-directory', target_is_directory=True)
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('symlinks', result.stderr)

    def test_unstaged_or_untracked_declaration_is_rejected(self):
        self.write_declaration()
        with (self.root / self.declaration).open('a') as stream:
            stream.write('\n')
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('differs from the Git index', result.stderr)
        subprocess.run(['git', '-C', str(self.root), 'update-index', '--force-remove', self.declaration], check=True)
        result = self.run_check(self.declaration)
        self.assertEqual(result.returncode, 2)
        self.assertIn('regular stage-zero tracked file', result.stderr)


if __name__ == '__main__':
    unittest.main()
