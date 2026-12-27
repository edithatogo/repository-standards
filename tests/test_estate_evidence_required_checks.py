"""Current CI results must cover the observed public branch requirements."""
from __future__ import annotations

import unittest

import estate_evidence as e
import test_estate_evidence as cases


def check(number=101, name='build', app=11, **updates):
    return dict({'id': number, 'name': name, 'app': {'id': app}, 'head_sha': cases.SHA,
                 'status': 'completed', 'completed_at': '2026-11-14T03:00:00Z',
                 'conclusion': 'success'}, **updates)


def status(number=70, name='build', **updates):
    return dict({'id': number, 'context': name, 'state': 'success',
                 'updated_at': '2026-11-14T02:00:00Z'}, **updates)


def enforced(*checks):
    return e.Reply(200, [{'type': 'required_status_checks', 'parameters': {
        'required_status_checks': [{'context': name, 'integration_id': app} for name, app in checks]}}])


def classic(*checks):
    return e.Reply(200, {'required_status_checks': {
        'contexts': [name for name, _ in checks],
        'checks': [{'context': name, 'app_id': app} for name, app in checks]}})


def summary(**updates):
    return e.Reply(200, dict({'name': 'stable/v1', 'commit': {'sha': cases.SHA},
                              'protected': False, 'protection': {}}, **updates))


class CurrentChecks(unittest.TestCase):
    def collect(self, checks=None, statuses=(), *, protection=None, overview=None, effective=None,
                private=False, final=cases.SHA):
        checks = [check()] if checks is None else checks
        branch = '/repos/owner/example/branches/stable%2Fv1'
        rules = '/repos/owner/example/rules/branches/stable%2Fv1'
        replies = [
            e.Reply(200, {'object': {'sha': cases.SHA}}),
            e.Reply(200, [{'id': 3, 'enforcement': 'active'}]),
            protection or e.Reply(403, None),
            e.Reply(200, {'total_count': len(checks), 'check_runs': checks}),
            e.Reply(200, list(statuses)),
            e.Reply(200, {'total_count': 0, 'workflows': []}),
            e.Reply(200, {'object': {'sha': final}}),
        ]

        class API(cases.FakeAPI):
            def get(self, path):
                if path == branch:
                    self.paths.append(path)
                    return overview or summary()
                if path.split('?')[0] == rules:
                    self.paths.append(path)
                    return effective or e.Reply(200, [])
                return super().get(path)

        api = API(replies)
        repo = cases.repository(default_branch='stable/v1', private=private)
        row = e.collect_repo(api, repo, {'exceptions': []}, cases.NOW)
        self.assertEqual(api.replies, [])
        self.assertEqual(api.paths[0], api.paths[-1])
        self.assertEqual(row['observations']['enforcement']['state'], 'unknown')
        self.paths = api.paths
        self.observation = row['observations']['current_ci']
        return self.observation['state']

    def test_mixed_latest_suites_preserve_failure_in_either_order(self):
        red = check(99, conclusion='failure')
        for children in ([red, check()], [check(), red]):
            with self.subTest(children=children):
                self.assertEqual(self.collect(children), 'fail')
                evidence = self.observation['details']['observations']
                self.assertEqual({r['run_id'] for r in evidence}, {99, 101})

    def test_same_named_nonterminal_result_cannot_disappear(self):
        for incomplete in (check(90, status='queued'), check(90, conclusion='neutral'),
                           check(90, conclusion='cancelled'), check(90, conclusion='skipped')):
            with self.subTest(incomplete=incomplete):
                self.assertEqual(self.collect([incomplete, check()]), 'unknown')

    def test_latest_commit_status_replaces_earlier_status(self):
        for states in ([status(12, state='failure'), status(13)],
                       [status(13), status(12, state='failure')]):
            self.assertEqual(self.collect([], states, effective=enforced(('build', None))), 'pass')
        self.assertEqual(self.collect([], [status(), status(71, state='pending')]), 'unknown')

    def test_status_history_prefers_newer_time_to_larger_id(self):
        red = status(90, state='failure', updated_at='2026-11-14T03:00:00Z')
        green = status(91)
        for items in ([red, green], [green, red]):
            self.assertEqual(self.collect([], items), 'fail')
        newer = dict(green, id=80, updated_at='2026-11-14T03:30:00Z')
        self.assertEqual(self.collect([], [newer, red]), 'pass')
        unreadable = dict(red, updated_at=None)
        self.assertEqual(self.collect([], [unreadable, green]), 'unknown')

    def test_completed_check_needs_a_completion_timestamp(self):
        self.assertEqual(self.collect([check(completed_at=None, started_at='2026-11-14T02:00:00Z')]),
                         'unknown')

    def test_partial_classic_binding_is_not_an_unrestricted_requirement(self):
        rows = [{'context': 'lint', 'app_id': 11}]
        checks = [check(), check(102, name='lint')]
        objects = [({'contexts': ['build', 'lint'], 'checks': rows}, 'unknown'),
                   ({'contexts': [], 'checks': rows}, 'unknown'),
                   ({'contexts': ['build', 'lint']}, 'pass'),
                   ({'checks': rows}, 'pass')]
        for cfg, expected in objects:
            with self.subTest(cfg=cfg):
                self.assertEqual(self.collect(checks, protection=e.Reply(200, {
                    'required_status_checks': cfg})), expected)

    def test_required_app_is_not_satisfied_by_another_app_or_status(self):
        for inputs in (dict(protection=classic(('build', 45))), dict(effective=enforced(('build', 45)))):
            with self.subTest(inputs=inputs):
                self.assertEqual(self.collect(**inputs), 'unknown')
                self.assertEqual(self.collect([], [status()], **inputs), 'unknown')
                self.assertEqual(self.collect([check(app=45)], **inputs), 'pass')

    def test_requirements_from_both_sources_apply(self):
        policy = dict(protection=classic(('build', 11)), effective=enforced(('verify', 19)))
        self.assertEqual(self.collect(**policy), 'unknown')
        self.assertEqual(self.collect([check(name='verify', app=19)], **policy), 'unknown')
        self.assertEqual(self.collect([check(), check(102, 'verify', 19)], **policy), 'pass')
        self.assertFalse(any(p.endswith('/branches/stable%2Fv1') and '/rules/' not in p
                             for p in self.paths))

    def test_multiple_required_producers_cannot_erase_each_other(self):
        policy = dict(protection=classic(('build', 11)), effective=enforced(('build', 19)))
        self.assertEqual(self.collect(**policy), 'unknown')
        self.assertEqual(self.collect([check(), check(102, app=19)], **policy), 'pass')

    def test_ambiguous_required_check_stays_unconfirmed(self):
        self.assertEqual(self.collect([check(), check(104)], effective=enforced(('build', 11))), 'unknown')
        self.assertEqual(self.collect([check(), check(104)], effective=enforced(('build', None))), 'unknown')

    def test_classic_branch_summary_is_bound_to_exact_head(self):
        v = summary(protected=True, protection=classic(('deploy', 11)).value)
        self.assertEqual(self.collect(overview=v), 'unknown')
        self.assertEqual(self.collect([check(name='deploy')], overview=v), 'pass')
        self.assertEqual(sum('/rules/branches/stable%2Fv1' in p for p in self.paths), 1)
        self.assertTrue(any(p.endswith('/example/branches/stable%2Fv1') for p in self.paths))

    def test_malformed_or_inaccessible_summary_cannot_pass(self):
        for invalid in (summary(name='elsewhere'), summary(commit={'sha': cases.OTHER}),
                        summary(protection=[]), e.Reply(403, None), e.Reply(200, {})):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.collect(overview=invalid), 'unknown')

    def test_incomplete_or_inaccessible_effective_rules_cannot_pass(self):
        for reply in (e.Reply(403, None), e.Reply(200, [], more=True), e.Reply(200, {}),
                      e.Reply(200, [None]), e.Reply(200, [{}]), e.Reply(200, [], reason='api_errors'),
                      e.Reply(200, [{'type': 'deletion'}] * 100),
                      e.Reply(200, [{'type': 'required_status_checks'}])):
            with self.subTest(reply=reply):
                self.assertEqual(self.collect(effective=reply), 'unknown')

    def test_observed_failure_survives_missing_rules(self):
        self.assertEqual(self.collect([check(conclusion='failure')], effective=e.Reply(403, None)), 'fail')

    def test_malformed_policy_cannot_remove_required_checks(self):
        for obj in ('unexpected', {}, {'contexts': 'build'}, {'checks': {}},
                    {'checks': [{'context': 'build', 'integration_id': 44}]},
                    {'checks': [{'app_id': 3}]}, {'contexts': ['']}, {'checks': [None]}):
            with self.subTest(obj=obj):
                self.assertEqual(self.collect(protection=e.Reply(200, {'required_status_checks': obj})),
                                 'unknown')
        for invalid in (-2, True, '11', 0):
            self.assertEqual(self.collect(effective=enforced(('build', invalid))), 'unknown')

    def test_malformed_classic_or_ruleset_shape_is_inconclusive(self):
        for item in (e.Reply(200, {}), e.Reply(200, {'message': 'no data'}),
                     e.Reply(200, classic(('build', 11)).value, more=True)):
            self.assertEqual(self.collect(protection=item), 'unknown')
        for brief in (summary(protected=None), summary(protected=True), summary(errors=['invalid']),
                      e.Reply(200, summary().value, more=True)):
            self.assertEqual(self.collect(overview=brief), 'unknown')
        effective = enforced(('build', 55))
        field = effective.value[0]['parameters']['required_status_checks'][0]
        field['app_id'] = field.pop('integration_id')
        self.assertEqual(self.collect(effective=effective), 'unknown')
        self.assertEqual(self.collect(protection=e.Reply(200, {'enforce_admins': {'enabled': True}})), 'pass')

    def test_rate_limited_protection_does_not_trigger_a_fallback(self):
        self.assertEqual(self.collect(protection=e.Reply(403, None, reason='rate_limited')), 'unknown')
        self.assertFalse(any('/rules/branches/' in p or p.endswith('/branches/stable%2Fv1')
                             for p in self.paths))

    def test_invalid_result_types_remain_unknown_and_do_not_mask_real_failure(self):
        for item in (check(conclusion=[]), check(status={}), check(name='\t')):
            self.assertEqual(self.collect([item]), 'unknown')
            self.assertEqual(self.collect([item, check(100, conclusion='failure')]), 'fail')
        for item in (status(state=[]), status(head_sha=cases.OTHER), status(state={'value': 'success'})):
            self.assertEqual(self.collect([], [item]), 'unknown')
            self.assertEqual(self.collect([check(conclusion='failure')], [item]), 'fail')

    def test_stale_or_extra_result_does_not_confirm_required_source(self):
        policy = {'effective': enforced(('build', 11))}
        self.assertEqual(self.collect([check(), check(102, app=19)], **policy), 'unknown')
        self.assertEqual(self.collect([check()], [status()], **policy), 'unknown')
        stale = check(99, name='additional', completed_at='2026-10-01T00:00:00Z')
        self.assertEqual(self.collect([stale, check()], **policy), 'stale')
        self.assertEqual(self.collect([stale, check(conclusion='failure')], **policy), 'fail')

    def test_same_inputs_in_different_order_produce_identical_evidence(self):
        a, b = check(91, name='first'), check(90, name='second')
        c, d = status(12, name='third'), status(7, name='fourth')
        self.assertEqual(self.collect([a, b], [c, d]), 'pass')
        observed = self.observation
        self.assertEqual(self.collect([b, a], [d, c]), 'pass')
        self.assertEqual(self.observation, observed)

    def test_unavailable_context_names_are_not_repeated_in_snapshot(self):
        source = tuple((f'absent-{index}', 8) for index in range(40))
        self.assertEqual(self.collect(effective=enforced(*source)), 'unknown')
        self.assertNotIn('absent-', str(self.observation))
        self.assertEqual(len(self.observation['details']['observations']), 2)

    def test_partial_collection_cannot_prove_success(self):
        self.assertEqual(self.collect([check(), check()]), 'unknown')
        self.assertEqual(self.collect([], [status(), status()]), 'unknown')
        self.assertEqual(self.collect([check(number=True)]), 'unknown')
        self.assertEqual(self.collect([], [status(number=0)]), 'unknown')

    def test_any_producer_and_unrelated_rules(self):
        self.assertEqual(self.collect(protection=classic(('build', -1)),
                                      effective=e.Reply(200, [{'type': 'deletion'}])), 'pass')
        self.assertEqual(self.collect([], [status()], effective=enforced(('build', None))), 'pass')

    def test_mismatched_commit_or_missing_app_is_not_evidence(self):
        self.assertEqual(self.collect([check(head_sha=cases.OTHER)]), 'unknown')
        self.assertEqual(self.collect([], [status(sha=cases.OTHER)]), 'unknown')
        self.assertEqual(self.collect([check(app=True)]), 'unknown')
        self.assertEqual(self.collect([check(app=None)]), 'unknown')

    def test_nonpublic_input_never_gets_new_metadata_requests(self):
        self.collect(private=True)
        self.assertFalse(any('/rules/branches/' in p or p.endswith('/branches/stable%2Fv1')
                             for p in self.paths))

    def test_head_change_revokes_observed_success(self):
        self.assertEqual(self.collect(final=cases.OTHER), 'unknown')
        self.assertEqual(self.observation['reason'], 'head_changed_or_unreadable')


if __name__ == '__main__':
    unittest.main()
