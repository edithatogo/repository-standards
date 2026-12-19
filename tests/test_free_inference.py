import contextlib
import io
import json
import unittest

from free_inference import free_candidates, route_plan, simulate, Unavailable


def row(model='org/a:free', **changes):
    return dict(id=model, pricing={'prompt': '0', 'completion': '0'},
                context_length=8192, architecture={'input_modalities': ['text'],
                                                    'output_modalities': ['text']}, **{}) | changes


def catalogue(*rows):
    return json.dumps({'data': rows}).encode()


def free_catalogues():
    return {provider: catalogue(row(router), row('org/a:free'))
            for provider, router in [('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free')]}


class FreeInferenceTests(unittest.TestCase):
    def test_discovery_rejects_paid_unknown_and_nonchat(self):
        data = catalogue(row(), row('org/b:free', pricing={'prompt': '0', 'completion': '0.1'}),
                         row('org/c:free', pricing={'prompt': '0'}),
                         row('org/d:free', pricing={'prompt': '0', 'completion': '0', 'request': '1'}),
                         row('org/e:free', architecture={'input_modalities': ['text'], 'output_modalities': ['embeddings']}),
                         row('org/f:free', context_length=128), row('org/g'))
        self.assertEqual(free_candidates(data, 4096), ('org/a:free',))

    def test_duplicate_or_malformed_catalogue_fails_closed(self):
        with self.assertRaisesRegex(ValueError, '^duplicate_model$'):
            free_candidates(catalogue(row(), row()), 4096)
        for data in (b'{"data": [], "data": []}', b'not json', b'\xff'):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, '^invalid_catalogue$'):
                free_candidates(data, 4096)

    def test_new_free_models_discovered_but_only_qualified_selected(self):
        current = free_catalogues()
        current['openrouter'] = catalogue(row('openrouter/free'), row('org/new:free'), row('org/qualified:free'))
        qualified = {'openrouter': ('org/removed:free', 'org/qualified:free')}
        self.assertEqual(route_plan(current, qualified, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free'),
                          ('openrouter', 'org/qualified:free'), ('runner-local', None)))

    def test_sensitive_or_unapproved_scope_skips_hosted(self):
        for scope, allowed in (('private', True), ('public', True), ('synthetic', False)):
            with self.subTest(scope=scope, allowed=allowed):
                self.assertEqual(route_plan({}, {}, scope=scope, trial_allowed=allowed, local_ready=True),
                                 (('runner-local', None),))
        self.assertEqual(route_plan({}, {}, scope='private', trial_allowed=True, local_ready=False), ())

    def test_bad_catalogue_bypasses_affected_router(self):
        current = free_catalogues()
        current['openrouter'] = b'bad'
        self.assertEqual(route_plan(current, {}, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('kilo', 'kilo-auto/free'), ('runner-local', None)))

    def test_repriced_or_missing_router_never_selected(self):
        for price in ({'prompt': '0', 'completion': '1'}, {'prompt': '0'}, {}):
            with self.subTest(price=price):
                current = {'openrouter': catalogue(row('openrouter/free', pricing=price), row())}
                self.assertEqual(route_plan(current, {'openrouter': ('org/a:free',)},
                                            scope='synthetic', trial_allowed=True, local_ready=True),
                                 (('openrouter', 'org/a:free'), ('runner-local', None)))
        self.assertEqual(route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('runner-local', None),))

    def test_transport_failure_and_rejected_proposal_fall_back(self):
        routes = route_plan(free_catalogues(), {}, scope='synthetic', trial_allowed=True, local_ready=True)
        def infer(route):
            if route[0] == 'openrouter':
                raise Unavailable()
            return route[0]
        result, attempts = simulate(routes, infer, lambda proposal: proposal == 'runner-local')
        self.assertEqual(result, 'runner-local')
        self.assertEqual(attempts, (('openrouter', 'unavailable'), ('kilo', 'rejected'), ('runner-local', 'validated')))

    def test_catalogue_probe_reports_candidates_and_virtual_router(self):
        from free_inference import observe_catalogues
        data = {
            'openrouter': catalogue(row('openrouter/free'), row('org/a:free')),
            'kilo': catalogue(row('org/b:free'), row('kilo-auto/free', pricing={'prompt': '0', 'completion': '1'})),
        }
        report = observe_catalogues(data.__getitem__)
        self.assertEqual(report['providers']['openrouter']['free_candidates'], ['org/a:free'])
        self.assertEqual(report['providers']['openrouter']['virtual_router_price_zero'], True)
        self.assertEqual(report['providers']['kilo']['virtual_router_price_zero'], False)
        self.assertFalse(report['all_catalogues_eligible'])
        self.assertFalse(report['inference_authorized'])

    def test_catalogue_probe_preserves_partial_observations(self):
        from free_inference import observe_catalogues
        def fetch(provider):
            if provider == 'openrouter':
                raise Unavailable('do not retain this string')
            return catalogue(row('kilo-auto/free'), row('org/b:free'))
        report = observe_catalogues(fetch)
        self.assertEqual(report['providers']['openrouter'], {'status': 'unavailable'})
        self.assertEqual(report['providers']['kilo']['free_candidates'], ['org/b:free'])
        self.assertFalse(report['all_catalogues_eligible'])

    def test_catalogue_probe_rejects_unknown_metadata(self):
        from free_inference import observe_catalogues
        for payload in (b'not json', b'{"data": [{"id":"x","context_length":NaN}]}'):
            with self.subTest(payload=payload):
                report = observe_catalogues(lambda _: payload)
                self.assertEqual(report['providers']['kilo'], {'status': 'invalid_catalogue'})
                self.assertFalse(report['all_catalogues_eligible'])
        report = observe_catalogues(lambda _: catalogue(row('org/a:free', architecture=None)))
        self.assertEqual(report['providers']['kilo']['free_candidates'], [])
        self.assertIsNone(report['providers']['kilo']['virtual_router_price_zero'])
        self.assertFalse(report['all_catalogues_eligible'])

    def test_catalogue_probe_eligible_is_not_inference_authorization(self):
        from free_inference import observe_catalogues
        data = {provider: catalogue(row(router), row('org/a:free'))
                for provider, router in [('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free')]}
        report = observe_catalogues(data.__getitem__)
        self.assertTrue(report['all_catalogues_eligible'])
        self.assertFalse(report['inference_authorized'])

    def test_observation_exit_does_not_conflate_outage_with_eligibility(self):
        from free_inference import main
        def unavailable(_):
            raise Unavailable()
        for args, expected in (([], 1), (['--observe-only'], 0)):
            with self.subTest(args=args), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(args, fetch=unavailable), expected)
                report = json.loads(out.getvalue())
                self.assertFalse(report['all_catalogues_eligible'])
                self.assertFalse(report['inference_authorized'])
                self.assertEqual(report['providers']['kilo']['status'], 'unavailable')

    def test_no_valid_proposal_is_not_success(self):
        routes = route_plan(free_catalogues(), {}, scope='synthetic', trial_allowed=True, local_ready=False)
        result, attempts = simulate(routes, lambda _: 'bad', lambda _: False)
        self.assertIsNone(result)
        self.assertEqual(attempts, (('openrouter', 'rejected'), ('kilo', 'rejected')))


if __name__ == '__main__':
    unittest.main()
