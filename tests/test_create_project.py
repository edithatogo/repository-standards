"""A starter must never overwrite work or copy files outside its source."""

import hashlib
import json
import os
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

    def npm_fixture(self, profile='node'):
        (self.root / '.gitattributes').write_text('tooling/npm-cli/** -text\n')
        (self.root / 'templates/catalog.json').write_text(json.dumps({
            'templates': [{'id': profile, 'path': 'templates/example'}]}))
        self.npm = self.root / 'tooling/npm-cli'
        self.npm.mkdir(exist_ok=True)
        self.npm_files = {
            'package.json': b'{"private":true,"dependencies":{"npm":"file:vendor/npm.tgz"}}\n',
            'package-lock.json': b'{"lockfileVersion":3}\n',
            'audit_upstream_backport.py': b'# original upstream identity monitor\n',
            'README.md': b'# Reconstruction and advisory monitoring\n',
            'rebuild_distributions.py': b'# reproducible distribution recipe\n',
            'upstream-release.json': b'{"npm":"12.2.3"}\n',
            'ci-init/package.json': b'{"private":true,"name":"@repository-standards/ci-init"}\n',
            'ci-init/index.js': b'module.exports = () => { throw Error("disabled") }\n',
            'build-tools/package.json': b'{"private":true,"dependencies":{}}\n',
            'build-tools/package-lock.json': b'{"lockfileVersion":3,"packages":{}}\n',
            'upstream/provenance.json': b'{"source":"reviewed upstream"}\n',
            'patches/compatibility.patch': b'reviewed source patch fixture\n',
            'vendor/npm.tgz': b'npm archive fixture\x00\x01',
            'vendor/tar-backport.tgz': b'tar archive fixture\x00\x02',
        }
        for name, data in self.npm_files.items():
            path = self.npm / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.npm_manifest = {
            'schema_version': 1,
            'qualification_status': 'qualified',
            'upstream': {'name': 'tar', 'version': '7.5.24'},
            'distribution': {'archive': 'vendor/tar-backport.tgz',
                             'sha256': hashlib.sha256(self.npm_files['vendor/tar-backport.tgz']).hexdigest(),
                             'name': '@repository-standards/tar7-backport', 'version': '7.5.24-debian.2.1'},
            'npm_distribution': {'archive': 'vendor/npm.tgz',
                                 'sha256': hashlib.sha256(self.npm_files['vendor/npm.tgz']).hexdigest(),
                                 'name': 'npm', 'version': '12.2.3'},
            'evidence_files': {name: hashlib.sha256(data).hexdigest()
                               for name, data in self.npm_files.items() if not name.startswith('vendor/')},
        }
        self.write_npm_manifest()

    def write_npm_manifest(self):
        (self.npm / 'backport-manifest.json').write_text(json.dumps(self.npm_manifest))

    def assert_npm_rejected_before_writes(self):
        with self.assertRaises((OSError, ValueError)):
            create_project(self.root, 'node', self.dest)
        self.assertFalse(self.dest.exists())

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

    def test_starter_cli_excludes_interactive_dependencies_from_the_entire_lock(self):
        root = Path(__file__).resolve().parents[1] / 'tooling/npm-cli'
        manifest = json.loads((root / 'package.json').read_text())
        lock = json.loads((root / 'package-lock.json').read_text())['packages']
        self.assertEqual(manifest['dependencies']['init-package-json'], 'file:ci-init')
        self.assertEqual(manifest['overrides']['init-package-json'], '$init-package-json')
        self.assertEqual(lock['node_modules/init-package-json'], {'resolved':'ci-init', 'link':True})
        self.assertEqual(lock['ci-init']['name'], '@repository-standards/ci-init')
        for path, package in lock.items():
            self.assertNotEqual(Path(path).name, 'promzard')
            self.assertNotIn('promzard', package.get('dependencies', {}))

    def test_node_and_docs_copy_only_the_complete_reviewed_npm_distribution(self):
        for profile in ('node', 'docs'):
            with self.subTest(profile=profile):
                self.npm_fixture(profile)
                (self.npm / 'vendor/unlisted.tgz').write_bytes(b'unlisted archive')
                (self.npm / 'node_modules').mkdir(exist_ok=True)
                (self.npm / 'node_modules/unlisted.js').write_text('unreviewed runtime')
                destination = self.base / profile
                receipt = create_project(self.root, profile, destination)
                self.assertEqual((destination / '.gitattributes').read_bytes(),
                                 (self.root / '.gitattributes').read_bytes())
                copied = destination / 'tooling/npm-cli'
                expected = {*self.npm_files, 'backport-manifest.json'}
                self.assertEqual({path.relative_to(copied).as_posix()
                                  for path in copied.rglob('*') if path.is_file()}, expected)
                for name, data in self.npm_files.items():
                    self.assertEqual((copied / name).read_bytes(), data)
                    self.assertEqual(receipt['sha256'][f'tooling/npm-cli/{name}'],
                                     hashlib.sha256(data).hexdigest())
                self.assertEqual(json.loads((copied / 'backport-manifest.json').read_text()), self.npm_manifest)

    def test_missing_npm_artifacts_fail_before_destination_creation(self):
        self.npm_fixture()
        for name in (*self.npm_files, 'backport-manifest.json'):
            with self.subTest(name=name):
                path = self.npm / name
                data = path.read_bytes()
                path.unlink()
                try:
                    self.assert_npm_rejected_before_writes()
                finally:
                    path.write_bytes(data)

    def test_modified_npm_artifacts_fail_before_destination_creation(self):
        self.npm_fixture()
        for name, data in self.npm_files.items():
            with self.subTest(name=name):
                path = self.npm / name
                path.write_bytes(data + b'changed')
                try:
                    self.assert_npm_rejected_before_writes()
                finally:
                    path.write_bytes(data)

    def test_linked_npm_artifacts_fail_even_when_their_bytes_match(self):
        self.npm_fixture()
        external = self.base / 'linked-evidence'
        for name in (*self.npm_files, 'backport-manifest.json'):
            for link_kind in ('symbolic', 'hard'):
                with self.subTest(name=name, link_kind=link_kind):
                    path = self.npm / name
                    data = path.read_bytes()
                    external.write_bytes(data)
                    path.unlink()
                    if link_kind == 'symbolic':
                        path.symlink_to(external)
                    else:
                        os.link(external, path)
                    try:
                        self.assert_npm_rejected_before_writes()
                    finally:
                        path.unlink()
                        external.unlink()
                        path.write_bytes(data)

    def test_npm_artifact_parent_cannot_be_a_symlink(self):
        self.npm_fixture()
        for relative in ('tooling/npm-cli/vendor', 'tooling/npm-cli', 'tooling'):
            with self.subTest(relative=relative):
                directory = self.root / relative
                moved = self.base / 'moved'
                directory.rename(moved)
                directory.symlink_to(moved, target_is_directory=True)
                try:
                    self.assert_npm_rejected_before_writes()
                finally:
                    directory.unlink()
                    moved.rename(directory)

    def test_npm_manifest_rejects_paths_that_escape_or_hide_runtime_state(self):
        self.npm_fixture()
        original = dict(self.npm_manifest['evidence_files'])
        for name in ('../outside', '/outside', './README.md', 'upstream/../README.md',
                     'upstream//provenance.json', 'upstream\\provenance.json',
                     'C:/outside', '.', 'node_modules/file.js', '.git/config'):
            with self.subTest(name=name):
                self.npm_manifest['evidence_files'] = {**original, name: '0' * 64}
                self.write_npm_manifest()
                self.assert_npm_rejected_before_writes()

    def test_unqualified_npm_distribution_fails_before_destination_creation(self):
        self.npm_fixture()
        for status in (None, 'prototype', 'pending', True):
            with self.subTest(status=status):
                self.npm_manifest['qualification_status'] = status
                self.write_npm_manifest()
                self.assert_npm_rejected_before_writes()

    def test_npm_manifest_requires_schema_hashes_and_both_archives(self):
        self.npm_fixture()
        original = json.dumps(self.npm_manifest)
        variants = []
        for version in (0, 2, True, '1'):
            variants.append({**self.npm_manifest, 'schema_version': version})
        for key in ('distribution', 'npm_distribution'):
            for archive in ('../archive.tgz', 'archive.tgz', 'vendor/nested/archive.tgz', 'vendor/archive.zip'):
                variants.append({**self.npm_manifest, key: {**self.npm_manifest[key], 'archive': archive}})
            variants.append({**self.npm_manifest, key: None})
        variants.append({**self.npm_manifest, 'npm_distribution': self.npm_manifest['distribution']})
        for name in ('package.json', 'package-lock.json', 'audit_upstream_backport.py',
                     'rebuild_distributions.py', 'README.md', 'upstream-release.json',
                     'ci-init/index.js', 'ci-init/package.json',
                     'build-tools/package.json', 'build-tools/package-lock.json'):
            evidence = dict(self.npm_manifest['evidence_files'])
            evidence.pop(name)
            variants.append({**self.npm_manifest, 'evidence_files': evidence})
        for digest in ('invalid', '0' * 63, 'A' * 64, None):
            variants.append({**self.npm_manifest, 'evidence_files': {
                **self.npm_manifest['evidence_files'], 'README.md': digest}})
        for manifest in variants:
            with self.subTest(manifest=manifest):
                self.npm_manifest = manifest
                self.write_npm_manifest()
                self.assert_npm_rejected_before_writes()
        duplicate = original[:-1] + ', "schema_version": 1}'
        (self.npm / 'backport-manifest.json').write_text(duplicate)
        self.assert_npm_rejected_before_writes()

    def _write_publication_profile(self, payload: str | None = None) -> Path:
        profiles_dir = self.root / 'profiles'
        profiles_dir.mkdir(exist_ok=True)
        path = profiles_dir / 'continuous-publication.json'
        text = json.dumps({'schema_version': 1, 'profile_id': 'continuous-publication-v1'}) if payload is None else payload
        path.write_text(text, encoding='utf-8')
        return path

    def test_default_omits_publication_profile_even_when_present(self):
        self._write_publication_profile()
        receipt = create_project(self.root, 'example', self.dest)
        self.assertNotIn('publication_profile', receipt)
        meta = json.loads((self.dest / 'conductor/tracks/bootstrap/metadata.json').read_text(encoding='utf-8'))
        self.assertNotIn('publication_profile', meta)
        plan = (self.dest / 'conductor/tracks/bootstrap/plan.md').read_text(encoding='utf-8')
        self.assertNotIn('continuous-publication-v1', plan)

    def test_opt_in_publication_profile_validates_with_conductor_hooks_on_fixture_and_real_starters(self):
        import conductor_runtime
        import sync_conductor_views

        self._write_publication_profile()
        receipt = create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
        self.assertEqual(receipt['publication_profile'], 'continuous-publication-v1')
        meta = json.loads((self.dest / 'conductor/tracks/bootstrap/metadata.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['publication_profile'], {'profile': 'continuous-publication-v1', 'enabled': True})
        plan = (self.dest / 'conductor/tracks/bootstrap/plan.md').read_text(encoding='utf-8')
        self.assertIn('Qualify optional publication profile (`continuous-publication-v1`)', plan)
        self.assertEqual(conductor_runtime._publication_profile_errors(self.dest, meta['publication_profile']), [])
        audit = sync_conductor_views.audit_conductor(self.dest / 'conductor', use_tracks_md=False, repo_root=self.dest)
        self.assertTrue(audit.ok, audit.findings)
        pub_view = audit.to_dict()['tracks'][0]['publication_profile']
        self.assertEqual(pub_view, {'profile': 'continuous-publication-v1', 'enabled': True})
        self.assertNotIn('receipt_state', pub_view)
        self.assertNotIn('release_authorized', pub_view)

        repo_root = Path(__file__).resolve().parents[1]
        for starter in ('docs', 'typst'):
            with self.subTest(starter=starter):
                starter_dest = self.base / f'real-{starter}'
                starter_receipt = create_project(
                    repo_root,
                    starter,
                    starter_dest,
                    publication_profile='continuous-publication-v1',
                )
                self.assertEqual(starter_receipt['publication_profile'], 'continuous-publication-v1')
                starter_meta = json.loads(
                    (starter_dest / 'conductor/tracks/bootstrap/metadata.json').read_text(encoding='utf-8')
                )
                self.assertEqual(
                    conductor_runtime._publication_profile_errors(starter_dest, starter_meta['publication_profile']),
                    [],
                )
                starter_audit = sync_conductor_views.audit_conductor(
                    starter_dest / 'conductor',
                    use_tracks_md=False,
                    repo_root=starter_dest,
                )
                self.assertTrue(starter_audit.ok, starter_audit.findings)
                starter_pub = starter_audit.to_dict()['tracks'][0]['publication_profile']
                self.assertEqual(starter_pub, {'profile': 'continuous-publication-v1', 'enabled': True})
                self.assertNotIn('receipt_state', starter_pub)
                self.assertNotIn('release_authorized', starter_pub)

    def test_publication_profile_negative_controls_fail_before_writes(self):
        # Missing profiles/continuous-publication.json
        with self.assertRaises((OSError, ValueError)):
            create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
        self.assertFalse(self.dest.exists())

        profile_path = self._write_publication_profile()
        for bad_id in ('unknown-v1', '', '   ', '../evil', 'a/b', 'bad id', '-leading', 123, True):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValueError):
                    create_project(self.root, 'example', self.dest, publication_profile=bad_id)
                self.assertFalse(self.dest.exists())

        for bad_json in (
            '{"schema_version": 1, "profile_id": "continuous-publication-v1", "profile_id": "continuous-publication-v1"}',
            '{"schema_version": 1, "profile_id": "continuous-publication-v1", "extra": NaN}',
            '{"schema_version": 2, "profile_id": "continuous-publication-v1"}',
            '{"schema_version": true, "profile_id": "continuous-publication-v1"}',
        ):
            with self.subTest(bad_json=bad_json):
                profile_path.write_text(bad_json, encoding='utf-8')
                with self.assertRaises(ValueError):
                    create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
                self.assertFalse(self.dest.exists())

        # Hardlink rejection
        valid_json = json.dumps({'schema_version': 1, 'profile_id': 'continuous-publication-v1'})
        external = self.base / 'external-profile.json'
        external.write_text(valid_json, encoding='utf-8')
        profile_path.unlink()
        os.link(external, profile_path)
        try:
            with self.assertRaises(ValueError):
                create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
            self.assertFalse(self.dest.exists())
        finally:
            profile_path.unlink()

        # Symlinked file rejection
        profile_path.symlink_to(external)
        try:
            with self.assertRaises((OSError, ValueError)):
                create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
            self.assertFalse(self.dest.exists())
        finally:
            profile_path.unlink()
            external.unlink()

        # Symlinked profiles/ directory rejection
        profiles_dir = self.root / 'profiles'
        moved = self.base / 'moved-profiles'
        (moved).mkdir()
        (moved / 'continuous-publication.json').write_text(valid_json, encoding='utf-8')
        profiles_dir.rmdir()
        profiles_dir.symlink_to(moved, target_is_directory=True)
        try:
            with self.assertRaises((OSError, ValueError)):
                create_project(self.root, 'example', self.dest, publication_profile='continuous-publication-v1')
            self.assertFalse(self.dest.exists())
        finally:
            profiles_dir.unlink()

    def test_cli_dry_run_with_publication_profile_creates_nothing(self):
        import io
        from contextlib import redirect_stdout
        from create_project import main as cli_main

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            rc = cli_main(['typst', str(self.dest), '--dry-run', '--publication-profile', 'continuous-publication-v1'])
        self.assertEqual(rc, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload['publication_profile'], 'continuous-publication-v1')
        self.assertIs(payload['writes_performed'], False)
        self.assertFalse(self.dest.exists())

        stdout_default = io.StringIO()
        with redirect_stdout(stdout_default):
            rc_default = cli_main(['typst', str(self.dest), '--dry-run'])
        self.assertEqual(rc_default, 0)
        payload_default = json.loads(stdout_default.getvalue())
        self.assertNotIn('publication_profile', payload_default)
        self.assertFalse(self.dest.exists())


if __name__ == '__main__':
    unittest.main()
