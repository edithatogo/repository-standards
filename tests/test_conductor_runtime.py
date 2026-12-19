"""Behavioral checks for the installed Conductor/context boundary."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import conductor_runtime
from conductor_runtime import audit, checked_path, prepare_update


class ConductorRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.module = self.root / '.repo-tools/conductor'
        self.module.mkdir(parents=True)
        self.git(self.root, 'init', '--quiet')
        self.git(self.module, 'init', '--quiet')
        self.git(self.module, 'config', 'user.name', 'Fixture')
        self.git(self.module, 'config', 'user.email', 'fixture@example.invalid')
        (self.module / 'gemini-extension.json').write_text(json.dumps({'name': 'conductor', 'version': '0.4.1'}))
        commands = self.module / 'commands/conductor'
        commands.mkdir(parents=True)
        for name in ('setup', 'newTrack', 'implement', 'status', 'review', 'revert'):
            (commands / f'{name}.toml').write_text('description = "Fixture"\nprompt = "Use the project context."\n')
        self.git(self.module, 'add', '.')
        self.git(self.module, 'commit', '--quiet', '-m', 'fixture')
        commit = self.git(self.module, 'rev-parse', 'HEAD')
        self.git(self.module, 'tag', 'conductor-v0.4.1')
        self.git(self.module, 'remote', 'add', 'origin', 'https://github.com/gemini-cli-extensions/conductor.git')
        self.git(self.root, 'update-index', '--add', '--cacheinfo', f'160000,{commit},.repo-tools/conductor')
        (self.root / 'tooling').mkdir()
        (self.root / 'tooling/conductor-lock.json').write_text(json.dumps({
            'version': '0.4.1', 'release': 'conductor-v0.4.1', 'commit': commit,
            'repository': 'https://github.com/gemini-cli-extensions/conductor',
            'path': '.repo-tools/conductor'}))
        context = self.root / 'conductor'
        context.mkdir()
        for name in ('product.md', 'product-guidelines.md', 'tech-stack.md', 'workflow.md', 'tracks.md'):
            (context / name).write_text('# Context\n')
        (context / 'index.md').write_text('[Product](product.md)\n')
        (context / 'tracks.md').write_text('- [~] [Example](tracks/example/index.md)\n')
        track = context / 'tracks/example'
        track.mkdir(parents=True)
        (track / 'index.md').write_text('[Plan](plan.md)\n[Spec](spec.md)\n')
        (track / 'spec.md').write_text('# Specification\n')
        (track / 'plan.md').write_text('- [ ] Implement\n')
        (track / 'metadata.json').write_text(json.dumps({'track_id': 'example', 'status': 'in_progress'}))

    @staticmethod
    def git(path, *args):
        return subprocess.check_output(['git', '-C', str(path), *args], text=True, stderr=subprocess.PIPE).strip()

    def test_valid_installation_and_open_track_pass(self):
        self.assertEqual(audit(self.root, 'example'), [])

    def test_changed_upstream_files_cannot_keep_a_clean_receipt(self):
        (self.module / 'commands/conductor/status.toml').write_text('prompt = "Changed protocol"\n')
        self.assertTrue(any('modified' in error for error in audit(self.root, 'example')))

    def test_missing_context_is_actionable(self):
        (self.root / 'conductor/product-guidelines.md').unlink()
        self.assertTrue(any('product-guidelines.md' in error for error in audit(self.root, 'example')))

    def test_wrong_version_is_rejected(self):
        (self.module / 'gemini-extension.json').write_text('{"name":"conductor","version":"0.0.0"}')
        self.assertTrue(any('version' in error for error in audit(self.root, 'example')))

    def test_completion_cannot_hide_open_tasks(self):
        path = self.root / 'conductor/tracks/example/metadata.json'
        path.write_text('{"track_id":"example","status":"completed"}')
        self.assertTrue(any('unfinished' in error for error in audit(self.root, 'example')))

    def test_broken_index_link_is_rejected(self):
        (self.root / 'conductor/index.md').write_text('[Missing](missing.md)\n')
        self.assertTrue(any('missing.md' in error for error in audit(self.root, 'example')))

    def test_paths_cannot_escape_the_checkout(self):
        with self.assertRaises(ValueError):
            checked_path(self.root, '../outside')
        (self.root / 'outside').symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            checked_path(self.root, 'outside/other')

    def test_status_cannot_read_an_external_tracks_registry(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / 'tracks.md'
            external.write_text('- [~] [Example](tracks/example/index.md)\n')
            registry = self.root / 'conductor/tracks.md'
            registry.unlink()
            registry.symlink_to(external)
            self.assertTrue(any('path escapes' in error for error in audit(self.root, 'example')))

    def make_release(self, version='0.4.2'):
        old = self.git(self.module, 'rev-parse', 'HEAD')
        (self.module / 'gemini-extension.json').write_text(json.dumps({'name': 'conductor', 'version': version}))
        self.git(self.module, 'add', '.')
        self.git(self.module, 'commit', '--quiet', '-m', 'new release')
        self.git(self.module, 'tag', 'conductor-v0.4.2')
        new = self.git(self.module, 'rev-parse', 'HEAD')
        self.git(self.module, 'checkout', '--quiet', '--detach', old)
        return old, new

    def prepare_fixture(self, *, metadata=None):
        real_git = conductor_runtime.git

        def local_git(path, *args):
            # The tags are real local Git objects; only transport is replaced.
            return '' if args[0] == 'fetch' else real_git(path, *args)

        metadata = metadata if metadata is not None else {
            'tag_name': 'conductor-v0.4.2', 'draft': False, 'prerelease': False}
        with patch.object(conductor_runtime, 'published_release', return_value=metadata), \
                patch.object(conductor_runtime, 'git', side_effect=local_git):
            return prepare_update(self.root, 'conductor-v0.4.2')

    def test_prepare_updates_gitlink_checkout_and_lock_together(self):
        old, new = self.make_release()
        lock_path = self.root / 'tooling/conductor-lock.json'
        lock = json.loads(lock_path.read_text())
        # The normal Renovate proposal changes only the desired release.
        lock['release'] = 'conductor-v0.4.2'
        lock_path.write_text(json.dumps(lock))
        self.assertTrue(any('release' in error for error in audit(self.root)))
        result = self.prepare_fixture()
        self.assertEqual(result['previous_commit'], old)
        self.assertEqual(result['commit'], new)
        self.assertEqual(json.loads(lock_path.read_text())['version'], '0.4.2')
        self.assertEqual(audit(self.root, 'example'), [])

    def test_prepare_refuses_dirty_or_untracked_upstream(self):
        old, _ = self.make_release()
        (self.module / 'untracked.txt').write_text('local work')
        with self.assertRaisesRegex(ValueError, 'modified'):
            self.prepare_fixture()
        self.assertEqual(self.git(self.module, 'rev-parse', 'HEAD'), old)
        self.assertEqual((self.module / 'untracked.txt').read_text(), 'local work')

    def test_prepare_refuses_pointer_drift_and_wrong_origin(self):
        old, new = self.make_release()
        self.git(self.root, 'update-index', '--cacheinfo', f'160000,{new},.repo-tools/conductor')
        with self.assertRaisesRegex(ValueError, 'Git submodule entry'):
            self.prepare_fixture()
        self.git(self.root, 'update-index', '--cacheinfo', f'160000,{old},.repo-tools/conductor')
        self.git(self.module, 'remote', 'set-url', 'origin', 'https://example.invalid/conductor')
        with self.assertRaisesRegex(ValueError, 'official'):
            self.prepare_fixture()

    def test_prepare_refuses_unpublished_prerelease_and_wrong_version(self):
        old, _ = self.make_release(version='99.0.0')
        with self.assertRaisesRegex(ValueError, 'published stable'):
            self.prepare_fixture(metadata={'tag_name': 'conductor-v0.4.2', 'draft': False, 'prerelease': True})
        with self.assertRaisesRegex(ValueError, 'version'):
            self.prepare_fixture()
        self.assertEqual(self.git(self.module, 'rev-parse', 'HEAD'), old)

    def test_prepare_refuses_arbitrary_refs_before_transport(self):
        for release in ('main', '--upload-pack=evil', 'conductor-v0.4.2-rc1', '../tag'):
            with self.subTest(release=release), patch.object(conductor_runtime, 'published_release') as remote:
                with self.assertRaises(ValueError):
                    prepare_update(self.root, release)
                remote.assert_not_called()

    def test_prepare_restores_owned_state_if_lock_write_fails(self):
        old, _ = self.make_release()
        lock_path = self.root / 'tooling/conductor-lock.json'
        original = lock_path.read_bytes()
        with patch.object(Path, 'write_text', side_effect=OSError('simulated disk failure')):
            with self.assertRaises(OSError):
                self.prepare_fixture()
        self.assertEqual(lock_path.read_bytes(), original)
        self.assertEqual(self.git(self.module, 'rev-parse', 'HEAD'), old)
        self.assertEqual(audit(self.root, 'example'), [])


if __name__ == '__main__':
    unittest.main()
