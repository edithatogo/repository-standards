"""Fixed npm regeneration evidence and independent frozen-install acceptance."""
import copy
import hashlib
import io
import json
import tarfile
import unittest

import merge_conflict_npm_canary as npm


class NpmFixtureTests(unittest.TestCase):
    def test_fixture_bytes_are_deterministic_and_bound_to_flat_git_tree(self):
        first = npm.build_snapshot()
        self.assertEqual(first, npm.build_snapshot())
        self.assertEqual(set(first['files']), set(npm.FILES))
        tree = bytearray()
        for name, raw in sorted(first['contents'].items()):
            oid = npm.git_oid('blob', raw)
            self.assertEqual(first['files'][name], {'blob': oid, 'bytes': len(raw),
                                                   'sha256': hashlib.sha256(raw).hexdigest()})
            tree.extend(b'100644 ' + name.encode('ascii') + b'\0' + bytes.fromhex(oid))
        self.assertEqual(first['tree_sha'], npm.git_oid('tree', tree))

    def test_fixed_dependency_and_lifecycle_trap_inventory(self):
        files = npm.build_snapshot()['contents']
        for version, manifest in [('1.0.0', 'before.json'), ('2.0.0', 'after.json')]:
            name = f'fixture-alpha-{version}.tgz'
            self.assertEqual(json.loads(files[manifest])['dependencies'], {'fixture-alpha': f'file:{name}'})
            with tarfile.open(fileobj=io.BytesIO(files[name]), mode='r:gz') as archive:
                self.assertEqual(archive.getnames(), ['package/package.json', 'package/index.cjs'])
                package = json.loads(archive.extractfile('package/package.json').read())
                self.assertEqual(package['version'], version)
                self.assertIn('lifecycle-ran', package['scripts']['install'])
                self.assertTrue(all(entry.isfile() for entry in archive.getmembers()))

    def observed(self):
        snapshot = npm.build_snapshot()
        return {'tree_sha': snapshot['tree_sha'], 'checks': dict.fromkeys(npm.CHECKS, True),
                'controls': dict.fromkeys(npm.CONTROLS, True), 'runtime_image': npm.IMAGE,
                'runtime_image_id': 'sha256:' + 'a' * 64,
                'container_configuration_verified': True, 'container_removed': True,
                'toolchain': {'node': 'v24.2.0', 'npm': '11.4.1'},
                'lockfile_sha256': 'b' * 64}

    def test_actual_outcome_requires_all_checks_and_controls(self):
        observed = self.observed()
        self.assertTrue(npm.qualify_outcome(observed, npm.build_snapshot()['tree_sha']))
        for group in ('checks', 'controls'):
            for key in observed[group]:
                for value in (False, 1, None):
                    mutant = copy.deepcopy(observed)
                    mutant[group][key] = value
                    self.assertFalse(npm.qualify_outcome(mutant, observed['tree_sha']))
            mutant = copy.deepcopy(observed)
            mutant[group].pop(next(iter(mutant[group])))
            self.assertFalse(npm.qualify_outcome(mutant, observed['tree_sha']))

    def test_wrong_image_version_tree_cleanup_and_lock_identity_are_not_success(self):
        observed = self.observed()
        for key, value in [('tree_sha', 'e' * 40), ('runtime_image', 'node:latest'),
                           ('runtime_image_id', 'node:latest'), ('container_removed', False),
                           ('container_configuration_verified', 1), ('lockfile_sha256', 'unverified'),
                           ('toolchain', {'node': 'v22.0.0', 'npm': '10.1.0'}),
                           ('toolchain', {'node': 'v24.2.0', 'npm': 'unknown'})]:
            self.assertFalse(npm.qualify_outcome({**observed, key: value}, observed['tree_sha']))


if __name__ == '__main__':
    unittest.main()
