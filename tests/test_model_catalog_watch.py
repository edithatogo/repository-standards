import io
import json
import unittest
from unittest.mock import patch

from model_catalog_watch import (ROLES, LIMIT, MAX_BYTES, CatalogError, catalog, normalize,
                                 read_catalog, request_url)

REV = 'a' * 40
NOW = '2026-11-29T07:00:00Z'


def item(model='org/model', **changes):
    return dict({'id': model, 'sha': REV, 'private': False, 'gated': False,
                 'disabled': False, 'createdAt': '2026-10-01T00:00:00.000Z',
                 'lastModified': '2026-11-01T00:00:00.000Z',
                 'tags': ['license:apache-2.0', 'onnx'],
                 'pipeline_tag': 'text-classification',
                 'safetensors': {'total': 100000000}}, **changes)


class ModelCatalogTests(unittest.TestCase):
    def test_public_metadata_is_not_qualification(self):
        x = normalize(item())
        self.assertEqual(x['model_id'], 'org/model')
        self.assertEqual(x['revision'], REV)
        self.assertEqual(x['license_tags'], ['apache-2.0'])
        self.assertEqual(x['parameter_count_hint'], 100000000)
        self.assertEqual(x['formats'], ['onnx'])
        self.assertEqual(x['admission'], 'requires_review')

    def test_restricted_or_unknown_license_is_held(self):
        for tags in (['license:cc-by-nc-4.0', 'onnx'], [],
                     ['license:apache-2.0', 'license:other', 'onnx'],
                     ['license:apache-2.0', 'onnx', 'custom_code']):
            with self.subTest(tags=tags):
                self.assertEqual(normalize(item(tags=tags))['admission'], 'held')

    def test_gated_private_disabled_unknown_or_malformed_identity_refused(self):
        for x in (item(private=True), item(gated='auto'), item(disabled=True),
                  item(private=None), item(gated=None), item(disabled=None),
                  item(model='org/../private'), item(sha='main'), item(model='org/<script>')):
            with self.subTest(x=x), self.assertRaises(CatalogError):
                normalize(x)

    def test_untrusted_fields_not_published(self):
        x = normalize(item(cardData={'text': 'secret text'}, tags=['license:mit', 'gguf', '<script>'],
                           safetensors={'total': True}, pipeline_tag='bad <text>'))
        self.assertIsNone(x['parameter_count_hint'])
        self.assertIsNone(x['pipeline_tag'])
        self.assertNotIn('secret text', repr(x))
        self.assertNotIn('<script>', repr(x))

    def test_missing_format_and_size_are_not_admission(self):
        x = normalize(item(tags=['license:mit'], safetensors=None))
        self.assertEqual(x['admission'], 'held')
        self.assertIsNone(x['parameter_count_hint'])
        self.assertIn('format_unobserved', x['holds'])

    def test_fixed_endpoint_and_bounded_searches(self):
        url = request_url('search', ('embedding', 'createdAt'))
        self.assertTrue(url.startswith('https://huggingface.co/api/models?'))
        self.assertIn('limit=' + str(LIMIT), url)
        for kind, value in [('search', ('not-a-query', 'createdAt')),
                            ('search', ('embedding', 'arbitrary')),
                            ('seed', 'https://example.org/model'), ('seed', 'unknown/model')]:
            with self.assertRaises(CatalogError):
                request_url(kind, value)

    def test_all_roles_and_baselines_reported_without_execution(self):
        def get(kind, value):
            return item(value) if kind == 'seed' else [item()]
        result = catalog(get, revision=REV, observed_at=NOW)
        self.assertEqual(set(result['roles']), set(ROLES))
        self.assertTrue(result['query_coverage_complete'])
        self.assertFalse(result['global_catalog_complete'])
        self.assertFalse(result['benchmarks_executed'])
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['roles']['nli']['incumbent_state'], 'experimental_held')
        self.assertEqual(result['roles']['embedding']['incumbent_state'], 'deterministic_only')
        self.assertTrue(all(v['baseline'] and v['benchmark'] for v in result['roles'].values()))

    def test_duplicate_search_results_deduplicated_across_queries(self):
        result = catalog(lambda k, v: item(v) if k == 'seed' else [item()],
                         revision=REV, observed_at=NOW)
        rows = result['roles']['embedding']['candidates']
        self.assertEqual(sum(v['model_id'] == 'org/model' for v in rows), 1)

    def test_revision_drift_never_uses_stale_metadata(self):
        def get(kind, value):
            if kind == 'seed':
                return item(value)
            return [item(sha=REV if value[1] == 'createdAt' else 'b' * 40)]
        result = catalog(get, revision=REV, observed_at=NOW)
        self.assertFalse(result['query_coverage_complete'])
        self.assertNotIn('org/model', [v['model_id'] for v in result['roles']['embedding']['candidates']])

    def test_incomplete_listing_never_green_and_neighbors_retained(self):
        def get(kind, value):
            if kind == 'search' and value == ('embedding', 'createdAt'):
                raise CatalogError('provider_unavailable')
            return item(value) if kind == 'seed' else [item()]
        result = catalog(get, revision=REV, observed_at=NOW)
        self.assertFalse(result['query_coverage_complete'])
        self.assertFalse(result['roles']['embedding']['query_coverage_complete'])
        self.assertTrue(result['roles']['reranking']['query_coverage_complete'])

    def test_invalid_search_batch_is_not_success(self):
        for bad in ([item()] * (LIMIT + 1), [item(private=True)], {}, [item(), item()]):
            with self.subTest(bad=bad):
                result = catalog(lambda k, v: item(v) if k == 'seed' else bad,
                                 revision=REV, observed_at=NOW)
                self.assertFalse(result['query_coverage_complete'])

    def test_incumbent_pin_drift_visible_but_not_promoted(self):
        result = catalog(lambda k, v: item(v) if k == 'seed' else [],
                         revision=REV, observed_at=NOW)
        self.assertEqual(result['roles']['nli']['incumbent_catalog_state'], 'revision_changed')
        self.assertFalse(result['promotion_authorized'])

    def test_mismatched_seed_response_refused(self):
        result = catalog(lambda k, v: item('org/other') if k == 'seed' else [],
                         revision=REV, observed_at=NOW)
        self.assertFalse(result['query_coverage_complete'])
        self.assertEqual(result['roles']['nli']['incumbent_catalog_state'], 'unavailable')

    def test_invalid_report_context_refused(self):
        for revision, timestamp in [('main', NOW), (REV, '2026-02-30T00:00:00Z'), (REV, 'yesterday')]:
            with self.assertRaises(CatalogError):
                catalog(lambda *_: [], revision=revision, observed_at=timestamp)

    def test_transport_is_credential_free_and_bounded(self):
        with patch('model_catalog_watch.urllib.request.build_opener') as build:
            build.return_value.open.return_value = io.BytesIO(json.dumps(item()).encode())
            self.assertEqual(read_catalog('seed', 'Qwen/Qwen3-Embedding-0.6B')['sha'], REV)
            request = build.return_value.open.call_args.args[0]
            self.assertNotIn('Authorization', request.headers)
            self.assertTrue(request.full_url.startswith('https://huggingface.co/api/models/'))
            self.assertEqual(build.return_value.open.call_args.kwargs['timeout'], 10)
            self.assertEqual(build.call_args.args[0].proxies, {})
            build.return_value.open.return_value = io.BytesIO(b'x' * (MAX_BYTES + 1))
            with self.assertRaisesRegex(CatalogError, 'provider_response_budget'):
                read_catalog('seed', 'Qwen/Qwen3-Embedding-0.6B')

    def test_duplicate_json_keys_and_nonfinite_values_refused(self):
        with patch('model_catalog_watch.urllib.request.build_opener') as build:
            for raw in (b'{"id":1,"id":2}', b'{"id":NaN}'):
                build.return_value.open.return_value = io.BytesIO(raw)
                with self.assertRaises(CatalogError):
                    read_catalog('seed', 'Qwen/Qwen3-Embedding-0.6B')
