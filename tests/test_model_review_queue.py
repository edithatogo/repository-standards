import unittest
from datetime import datetime, timezone

from model_review_queue import local_review_queue, free_router_review

START = datetime(2026, 12, 4, 11, tzinfo=timezone.utc)
END = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
ROLES = ('coding', 'reasoning', 'privacy_detection', 'ci_diagnosis')
LIGHTNING = 'nvidia/nemotron-3.5-lightning:free'
ERNIE = 'baidu/ernie-5.5-flash-preview:free'


def candidate(name, pipeline='feature-extraction', holds=(), count=100_000_000, modified='2026-12-04T10:00:00+00:00'):
    return dict(id=name, revision='a'*40, pipeline_tag=pipeline, screening_holds=list(holds),
                parameter_count_hint=count, format_hints=['onnx'], last_modified=modified)


def free_fixture():
    return {'schema_version': 1, 'observed_at': '2026-12-04T11:30:00+00:00',
            'all_catalogues_eligible': True, 'inference_authorized': False,
            'providers': {'openrouter': {'status': 'observed', 'model_count': 20,
                                         'virtual_router_price_zero': True,
                                         'free_candidates': sorted([LIGHTNING, ERNIE, 'example/new:free'])},
                          'kilo': {'status': 'observed', 'model_count': 10,
                                   'virtual_router_price_zero': True, 'free_candidates': [LIGHTNING]}}}


class QueueTests(unittest.TestCase):
    def test_local_curated_and_discovery_are_separate(self):
        qwen = 'Qwen/Qwen3-Embedding-0.6B'
        granite = 'ibm-granite/granite-embedding-97m-multilingual-r2'
        rows = [candidate(qwen), candidate(granite), candidate('z/large', count=2_000_000_000),
                candidate('x/unrelated', pipeline='text-generation'),
                candidate('a/cheap', count=20_000_000), candidate('b/held', holds=['license_review']),
                candidate('not-namespaced', count=10_000_000)]
        seeds = {'embedding_qwen': (qwen, ('embedding',), None)}
        result = local_review_queue('embedding', rows, seeds, {'embedding_qwen': {'status': 'observed'}})
        self.assertEqual([x['id'] for x in result['comparators']], [qwen, granite])
        self.assertEqual(result['discovery_lead']['id'], 'a/cheap')
        self.assertEqual(result['discovery_lead']['status'], 'hold_role_review')
        self.assertFalse(result['evaluation_authorized'])
        self.assertFalse(result['quality_ranked'])

    def test_pinned_revision_drift_is_explicit_and_not_replaced_by_lead(self):
        name = 'cross-encoder/nli-MiniLM2-L6-H768'
        seeds = {'nli_experimental': (name, ('nli',), 'b'*40)}
        rows = [candidate(name, 'zero-shot-classification')]
        result = local_review_queue('nli', rows, seeds, {'nli_experimental': {'status': 'revision_changed'}})
        self.assertEqual(result['comparators'][0]['status'], 'hold_revision_changed')
        self.assertIsNone(result['discovery_lead'])
        self.assertFalse(result['evaluation_authorized'])

    def test_unobserved_curated_candidate_is_explicit(self):
        name = 'Qwen/Qwen3-Embedding-0.6B'
        seeds = {'embedding_qwen': (name, ('embedding',), None)}
        result = local_review_queue('embedding', [], seeds, {'embedding_qwen': {'status': 'access_excluded'}})
        self.assertEqual(result['unobserved_comparators'][0], {'id': name, 'status': 'access_excluded'})
        self.assertEqual(result['comparators'], [])

    def test_all_declared_decision_trials_survive_queue_and_missing_observations(self):
        from model_catalogue_watch import SEEDS
        assigned = {key: value for key, value in SEEDS.items() if 'decision' in value[1]}
        requested = {'baselabs/mammoth-1', 'baselabs/elephant-1',
                     'nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16'}
        self.assertTrue(requested <= {value[0] for value in assigned.values()})
        observations, rows = {}, []
        for label, (name, _, pin) in assigned.items():
            row = candidate(name, 'zero-shot-classification', holds=['license_review'])
            row['revision'] = pin or row['revision']
            rows.append(row)
            observations[label] = {'status': 'same_revision' if pin else 'observed'}
        queue = local_review_queue('decision', rows, SEEDS, observations)
        self.assertEqual({row['id'] for row in queue['comparators']}, {v[0] for v in assigned.values()})
        self.assertTrue(all(row['status'] == 'hold_screening' for row in queue['comparators']))
        self.assertFalse(queue['evaluation_authorized'])

        for item in observations.values():
            item['status'] = 'unavailable'
        missing = local_review_queue('decision', [], SEEDS, observations)
        self.assertEqual({row['id'] for row in missing['unobserved_comparators']},
                         {v[0] for v in assigned.values()})
        self.assertFalse(missing['evaluation_authorized'])

    def test_no_unreviewed_graph_or_world_candidates(self):
        result = local_review_queue('world', [candidate('x/world', 'text-generation')], {}, {})
        self.assertEqual(result['comparators'], [])
        self.assertIsNone(result['discovery_lead'])

    def test_hosted_roles_observe_both_providers_without_promoting(self):
        result = free_router_review(free_fixture(), started=START, uploaded=END, roles=ROLES)
        coding = result['role_comparators']['coding']
        self.assertEqual(coding[0]['id'], LIGHTNING)
        self.assertEqual(coding[0]['advertised_free_on'], ['openrouter', 'kilo'])
        self.assertEqual(coding[1]['advertised_free_on'], ['openrouter'])
        self.assertEqual(result['role_comparators']['privacy_detection'], [])
        self.assertEqual(result['providers']['openrouter']['unclassified_candidates'], ['example/new:free'])
        self.assertFalse(result['inference_authorized'])
        self.assertFalse(result['quality_ranked'])

    def test_partial_and_repriced_provider_stays_observation_only(self):
        data = free_fixture()
        data['providers']['kilo'] = {'status': 'unavailable'}
        data['providers']['openrouter']['virtual_router_price_zero'] = False
        data['all_catalogues_eligible'] = False
        result = free_router_review(data, started=START, uploaded=END, roles=ROLES)
        self.assertEqual(result['status'], 'partial_or_ineligible')
        self.assertEqual(result['role_comparators']['coding'][0]['advertised_free_on'], ['openrouter'])
        self.assertFalse(result['inference_authorized'])

    def test_each_unavailable_provider_is_held_with_other_provider_eligible(self):
        for provider in ('openrouter', 'kilo'):
            for status in ('unavailable', 'invalid_catalogue'):
                with self.subTest(provider=provider, status=status):
                    data = free_fixture()
                    data['providers'][provider] = {'status': status}
                    data['all_catalogues_eligible'] = False
                    result = free_router_review(data, started=START, uploaded=END, roles=ROLES)
                    self.assertEqual(result['status'], 'partial_or_ineligible')
                    self.assertEqual(result['providers'][provider], {'status': status})
                    self.assertFalse(result['inference_authorized'])

    def test_forged_ambiguous_or_outside_window_report_is_refused(self):
        for mode in ('authority', 'aggregate', 'duplicate', 'paid', 'bool', 'unknown_status', 'window', 'count', 'schema'):
            with self.subTest(mode=mode):
                data = free_fixture()
                p = data['providers']['openrouter']
                if mode == 'authority':
                    data['inference_authorized'] = True
                elif mode == 'aggregate':
                    data['all_catalogues_eligible'] = False
                elif mode == 'duplicate':
                    p['free_candidates'] = [LIGHTNING, LIGHTNING]
                elif mode == 'paid':
                    p['free_candidates'] = ['org/paid']
                elif mode == 'bool':
                    p['virtual_router_price_zero'] = 1
                elif mode == 'unknown_status':
                    data['providers']['kilo'] = {'status': 'unknown'}
                elif mode == 'window':
                    data['observed_at'] = '2026-12-03T11:00:00Z'
                elif mode == 'count':
                    p['model_count'] = 1
                else:
                    data['schema_version'] = True
                with self.assertRaisesRegex(ValueError, 'invalid_free_catalogue'):
                    free_router_review(data, started=START, uploaded=END, roles=ROLES)
