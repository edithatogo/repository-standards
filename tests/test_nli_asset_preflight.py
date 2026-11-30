import hashlib
import json
import unittest

from nli_asset_preflight import inspect_candidate, fetch_candidate, CANDIDATES, AssetError


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw, usedforsecurity=False).hexdigest()


class AssetPreflightTests(unittest.TestCase):
    def setUp(self):
        self.card = b'---\nlicense: apache-2.0\n---\nSynthetic card\n'
        self.config = json.dumps({'model_type': 'roberta', 'architectures': ['RobertaForSequenceClassification'],
                                  'id2label': {'0': 'contradiction', '1': 'entailment', '2': 'neutral'},
                                  'label2id': {'contradiction': 0, 'entailment': 1, 'neutral': 2}}).encode()
        self.expected = {'id': 'example/nli', 'revision': 'a' * 40, 'model_type': 'roberta',
                         'architecture': 'RobertaForSequenceClassification',
                         'files': {'README.md': (len(self.card), git_blob(self.card), None),
                                   'config.json': (len(self.config), git_blob(self.config), None),
                                   'tokenizer.json': (123, 'b' * 40, None),
                                   'onnx/model_quint8_avx2.onnx': (1000, 'c' * 40, 'd' * 64)}}
        self.meta = {'id': 'example/nli', 'sha': 'a' * 40, 'private': False, 'disabled': False,
                     'gated': False, 'tags': ['license:apache-2.0', 'onnx']}
        self.tree = []
        for path, (size, oid, lfs) in self.expected['files'].items():
            row = {'path': path, 'size': size, 'oid': oid, 'type': 'file'}
            if lfs:
                row['lfs'] = {'size': size, 'oid': lfs}
            self.tree.append(row)

    def inspect(self):
        return inspect_candidate(self.expected, self.meta, self.tree, self.card, self.config)

    def test_metadata_only_result_never_admits(self):
        result = self.inspect()
        self.assertTrue(result['metadata_verified'])
        self.assertFalse(result['weights_downloaded'])
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['licence_approved'])
        self.assertFalse(result['admission_authorized'])
        self.assertEqual(result['model_file_bytes'], 1000)

    def test_wrong_revision_or_access_fails(self):
        for key, value in (('sha', 'e' * 40), ('id', 'other/nli'), ('private', True), ('gated', 'manual'), ('disabled', True)):
            with self.subTest(key=key):
                before = self.meta[key]
                self.meta[key] = value
                with self.assertRaises(AssetError):
                    self.inspect()
                self.meta[key] = before

    def test_missing_duplicate_and_nonfile_rejected(self):
        entry = self.tree.pop()
        with self.assertRaises(AssetError):
            self.inspect()
        self.tree.extend((entry, entry.copy()))
        with self.assertRaises(AssetError):
            self.inspect()
        self.tree.pop()
        entry['type'] = 'directory'
        with self.assertRaises(AssetError):
            self.inspect()

    def test_model_pointer_and_size_must_match(self):
        item = self.tree[-1]
        for field, val in (('oid', 'e' * 64), ('size', 1001)):
            old = item['lfs'][field]
            item['lfs'][field] = val
            with self.subTest(field=field), self.assertRaises(AssetError):
                self.inspect()
            item['lfs'][field] = old

    def test_license_card_and_config_bytes_are_bound(self):
        self.meta['tags'] = ['license:other']
        with self.assertRaises(AssetError):
            self.inspect()
        self.meta['tags'] = ['license:apache-2.0', 'onnx']
        self.card += b'x'
        with self.assertRaises(AssetError):
            self.inspect()
        self.card = self.card[:-1]
        self.config += b' '
        with self.assertRaises(AssetError):
            self.inspect()

    def test_conflicting_licence_declaration_or_label_mapping_fails(self):
        self.card = self.card.replace(b'license: apache-2.0', b'license: other')
        self.expected['files']['README.md'] = (len(self.card), git_blob(self.card), None)
        self.tree[0].update(size=len(self.card), oid=git_blob(self.card))
        with self.assertRaises(AssetError):
            self.inspect()
        self.card = self.card.replace(b'license: other', b'license: apache-2.0')
        self.expected['files']['README.md'] = (len(self.card), git_blob(self.card), None)
        self.tree[0].update(size=len(self.card), oid=git_blob(self.card))
        self.config = self.config.replace(b'"1": "entailment"', b'"1": "neutral"')
        self.expected['files']['config.json'] = (len(self.config), git_blob(self.config), None)
        self.tree[1].update(size=len(self.config), oid=git_blob(self.config))
        with self.assertRaises(AssetError):
            self.inspect()

    def test_fixed_fetch_requests_never_fetch_weights(self):
        calls = []
        def get(url, limit):
            calls.append((url, limit))
            if '/revision/' in url:
                return json.dumps(self.meta).encode()
            if '/tree/' in url:
                return json.dumps(self.tree).encode()
            if url.endswith('/README.md'):
                return self.card
            if url.endswith('/config.json'):
                return self.config
            raise AssertionError(url)
        self.assertTrue(fetch_candidate(self.expected, get)['metadata_verified'])
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(url.startswith('https://huggingface.co/') and limit <= 512 * 1024 for url, limit in calls))
        self.assertTrue(all(not url.endswith('.onnx') and not url.endswith('tokenizer.json') for url, _ in calls))

    def test_crlf_card_preserves_raw_byte_identity(self):
        self.card = self.card.replace(b'\n', b'\r\n')
        self.expected['files']['README.md'] = (len(self.card), git_blob(self.card), None)
        self.tree[0].update(size=len(self.card), oid=git_blob(self.card))
        result = self.inspect()
        self.assertTrue(result['metadata_verified'])
        self.assertEqual(result['small_file_sha256']['README.md'], hashlib.sha256(self.card).hexdigest())
        self.card = self.card.replace(b'\r\n', b'\n')
        with self.assertRaises(AssetError):
            self.inspect()

    def test_curated_weights_within_fixed_budget(self):
        self.assertEqual(len(CANDIDATES), 2)
        for item in CANDIDATES.values():
            self.assertTrue(all(size <= 100_000_000 for size, _, _ in item['files'].values()))


if __name__ == '__main__':
    unittest.main()
