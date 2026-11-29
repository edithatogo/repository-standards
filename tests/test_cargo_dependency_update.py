import unittest
from cargo_dependency_update import blob, review_manifest, review_lock, UpdateError

REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'


def manifest(version='1.2.3', extra=''):
    return ('[dependencies]\nwidget = { version = "'+version+'", default-features = false }\n'+extra).encode()


def lock(version='1.2.3', checksum='a'*64, extra='', source=REGISTRY):
    return ('version = 4\n[[package]]\nname = "fixture"\nversion = "0.1.0"\ndependencies = ["widget"]\n'
            '[[package]]\nname = "widget"\nversion = "'+version+'"\nsource = "'+source+'"\nchecksum = "'+checksum+'"\n'+extra).encode()


def inspect(method, old, new):
    return method(old, new, before_blob=blob(old), after_blob=blob(new))


class DependencyUpdateTests(unittest.TestCase):
    def test_manifest_major_and_minor_are_declared_not_resolved(self):
        for old, new, kind in [('56','60','major'), ('60.1.0','60.2.0','minor'), ('2.0.0','2.0.1','patch'), ('0.8','0.9','zero_major')]:
            with self.subTest(old=old, new=new):
                result = inspect(review_manifest, manifest(old), manifest(new))
                self.assertEqual(result['version_changes'][kind], 1)
                self.assertFalse(result['resolution_verified'])
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['automerge_eligible'])

    def test_manifest_features_and_other_fields_are_not_version_only(self):
        old = manifest()
        for new in [manifest('1.2.4').replace(b'false', b'true'), manifest('1.2.4', '[package]\npublish = false\n'), manifest('1.2.4').replace(b'false', b'0')]:
            with self.subTest(new=new):
                self.assertIn('non_version_change', inspect(review_manifest, old, new)['holds'])

    def test_constraint_operator_arity_and_nonregistry_changes_hold(self):
        for old,new in [('1.2','1.2.1'),('^1.2.3','=1.2.4'),('1.2.3','2.0.0-alpha'),('2.0.0','1.9.0')]:
            with self.subTest(old=old,new=new):
                self.assertTrue(inspect(review_manifest,manifest(old),manifest(new))['holds'])
        old = manifest().replace(b'default-features = false',b'path = "../local"')
        new = old.replace(b'1.2.3',b'1.2.4')
        self.assertIn('non_registry_version_change',inspect(review_manifest,old,new)['holds'])

    def test_workspace_and_target_version_slots(self):
        old=b'[workspace.dependencies]\nwidget="1.2.3"\n[target."cfg(unix)".dev-dependencies]\nother="2.3.4"\n'
        new=old.replace(b'1.2.3',b'1.2.4').replace(b'2.3.4',b'2.4.0')
        report=inspect(review_manifest,old,new)
        self.assertEqual(report['version_changes']['patch'],1)
        self.assertEqual(report['version_changes']['minor'],1)
        self.assertNotIn('non_version_change',report['holds'])

    def test_lock_version_and_resolution_edge_counts(self):
        report=inspect(review_lock,lock(),lock('1.2.4',checksum='b'*64))
        self.assertEqual(report['version_changes']['patch'],1)
        self.assertEqual(report['removed_package_identities'],1)
        self.assertEqual(report['added_package_identities'],1)
        self.assertEqual(report['removed_resolution_edges'],1)
        self.assertEqual(report['added_resolution_edges'],1)
        self.assertFalse(report['resolution_verified'])
        self.assertFalse(report['automerge_eligible'])

    def test_same_version_checksum_substitution_and_source_change_hold(self):
        self.assertIn('same_identity_checksum_change',inspect(review_lock,lock(),lock(checksum='b'*64))['holds'])
        self.assertIn('source_change',inspect(review_lock,lock(),lock(source='registry+https://example.invalid/index'))['holds'])

    def test_unmatched_and_ambiguous_identities_are_held(self):
        extra='[[package]]\nname = "another"\nversion = "1.0.0"\nsource = "'+REGISTRY+'"\nchecksum = "'+'c'*64+'"\n'
        self.assertIn('unmatched_packages',inspect(review_lock,lock(),lock(extra=extra))['holds'])
        old=lock().replace(b'dependencies = ["widget"]',b'dependencies = ["widget 1.2.3"]')
        new=old.replace(b'1.2.3',b'1.2.4') + ('[[package]]\nname="widget"\nversion="2.0.0"\nsource="'+REGISTRY+'"\nchecksum="'+'c'*64+'"\n').encode()
        self.assertIn('ambiguous_package_transition',inspect(review_lock,old,new)['holds'])

    def test_invalid_graph_blob_and_unsupported_lock_metadata_refused(self):
        for raw in [lock().replace(b'"widget"]',b'"absent"]'), lock().replace(b'version = 4',b'version = 3\nunknown = true'), lock().replace(b'a'*64,b'no'),
                    lock().replace(b'"widget"]',b'"widget", "widget"]'),
                    lock(source='git+https://example.invalid/repo#abcdef')]:
            with self.subTest(raw=raw),self.assertRaises(UpdateError):
                inspect(review_lock,lock(),raw)
        with self.assertRaises(UpdateError):
            review_manifest(manifest(),manifest('1.2.4'),before_blob='a'*40,after_blob=blob(manifest('1.2.4')))

    def test_reports_omit_package_names_sources_and_paths(self):
        report=inspect(review_lock,lock(),lock('2.0.0'))
        self.assertNotIn('widget',repr(report))
        self.assertNotIn(REGISTRY,repr(report))
        self.assertIn('major_version_change',report['holds'])
