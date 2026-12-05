import json
import unittest

from decision_asset_preflight import (AssetError, MODEL_ID, REVISION, Q4, Q8, ARCHIVE,
                                      RELEASE_URL, load_pins, inspect_model, inspect_runtime,
                                      observe)


def metadata():
    return {'id': 'LiquidAI/d1-2B-GGUF', 'sha': '4a181094d1b6addfaa3a0956f78e7ab2aa406a0c',
            'private': False, 'gated': False, 'disabled': False,
            'tags': ['gguf', 'decision-model', 'license:other', 'llama.cpp']}


def tree():
    pins = load_pins()
    return [
        {'type': 'file', 'path': Q4, 'oid': '00156aa0184e1c1df7136b422813bf672cf718ac',
         'size': 1049617728, 'lfs': {'oid': pins[Q4], 'size': 1049617728}},
        {'type': 'file', 'path': Q8, 'oid': '49f77dd184a0e5e1261eaba0e839770c4aaa3989',
         'size': 1846240576, 'lfs': {'oid': 'a' * 64, 'size': 1846240576}},
        {'type': 'file', 'path': 'README.md', 'oid': '78b682fba047d7c95f0f7a5990a88c58bbe2014e',
         'size': 6994},
        {'type': 'file', 'path': 'LICENSE', 'oid': '25e731c697c4fe4c52ee654cedf7106a827748d2',
         'size': 10574},
    ]


def release():
    return {'tag_name': 'b11960', 'draft': False, 'assets': [
        {'name': ARCHIVE, 'state': 'uploaded', 'size': 20000000,
         'browser_download_url': 'https://github.com/ggml-org/llama.cpp/releases/download/b11960/' + ARCHIVE,
         'digest': 'sha256:' + load_pins()[ARCHIVE]},
    ]}


class DecisionAssetPreflightTests(unittest.TestCase):
    def test_exact_weight_metadata_does_not_imply_execution(self):
        result = inspect_model(metadata(), tree())
        self.assertEqual(result['model_id'], MODEL_ID)
        self.assertEqual(result['revision'], REVISION)
        self.assertEqual(result['q4']['bytes'], 1049617728)
        self.assertEqual(result['q4']['sha256'], load_pins()[Q4])
        self.assertEqual(result['q8']['sha256'], 'a' * 64)
        self.assertFalse(result['q8']['independent_pin_verified'])
        self.assertFalse(result['weights_downloaded'])
        self.assertFalse(result['licence_approved'])
        self.assertFalse(result['inference_authorized'])

    def test_model_access_and_format_are_fail_closed(self):
        for key, value in [('sha', 'main'), ('id', 'other/model'), ('gated', 'manual'),
                           ('private', True), ('disabled', None), ('disabled', True),
                           ('disabled', 0), ('tags', ['gguf', 'license:mit']),
                           ('tags', ['gguf', 'license:other', 'custom_code'])]:
            bad = metadata()
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(AssetError):
                inspect_model(bad, tree())

    def test_weight_pointer_and_small_document_identity_are_checked(self):
        for field, value in [('size', True), ('size', '1049617728'), ('size', 42),
                             ('oid', 'f' * 40),
                             ('lfs', {'oid': 'f' * 64, 'size': 1049617728}),
                             ('lfs', {'oid': load_pins()[Q4], 'size': 42})]:
            bad = tree()
            bad[0][field] = value
            with self.subTest(field=field), self.assertRaises(AssetError):
                inspect_model(metadata(), bad)
        for bad in (tree() + [tree()[0]], tree()[1:],
                    tree()[:-1], [*tree()[:2], dict(tree()[2], oid='f' * 40), tree()[3]]):
            with self.assertRaises(AssetError):
                inspect_model(metadata(), bad)

    def test_runtime_metadata_requires_exact_release_asset_and_digest(self):
        result = inspect_runtime(release())
        self.assertEqual(result['sha256'], load_pins()[ARCHIVE])
        self.assertFalse(result['archive_downloaded'])
        self.assertFalse(result['runtime_qualified'])
        for field, value in [('digest', None), ('digest', 'sha256:' + 'f' * 64),
                             ('size', 50000001), ('state', 'new'),
                             ('browser_download_url', 'https://example.invalid/archive')]:
            bad = release()
            bad['assets'][0][field] = value
            with self.subTest(field=field), self.assertRaises(AssetError):
                inspect_runtime(bad)
        for bad in (dict(release(), tag_name='latest'), dict(release(), draft=True),
                    dict(release(), assets=release()['assets'] * 2)):
            with self.assertRaises(AssetError):
                inspect_runtime(bad)

    def test_observer_retains_independent_runtime_result_on_hub_failure(self):
        calls = []
        def hub(url, limit):
            calls.append(url)
            if '/revision/' in url:
                return json.dumps(metadata()).encode()
            if '/tree/' in url:
                return json.dumps(tree()).encode()
            # The exact pinned licence/card bytes cannot be substituted.
            return b'not the expected public source'

        github_calls = []

        def github(url, limit):
            github_calls.append(url)
            return json.dumps(release()).encode()

        report = observe(hub, github, revision='b' * 40)
        self.assertFalse(report['metadata_verified'])
        self.assertFalse(report['model']['metadata_verified'])
        self.assertTrue(report['runtime']['metadata_verified'])
        self.assertFalse(report['model_executed'])
        self.assertFalse(report['download_authorized'])
        self.assertFalse(report['write_authorized'])
        self.assertEqual(github_calls, [RELEASE_URL])
        self.assertTrue(all(url.startswith('https://huggingface.co/') for url in calls))
        self.assertTrue(all(REVISION in url for url in calls))
        self.assertFalse(any('/resolve/' in url for url in calls))

    def test_both_provider_failures_do_not_become_success(self):
        def unavailable(*args):
            raise AssetError('provider_unavailable')

        report = observe(unavailable, unavailable, revision='b' * 40)
        self.assertFalse(report['metadata_verified'])
        self.assertFalse(report['model']['metadata_verified'])
        self.assertFalse(report['runtime']['metadata_verified'])
        self.assertFalse(report['promotion_authorized'])
        self.assertEqual(report['model']['reason'], 'provider_unavailable')
        self.assertEqual(report['runtime']['reason'], 'provider_unavailable')
        with self.assertRaises(AssetError):
            observe(unavailable, unavailable, revision='main')


    def test_unknown_transport_error_text_is_not_retained(self):
        def unavailable(*args):
            raise AssetError('untrusted response detail')

        report = observe(unavailable, unavailable, revision='b' * 40)
        self.assertEqual(report['model']['reason'], 'model_metadata_or_source_unverified')
        self.assertEqual(report['runtime']['reason'], 'runtime_metadata_unverified')
        self.assertNotIn('untrusted response detail', json.dumps(report))


if __name__ == '__main__':
    unittest.main()
