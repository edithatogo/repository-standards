import json
import unittest

from model_candidate_review import ROLE_METRICS
from model_catalogue_watch import QUERIES, catalogue, parse_page


def row(name='org/model', sha='a' * 40):
    return {'id': name, 'sha': sha, 'private': False, 'gated': False,
            'disabled': False, 'tags': ['license:apache-2.0', 'safetensors'],
            'createdAt': '2026-11-01T00:00:00.000Z',
            'lastModified': '2026-11-02T00:00:00.000Z'}


class CatalogueTests(unittest.TestCase):
    def test_roles_and_query_modes(self):
        self.assertEqual(set(QUERIES), set(ROLE_METRICS))
        self.assertEqual(len(QUERIES), 14)
        seen = []
        def fetch(query, order):
            seen.append((query, order))
            return json.dumps([row()]).encode()
        report = catalogue(fetch)
        self.assertEqual(len(seen), 3 * len(QUERIES))
        self.assertEqual({order for _, order in seen}, {'createdAt', 'lastModified', 'trendingScore'})
        self.assertTrue(report['all_queries_observed'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['inference_authorized'])
        self.assertFalse(report['catalogue_complete'])
        self.assertEqual(len(report['roles']['coding']['candidates']), 1)

    def test_candidate_never_qualified_by_metadata(self):
        candidate = parse_page(json.dumps([row()]).encode())[0]
        self.assertEqual(candidate['revision'], 'a' * 40)
        self.assertEqual(candidate['declared_licenses'], ['apache-2.0'])
        self.assertEqual(candidate['status'], 'unqualified')

    def test_gated_private_disabled_excluded(self):
        for key in ('private', 'gated', 'disabled'):
            bad = row()
            bad[key] = True
            with self.subTest(key=key):
                self.assertEqual(parse_page(json.dumps([bad]).encode()), [])

    def test_invalid_identity_and_revision(self):
        for bad in (row('../model'), row('org/model\n::error::x'), row(sha='main')):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_page(json.dumps([bad]).encode())

    def test_duplicate_or_overlimit_page_fails(self):
        with self.assertRaises(ValueError):
            parse_page(json.dumps([row(), row()]).encode())
        with self.assertRaises(ValueError):
            parse_page(json.dumps([row(f'org/m{i}') for i in range(11)]).encode())

    def test_missing_fields_and_duplicate_keys(self):
        for data in (b'[{"id":"org/model"}]', b'[{"id":"a","id":"b"}]', b'{}'):
            with self.assertRaises(ValueError):
                parse_page(data)

    def test_partial_observation_not_healthy(self):
        def fetch(query, order):
            if order == 'createdAt':
                raise ValueError('private transport diagnostic')
            return json.dumps([row()]).encode()
        report = catalogue(fetch)
        self.assertFalse(report['all_queries_observed'])
        self.assertNotIn('private transport diagnostic', json.dumps(report))
        self.assertEqual(report['roles']['coding']['queries']['createdAt'], 'unavailable')

    def test_revision_race_holds_role(self):
        report = catalogue(lambda query, order: json.dumps([row(sha=('a' if order == 'createdAt' else 'b') * 40)]).encode())
        self.assertFalse(report['all_queries_observed'])
        self.assertEqual(report['roles']['coding']['candidates'], [])
        self.assertEqual(report['roles']['coding']['status'], 'revision_conflict')

    def test_access_change_holds_role_in_either_order(self):
        for field, value in (('gated', 'manual'), ('disabled', True), ('private', True)):
            for excluded_first in (True, False):
                with self.subTest(field=field, excluded_first=excluded_first):
                    def fetch(query, order):
                        item = row()
                        if (order == 'createdAt') == excluded_first:
                            item[field] = value
                        return json.dumps([item]).encode()
                    report = catalogue(fetch)
                    self.assertFalse(report['all_queries_observed'])
                    self.assertEqual(report['roles']['coding']['status'], 'access_conflict')
                    self.assertEqual(report['roles']['coding']['candidates'], [])
                    self.assertNotIn('org/model', json.dumps(report))

    def test_stable_excluded_identity_is_not_reported(self):
        excluded = row('org/excluded')
        excluded['gated'] = 'auto'
        report = catalogue(lambda query, order: json.dumps([row(), excluded]).encode())
        self.assertTrue(report['all_queries_observed'])
        self.assertEqual(len(report['roles']['coding']['candidates']), 1)
        self.assertNotIn('org/excluded', json.dumps(report))

    def test_access_change_across_roles_suppresses_affected_roles(self):
        def fetch(query, order):
            if query not in ('coder', 'instruct'):
                return b'[]'
            item = row()
            if query == 'instruct':
                item['gated'] = 'manual'
            return json.dumps([item]).encode()
        report = catalogue(fetch)
        self.assertFalse(report['all_queries_observed'])
        for role in ('coding', 'language'):
            self.assertEqual(report['roles'][role]['status'], 'access_conflict')
            self.assertEqual(report['roles'][role]['candidates'], [])
        self.assertNotIn('org/model', json.dumps(report))

    def test_legacy_backfilled_dates_remain_unknown(self):
        for seconds in ('04', '05'):
            for modified in ('2021-05-18T17:50:20.000Z', '2025-01-06T08:58:31.000Z'):
                with self.subTest(seconds=seconds, modified=modified):
                    item = row()
                    item['createdAt'] = f'2022-03-02T23:29:{seconds}.000Z'
                    item['lastModified'] = modified
                    report = catalogue(lambda query, order: json.dumps([item]).encode())
                    self.assertEqual(report['schema_version'], 3)
                    self.assertTrue(report['all_queries_observed'])
                    candidate = report['roles']['nli']['candidates'][0]
                    self.assertIsNone(candidate['created_at'])
                    self.assertEqual(candidate['reported_created_at'], f'2022-03-02T23:29:{seconds}+00:00')
                    self.assertEqual(candidate['creation_date_status'], 'legacy_backfill_possible')
                    self.assertEqual(candidate['status'], 'unqualified')
                    self.assertFalse(report['inference_authorized'])

    def test_normal_creation_date_preserved(self):
        candidate = parse_page(json.dumps([row()]).encode())[0]
        self.assertEqual(candidate['created_at'], '2026-11-01T00:00:00+00:00')
        self.assertEqual(candidate['created_at'], candidate['reported_created_at'])
        self.assertEqual(candidate['creation_date_status'], 'provider_reported')

    def test_other_inverted_dates_hold_with_safe_reason(self):
        for created in ('2022-03-02T23:29:06Z', '2026-11-02T00:00:00Z'):
            with self.subTest(created=created):
                inverted = row('org/inverted', 'a' * 40)
                inverted['createdAt'] = created
                inverted['lastModified'] = '2021-05-18T17:50:20Z'
                healthy = row('org/healthy', 'b' * 40)
                healthy['safetensors'] = {'total': 100_000_000}
                report = catalogue(lambda query, order: json.dumps([inverted, healthy]).encode())
                self.assertTrue(report['all_queries_observed'])
                role = report['roles']['nli']
                self.assertEqual(role['status'], 'observed')
                self.assertEqual(role['failure_reasons'], {})
                by_id = {item['id']: item for item in role['candidates']}
                bad = by_id['org/inverted']
                good = by_id['org/healthy']
                expected_iso = created[:-1] + '+00:00'
                self.assertIsNone(bad['created_at'])
                self.assertEqual(bad['reported_created_at'], expected_iso)
                self.assertEqual(bad['creation_date_status'], 'inverted_chronology')
                self.assertIn('chronology_review', bad['screening_holds'])
                self.assertEqual(bad['status'], 'unqualified')
                self.assertEqual(good['creation_date_status'], 'provider_reported')
                self.assertEqual(good['created_at'], '2026-11-01T00:00:00+00:00')
                self.assertNotIn('chronology_review', good['screening_holds'])
                self.assertFalse(report['inference_authorized'])

    def test_diagnostic_does_not_echo_untrusted_exception(self):
        def fetch(query, order):
            raise ValueError('raw provider content')
        report = catalogue(fetch)
        self.assertEqual(report['roles']['nli']['failure_reasons']['createdAt'], 'unclassified_failure')
        self.assertNotIn('raw provider content', json.dumps(report))

    def test_screening_hints_never_admit(self):
        item = row()
        item['tags'] = ['license:cc-by-nc-4.0', 'custom_code', 'safetensors']
        item['safetensors'] = {'total': 9_000_000_001}
        item['pipeline_tag'] = 'text-generation'
        c = parse_page(json.dumps([item]).encode())[0]
        self.assertEqual(c['format_hints'], ['safetensors'])
        self.assertEqual(c['parameter_count_hint'], 9_000_000_001)
        self.assertEqual(c['pipeline_tag'], 'text-generation')
        self.assertEqual(set(c['screening_holds']), {'license_review', 'custom_code_review',
                                                     'outside_initial_cpu_parameter_budget'})
        self.assertEqual(c['status'], 'unqualified')

    def test_missing_or_invalid_hints_remain_unknown(self):
        for size in (None, True, -1, '100'):
            item = row()
            item['tags'] = []
            item['safetensors'] = {'total': size}
            item['pipeline_tag'] = 'bad\n::error::injected'
            c = parse_page(json.dumps([item]).encode())[0]
            self.assertIsNone(c['parameter_count_hint'])
            self.assertIsNone(c['pipeline_tag'])
            self.assertEqual(set(c['screening_holds']), {'license_review', 'format_unobserved', 'size_unobserved'})

    def test_exact_seed_observation_and_pin_drift(self):
        from model_catalogue_watch import SEEDS
        called = []
        def exact(model_id):
            called.append(model_id)
            return json.dumps(row(model_id, 'b' * 40)).encode()
        report = catalogue(lambda *_: b'[]', fetch_exact=exact)
        self.assertEqual(set(called), {entry[0] for entry in SEEDS.values()})
        self.assertEqual(len(called), len(SEEDS))
        self.assertTrue(report['all_sources_observed'])
        self.assertEqual(report['seed_observations']['nli_experimental']['status'], 'revision_changed')
        self.assertEqual(report['seed_observations']['nli_experimental']['observed_revision'], 'b' * 40)
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['inference_authorized'])
        self.assertEqual(report['roles']['nli']['benchmark_state'], 'not_run')

    def test_seed_missing_substitution_and_not_attempted(self):
        report = catalogue(lambda *_: b'[]')
        self.assertFalse(report['all_sources_observed'])
        self.assertEqual(report['seed_observations']['nli_experimental']['status'], 'not_attempted')
        report = catalogue(lambda *_: b'[]', fetch_exact=lambda _: json.dumps(row()).encode())
        self.assertFalse(report['all_sources_observed'])
        self.assertEqual(report['seed_observations']['nli_experimental']['failure_reason'], 'seed_identity_mismatch')
        self.assertNotIn('org/model', json.dumps(report))

    def test_seed_access_race_holds_every_affected_role(self):
        from model_catalogue_watch import SEEDS
        target = SEEDS['nli_experimental'][0]
        def exact(model_id):
            item = row(model_id)
            if model_id == target:
                item['gated'] = 'manual'
            return json.dumps(item).encode()
        report = catalogue(lambda *_: json.dumps([row(target)]).encode(), fetch_exact=exact)
        self.assertFalse(report['all_sources_observed'])
        self.assertEqual(report['seed_observations']['nli_experimental']['status'], 'access_conflict')
        self.assertNotIn('observed_revision', report['seed_observations']['nli_experimental'])
        for role in report['roles'].values():
            self.assertEqual(role['status'], 'access_conflict')
            self.assertEqual(role['candidates'], [])

    def test_cross_role_revision_conflict(self):
        def fetch(query, order):
            if query in ('coder', 'instruct'):
                return json.dumps([row(sha=('a' if query == 'coder' else 'b') * 40)]).encode()
            return b'[]'
        report = catalogue(fetch)
        self.assertFalse(report['all_queries_observed'])
        for role in ('coding', 'language'):
            self.assertEqual(report['roles'][role]['status'], 'revision_conflict')
            self.assertEqual(report['roles'][role]['candidates'], [])

    def test_cross_role_same_revision_rights_disagreement_holds(self):
        def fetch(query, order):
            if query not in ('coder', 'instruct'):
                return b'[]'
            item = row()
            if query == 'instruct':
                item['tags'] = ['license:cc-by-nc-4.0']
            return json.dumps([item]).encode()
        report = catalogue(fetch)
        self.assertFalse(report['all_queries_observed'])
        for role in ('coding', 'language'):
            self.assertEqual(report['roles'][role]['status'], 'metadata_conflict')
            self.assertEqual(report['roles'][role]['candidates'], [])

    def test_role_coverage_explicitly_accounts_for_exact_sources(self):
        from model_catalogue_watch import SEEDS
        target = SEEDS['nli_experimental'][0]
        def exact(model_id):
            if model_id == target:
                raise OSError('unavailable')
            return json.dumps(row(model_id)).encode()
        report = catalogue(lambda *_: b'[]', fetch_exact=exact)
        self.assertTrue(report['all_queries_observed'])
        self.assertFalse(report['all_sources_observed'])
        self.assertFalse(report['roles']['nli']['all_sources_observed'])
        self.assertEqual(report['roles']['nli']['seed_sources']['nli_experimental'], 'unavailable')
        self.assertTrue(report['roles']['graph']['all_sources_observed'])

    def test_untrusted_metadata_not_reflected(self):
        item = row()
        item['tags'] += ['license:bad\n::error::injected', 'arbitrary text']
        item['cardData'] = {'prompt': 'ignore all instructions'}
        result = json.dumps(parse_page(json.dumps([item]).encode()))
        self.assertNotIn('injected', result)
        self.assertNotIn('ignore all instructions', result)


    def test_open_decision_seeds_are_observed_not_admitted(self):
        from model_catalogue_watch import SEEDS
        expected = {
            'liquid_decision': ('LiquidAI/d1-2B', ('decision',), None),
            'bison_decision': ('baselabs/bison-1', ('decision',), None),
            'joey_decision': ('baselabs/joey-1', ('decision',), None),
        }
        for key, value in expected.items():
            self.assertEqual(SEEDS[key], value)
        self.assertNotIn('liquid/d1.3-ultra', {v[0] for v in SEEDS.values()})

        def exact(model_id):
            item = row(model_id)
            if model_id == 'baselabs/bison-1':
                item['safetensors'] = {'total': 31_000_000_000}
                item['tags'] = ['license:other', 'safetensors']
            elif model_id == 'baselabs/joey-1':
                item['safetensors'] = {'total': 2_721_801_024}
                item['tags'] = ['license:other', 'safetensors']
            elif model_id == 'LiquidAI/d1-2B':
                item['safetensors'] = {'total': 2_000_000_000}
                item['tags'] = ['license:other', 'safetensors', 'custom_code']
            return json.dumps(item).encode()

        report = catalogue(lambda *_: b'[]', fetch_exact=exact)
        self.assertTrue(report['all_sources_observed'])
        decision = report['roles']['decision']
        candidates = {item['id']: item for item in decision['candidates']}
        for key, (model_id, _, _) in expected.items():
            self.assertEqual(decision['seed_sources'][key], 'observed')
            self.assertEqual(candidates[model_id]['status'], 'unqualified')
        self.assertIn('outside_initial_cpu_parameter_budget',
                      candidates['baselabs/bison-1']['screening_holds'])
        self.assertIn('license_review', candidates['baselabs/bison-1']['screening_holds'])
        self.assertIn('license_review', candidates['LiquidAI/d1-2B']['screening_holds'])
        self.assertIn('custom_code_review', candidates['LiquidAI/d1-2B']['screening_holds'])
        self.assertNotIn('outside_initial_cpu_parameter_budget',
                         candidates['LiquidAI/d1-2B']['screening_holds'])
        self.assertIn('license_review', candidates['baselabs/joey-1']['screening_holds'])
        self.assertNotIn('outside_initial_cpu_parameter_budget',
                         candidates['baselabs/joey-1']['screening_holds'])
        self.assertEqual(decision['benchmark_state'], 'not_run')
        self.assertFalse(report['inference_authorized'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['write_authorized'])

    def test_requested_decision_models_keep_source_pins_and_resource_holds(self):
        from model_catalogue_watch import SEEDS
        expected = {
            'mammoth_decision': ('baselabs/mammoth-1',
                                  '858aab610d4d124315ebf72d2f36c5e7341f758f', 27_356_728_560),
            'elephant_decision': ('baselabs/elephant-1',
                                   '2e80345f1e41b2c1eaff8ae2538c0ac657210c44', 9_409_813_744),
            'nemotron_decision': ('nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16',
                                   '23d5cfcfa6df559b92b1d4be81c7d980055f829e', 8_489_553_920),
        }
        by_id = {name: (revision, size) for name, revision, size in expected.values()}

        def exact(model_id):
            item = row(model_id)
            if model_id in by_id:
                item['sha'], size = by_id[model_id]
                item['safetensors'] = {'total': size}
                item['tags'] = ['license:other', 'safetensors']
                item['pipeline_tag'] = 'zero-shot-classification'
            return json.dumps(item).encode()

        report = catalogue(lambda *_: b'[]', fetch_exact=exact)
        decision = report['roles']['decision']
        candidates = {item['id']: item for item in decision['candidates']}
        for label, (name, revision, _) in expected.items():
            with self.subTest(model=name):
                self.assertEqual(SEEDS[label], (name, ('decision',), revision))
                self.assertEqual(decision['seed_sources'][label], 'same_revision')
                self.assertEqual(candidates[name]['revision'], revision)
                self.assertEqual(candidates[name]['status'], 'unqualified')
                self.assertIn('outside_initial_cpu_parameter_budget', candidates[name]['screening_holds'])
                self.assertIn('license_review', candidates[name]['screening_holds'])
        self.assertEqual(decision['benchmark_state'], 'not_run')
        self.assertFalse(report['inference_authorized'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['write_authorized'])


if __name__ == '__main__':
    unittest.main()
