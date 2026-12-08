import hashlib
import unittest

from document_alignment import assess_release_card


def oid(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data,
                        usedforsecurity=False).hexdigest()


def card(release='old-release'):
    return ("# Example\n\n## Release inventory\n\n"
            "| Release | Registered artifacts | Layer and scope |\n"
            "| --- | --- | --- |\n"
            f"| `{release}` | table | metadata |\n"
            "| `gold/experiments/` | results | evidence |\n\n"
            "## History\n\nThe old-release originally had 29 accessions.\n").encode()


def snapshot(data):
    return {'repository_id': 42, 'github_revision': '1'*40,
            'hub_repository': 'example/atlas', 'hub_revision': '2'*40,
            'policy_revision': '3'*40, 'release_id': 'new-release',
            'github_manifest_oid': '4'*40, 'hub_manifest_oid': '4'*40,
            'card_oid': oid(data), 'current': True, 'objects_verified': True}


class DocumentAlignmentTests(unittest.TestCase):
    def test_missing_current_release_preserves_history(self):
        data = card()
        before = data[:]
        result = assess_release_card(snapshot(data), data)
        self.assertEqual(result['status'], 'document_gap')
        self.assertEqual(result['route'], 'deterministic_proposal')
        self.assertEqual(data, before)
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['inference_authorized'])
        self.assertFalse(result['source_authenticated'])
        self.assertNotIn('29 accessions', str(result))

    def test_aligned_current_release(self):
        data = card('new-release')
        self.assertEqual(assess_release_card(snapshot(data), data)['status'], 'aligned')

    def test_holds_precede_document_review(self):
        data = card()
        for changes, status in (({'current': False}, 'hold_stale_snapshot'),
                                ({'objects_verified': None}, 'hold_inventory_unverified'),
                                ({'objects_verified': False}, 'hold_inventory_unverified'),
                                ({'hub_manifest_oid': '5'*40}, 'hold_manifest_disagreement'),
                                ({'card_oid': '6'*40}, 'hold_card_identity')):
            with self.subTest(changes=changes):
                result = assess_release_card({**snapshot(data), **changes}, data)
                self.assertEqual(result['status'], status)
                self.assertEqual(result['route'], 'hold')

    def test_ambiguous_table_is_not_a_drift_claim(self):
        for data in (b'# README\nNo inventory\n', card().replace(b'## History', b'## Release inventory'),
                     card().replace(b'| `gold/experiments/`', b'| `old-release`')):
            with self.subTest(data=data):
                result = assess_release_card(snapshot(data), data)
                self.assertEqual(result['status'], 'semantic_review_required')
                self.assertEqual(result['route'], 'local_agent_candidate')
                self.assertFalse(result['inference_authorized'])

    def test_fingerprint_is_revision_bound(self):
        data = card()
        s = snapshot(data)
        a = assess_release_card(s, data)
        self.assertEqual(a, assess_release_card(s, data))
        self.assertNotEqual(a['fingerprint'], assess_release_card({**s, 'hub_revision': '7'*40}, data)['fingerprint'])
        self.assertNotEqual(a['fingerprint'], assess_release_card({**s, 'policy_revision': '8'*40}, data)['fingerprint'])

    def test_invalid_input_is_rejected(self):
        data = card()
        for changes in ({'repository_id': True}, {'release_id': '../bad'},
                        {'hub_revision': 'main'}, {'objects_verified': 1}, {'current': 'true'},
                        {'extra': 'untrusted'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                assess_release_card({**snapshot(data), **changes}, data)
        with self.assertRaises(ValueError):
            assess_release_card(snapshot(data), b'x' * 131073)

    def test_embedded_inventory_is_never_a_deterministic_finding(self):
        for release in ('new-release', 'old-release'):
            for opening, closing in (
                    (b'```markdown\n', b'```\n'),
                    (b'  ~~~~md\n', b'  ~~~~\n'),
                    (b'```\n', b''),
                    (b'<!--\n', b'-->\n'),
                    (b'<pre>\n', b'</pre>\n')):
                with self.subTest(release=release, opening=opening):
                    data = opening + card(release) + closing
                    result = assess_release_card(snapshot(data), data)
                    self.assertEqual(result['status'], 'semantic_review_required')
                    self.assertEqual(result['route'], 'local_agent_candidate')
                    self.assertFalse(result['inference_authorized'])
                    self.assertFalse(result['write_authorized'])

    def test_literal_heading_does_not_admit_a_hidden_table(self):
        for opening, closing in ((b'```md\n', b'```\n'), (b'<!--\n', b'-->\n')):
            data = card('new-release').replace(
                b'| Release |', opening + b'| Release |', 1).replace(
                b'\n\n## History', b'\n\n' + closing + b'\n## History', 1)
            with self.subTest(opening=opening):
                result = assess_release_card(snapshot(data), data)
                self.assertEqual(result['status'], 'semantic_review_required')
                self.assertFalse(result['write_authorized'])

    def test_later_example_does_not_invalidate_plain_current_inventory(self):
        data = card('new-release') + b'\n```text\nHistorical example only.\n```\n'
        self.assertEqual(assess_release_card(snapshot(data), data)['status'], 'aligned')
