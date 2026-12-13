"""A starter must never overwrite work or copy files outside its source."""

import json
from pathlib import Path
import tempfile
import unittest

from create_project import collect_files, create_project


class CreateProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'standards'
        self.source = self.root / 'templates/example'
        self.source.mkdir(parents=True)
        (self.source / 'LICENSE').write_text('Original licence\n')
        (self.source / 'AGENTS.md').write_text('# Native instructions\n')
        (self.source / '.editorconfig').write_text('root = true\n')
        (self.root / 'templates/catalog.json').write_text(json.dumps({'templates': [{'id': 'example', 'path': 'templates/example'}]}))
        (self.root / 'tooling').mkdir()
        (self.root / 'tooling/conductor-lock.json').write_text(json.dumps({'commit': 'a' * 40, 'version': '0.4.1', 'path': '.repo-tools/conductor', 'repository': 'https://github.com/gemini-cli-extensions/conductor'}))
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/conductor_runtime.py').write_text('# runtime fixture\n')
        self.dest = self.base / 'project'

    def test_existing_work_is_untouched(self):
        self.dest.mkdir()
        marker = self.dest / 'notes.txt'
        marker.write_text('keep this')
        with self.assertRaises(FileExistsError):
            create_project(self.root, 'example', self.dest)
        self.assertEqual(marker.read_text(), 'keep this')
        self.assertEqual(list(self.dest.iterdir()), [marker])

    def test_unknown_profile_creates_nothing(self):
        with self.assertRaises(ValueError):
            create_project(self.root, 'missing', self.dest)
        self.assertFalse(self.dest.exists())

    def test_symlink_source_cannot_disclose_external_data(self):
        secret = self.base / 'outside.txt'
        secret.write_text('outside fixture')
        (self.source / 'linked.txt').symlink_to(secret)
        with self.assertRaises(ValueError):
            create_project(self.root, 'example', self.dest)
        self.assertFalse(self.dest.exists())

    def test_destination_cannot_modify_the_standards_checkout(self):
        with self.assertRaises(ValueError):
            create_project(self.root, 'example', self.root / 'generated')
        self.assertFalse((self.root / 'generated').exists())

    def test_files_only_preserves_licence_and_adds_honest_context(self):
        receipt = create_project(self.root, 'example', self.dest)
        self.assertEqual((self.dest / 'LICENSE').read_text(), 'Original licence\n')
        self.assertEqual((self.dest / '.editorconfig').read_text(), 'root = true\n')
        self.assertIn('Native instructions', (self.dest / 'AGENTS.md').read_text())
        self.assertIn('conductor/index.md', (self.dest / 'AGENTS.md').read_text())
        self.assertEqual(receipt['conductor'], 'requires_initialization')
        self.assertEqual(json.loads((self.dest / 'conductor/tracks/bootstrap/metadata.json').read_text())['status'], 'new')

    def test_preview_is_deterministic_and_does_not_write(self):
        self.assertEqual(collect_files(self.root, 'example'), collect_files(self.root, 'example'))
        self.assertFalse(self.dest.exists())

    def test_malformed_upstream_lock_is_rejected_before_writes(self):
        path = self.root / 'tooling/conductor-lock.json'
        original = json.loads(path.read_text())
        for key, value in (('repository', '--upload-pack=other'), ('commit', 'main'), ('path', '../outside')):
            with self.subTest(key=key):
                path.write_text(json.dumps({**original, key: value}))
                with self.assertRaises(ValueError):
                    create_project(self.root, 'example', self.dest, initialize_conductor=True)
                self.assertFalse(self.dest.exists())


if __name__ == '__main__':
    unittest.main()
