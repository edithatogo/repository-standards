import unittest

from pip_dependency_update import LockReviewError, blob, inspect, parse_lock


def pin(name='fixture-widget', version='1.2.3', hashes=('a' * 64,)):
    return (name + '==' + version + ' ' + ' '.join('--hash=sha256:' + h for h in hashes) + '\n').encode()


def compare(old, new):
    return inspect(old, new, before_blob=blob(old), after_blob=blob(new))


class PipDependencyUpdateTests(unittest.TestCase):
    def test_multiline_and_normalized_names(self):
        raw = b'# generated lock\r\n' + pin('Fixture_Widget', hashes=('a'*64, 'b'*64)).replace(b' --hash', b' \\\r\n    --hash')
        self.assertEqual(parse_lock(raw), {'fixture-widget': ('1.2.3', frozenset(('a'*64, 'b'*64)))})

    def test_numeric_changes_are_not_semver_compatibility(self):
        for version, kind in [('1.2.4', 'patch_component'), ('1.3.0', 'minor_component'),
                              ('2.0.0', 'major_component'), ('1.1.0', 'downgrade'), ('1.2.3rc1', 'other')]:
            with self.subTest(version=version):
                result = compare(pin(), pin(version=version, hashes=('b'*64,)))
                self.assertEqual(result['version_changes'][kind], 1)
                self.assertFalse(result['compatibility_verified'])
                self.assertFalse(result['resolution_verified'])
                self.assertFalse(result['automerge_eligible'])
                self.assertFalse(result['write_authorized'])
        self.assertIn('zero_major_change', compare(pin(version='0.1.0'), pin(version='0.2.0', hashes=('b'*64,)))['holds'])

    def test_non_numeric_context_remains_held_even_when_unchanged(self):
        prerelease = pin('second', '1.0rc1', ('c'*64,))
        result = compare(pin() + prerelease, pin(version='1.2.4', hashes=('b'*64,)) + prerelease)
        self.assertEqual(result['version_changes']['patch_component'], 1)
        self.assertIn('non_numeric_version_present', result['holds'])
        self.assertEqual(result['disposition'], 'hold')

    def test_same_version_hash_set_change_is_held(self):
        result = compare(pin(hashes=('a'*64, 'b'*64)), pin(hashes=('b'*64, 'c'*64)))
        self.assertEqual(result['same_version_hash_changes'], 1)
        self.assertEqual(result['hashes_added'], 1)
        self.assertEqual(result['hashes_removed'], 1)
        self.assertIn('same_version_hash_change', result['holds'])

    def test_reused_digest_across_identities_held(self):
        result = compare(pin(), pin(version='1.2.4'))
        self.assertIn('digest_reassigned', result['holds'])
        result = compare(pin(), pin('different'))
        self.assertIn('digest_reassigned', result['holds'])

    def test_added_removed_packages_held(self):
        result = compare(pin(), pin('other', hashes=('b'*64,)))
        self.assertEqual((result['added_packages'], result['removed_packages']), (1,1))
        self.assertIn('package_set_change', result['holds'])

    def test_order_and_comments_do_not_imply_update(self):
        a = pin(hashes=('a'*64,'b'*64)) + pin('second',hashes=('c'*64,))
        b = b'# changed comment\n' + pin('second',hashes=('c'*64,)) + pin(hashes=('b'*64,'a'*64))
        result = compare(a,b)
        self.assertEqual(result['version_change_count'],0)
        self.assertIn('no_dependency_change',result['holds'])

    def test_unsupported_requirements_fail_closed(self):
        for raw in (b'', b'foo==1.0\n', b'-r other.txt\n'+pin(), b'--index-url https://example.invalid\n'+pin(),
                    pin().replace(b'==',b'>='), pin().replace(b'==',b'[extra]=='),
                    pin().replace(b' --hash',b'; python_version > "3" --hash'),
                    pin().replace(b'--hash=sha256:',b'--hash=md5:'), pin()+pin('fixture_widget'),
                    pin(hashes=('a'*64,'a'*64)), pin()+b'\\', b'# comment\\\n'+pin(),
                    b'fixture-widget @ https://example.invalid/file.whl\n', pin().replace(b'\n',b'\x0b')):
            with self.subTest(raw=raw[:25]), self.assertRaises(LockReviewError):
                parse_lock(raw)

    def test_empty_continuation_cannot_introduce_a_requirement(self):
        for raw in (b' \\\n  '+pin(), pin().rstrip()+b' \\\n  \\\n    --hash=sha256:'+b'b'*64+b'\n'):
            with self.subTest(raw=raw[:25]), self.assertRaises(LockReviewError):
                parse_lock(raw)

    def test_blob_identity_required_and_no_names_in_report(self):
        with self.assertRaises(LockReviewError):
            inspect(pin(), pin(), before_blob='0'*40, after_blob=blob(pin()))
        result = compare(pin(), pin(version='1.2.4',hashes=('b'*64,)))
        self.assertNotIn('fixture-widget',repr(result))
        self.assertNotIn('a'*64,repr(result))
        self.assertFalse(result['source_provenance_verified'])
