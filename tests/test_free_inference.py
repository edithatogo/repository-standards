import json
import unittest

from free_inference import free_candidates, route_plan, simulate, Unavailable


def row(model='org/a:free', **changes):
    return dict(id=model, pricing={'prompt': '0', 'completion': '0'},
                context_length=8192, architecture={'input_modalities': ['text'],
                                                    'output_modalities': ['text']}, **{}) | changes


def catalogue(*rows):
    return json.dumps({'data': rows}).encode()


class FreeInferenceTests(unittest.TestCase):
    def test_discovery_rejects_paid_unknown_and_nonchat(self):
        data = catalogue(row(), row('org/b:free', pricing={'prompt': '0', 'completion': '0.1'}),
                         row('org/c:free', pricing={'prompt': '0'}),
                         row('org/d:free', pricing={'prompt': '0', 'completion': '0', 'request': '1'}),
                         row('org/e:free', architecture={'input_modalities': ['text'], 'output_modalities': ['embeddings']}),
                         row('org/f:free', context_length=128), row('org/g'))
        self.assertEqual(free_candidates(data, 4096), ('org/a:free',))

    def test_duplicate_or_malformed_catalogue_fails_closed(self):
        with self.assertRaisesRegex(ValueError, '^duplicate_model

    def test_new_free_models_discovered_but_only_qualified_selected(self):
        current = {'openrouter': catalogue(row('org/new:free'), row('org/qualified:free'))}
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

    def test_bad_catalogue_does_not_prevent_router_or_local_fallback(self):
        self.assertEqual(route_plan({'openrouter': b'bad'}, {}, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free'), ('runner-local', None)))

    def test_transport_failure_and_rejected_proposal_fall_back(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=True)
        def infer(route):
            if route[0] == 'openrouter':
                raise Unavailable()
            return route[0]
        result, attempts = simulate(routes, infer, lambda proposal: proposal == 'runner-local')
        self.assertEqual(result, 'runner-local')
        self.assertEqual(attempts, (('openrouter', 'unavailable'), ('kilo', 'rejected'), ('runner-local', 'validated')))

    def test_no_valid_proposal_is_not_success(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=False)
        result, attempts = simulate(routes, lambda _: 'bad', lambda _: False)
        self.assertIsNone(result)
        self.assertEqual(attempts, (('openrouter', 'rejected'), ('kilo', 'rejected')))


if __name__ == '__main__':
    unittest.main()
):
            free_candidates(catalogue(row(), row()), 4096)
        for data in (b'{"data": [], "data": []}', b'not json', b'\xff'):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, '^invalid_catalogue

    def test_new_free_models_discovered_but_only_qualified_selected(self):
        current = {'openrouter': catalogue(row('org/new:free'), row('org/qualified:free'))}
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

    def test_bad_catalogue_does_not_prevent_router_or_local_fallback(self):
        self.assertEqual(route_plan({'openrouter': b'bad'}, {}, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free'), ('runner-local', None)))

    def test_transport_failure_and_rejected_proposal_fall_back(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=True)
        def infer(route):
            if route[0] == 'openrouter':
                raise Unavailable()
            return route[0]
        result, attempts = simulate(routes, infer, lambda proposal: proposal == 'runner-local')
        self.assertEqual(result, 'runner-local')
        self.assertEqual(attempts, (('openrouter', 'unavailable'), ('kilo', 'rejected'), ('runner-local', 'validated')))

    def test_no_valid_proposal_is_not_success(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=False)
        result, attempts = simulate(routes, lambda _: 'bad', lambda _: False)
        self.assertIsNone(result)
        self.assertEqual(attempts, (('openrouter', 'rejected'), ('kilo', 'rejected')))


if __name__ == '__main__':
    unittest.main()
):
                free_candidates(data, 4096)

    def test_new_free_models_discovered_but_only_qualified_selected(self):
        current = {'openrouter': catalogue(row('org/new:free'), row('org/qualified:free'))}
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

    def test_bad_catalogue_does_not_prevent_router_or_local_fallback(self):
        self.assertEqual(route_plan({'openrouter': b'bad'}, {}, scope='synthetic', trial_allowed=True, local_ready=True),
                         (('openrouter', 'openrouter/free'), ('kilo', 'kilo-auto/free'), ('runner-local', None)))

    def test_transport_failure_and_rejected_proposal_fall_back(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=True)
        def infer(route):
            if route[0] == 'openrouter':
                raise Unavailable()
            return route[0]
        result, attempts = simulate(routes, infer, lambda proposal: proposal == 'runner-local')
        self.assertEqual(result, 'runner-local')
        self.assertEqual(attempts, (('openrouter', 'unavailable'), ('kilo', 'rejected'), ('runner-local', 'validated')))

    def test_no_valid_proposal_is_not_success(self):
        routes = route_plan({}, {}, scope='synthetic', trial_allowed=True, local_ready=False)
        result, attempts = simulate(routes, lambda _: 'bad', lambda _: False)
        self.assertIsNone(result)
        self.assertEqual(attempts, (('openrouter', 'rejected'), ('kilo', 'rejected')))


if __name__ == '__main__':
    unittest.main()
