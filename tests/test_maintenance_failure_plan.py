"""Synthetic dependency-aware failure planning; no network, model or mutation."""

import unittest

from maintenance_failure_plan import PlanError, failure_key, plan_failures

POLICY = 'a' * 64


def row(repo, number, *, event='pull_request', check='b', producer='c',
        failure='d', environment='e', outcome='failed', eligibility='eligible',
        depends_on=(), current=True):
    identity = dict(repository_id=repo, head_repository_id=repo, number=number,
                    head_sha='1' * 40, base_sha=('1' if number is None else '2') * 40,
                    base_ref='main', event=event, check_sha256=check * 64)
    return dict(identity=identity, current=dict(identity) if current else None,
                outcome=outcome, eligibility=eligibility,
                cause=(dict(producer_sha256=producer * 64, failure_sha256=failure * 64,
                            environment_sha256=environment * 64)
                       if outcome == 'failed' else None),
                depends_on=list(depends_on))


def key(item):
    return failure_key(item['identity'], POLICY)


class FailurePlanTests(unittest.TestCase):
    def plan(self, rows, **kw):
        report = plan_failures(rows, policy_digest=POLICY, scope='synthetic', **kw)
        for field in ('evidence_authenticated', 'inference_authorized', 'write_authorized',
                      'merge_authorized', 'repair_verified'):
            self.assertIs(report[field], False)
        return report

    def test_shared_exact_failure_prioritized_over_singleton_and_order_independent(self):
        rows = [row(10, 1, failure='f'), row(20, 1), row(30, 1), row(30, 2)]
        report = self.plan(rows)
        self.assertEqual(report, self.plan(list(reversed(rows))))
        clusters = report['clusters']
        self.assertEqual(len(clusters), 2)
        self.assertEqual(clusters[0]['affected_repositories'], 2)
        self.assertEqual(clusters[0]['affected_targets'], 3)
        self.assertEqual(set(clusters[0]['root_keys']), {key(x) for x in rows[1:]})

    def test_default_branch_and_transitive_dependency_precede_downstream(self):
        root = row(1, None, event='push')
        middle = row(2, 1, depends_on=(key(root),))
        leaf = row(3, 1, depends_on=(key(middle),))
        single = row(4, 1, failure='f')
        result = self.plan([single, leaf, middle, root])
        self.assertEqual(result['clusters'][0]['root_keys'], [key(root)])
        self.assertEqual(result['clusters'][0]['affected_targets'], 3)
        self.assertEqual(result['dispositions'][key(middle)], 'blocked_dependency')
        self.assertEqual(result['dispositions'][key(leaf)], 'blocked_dependency')

    def test_push_pass_does_not_clear_scheduled_failure(self):
        pushed = row(1, None, event='push', outcome='passed')
        scheduled = row(1, None, event='schedule')
        downstream = row(2, 1, depends_on=(key(scheduled),))
        result = self.plan([pushed, scheduled, downstream])
        self.assertNotEqual(key(pushed), key(scheduled))
        self.assertEqual(result['dispositions'][key(pushed)], 'observed_pass')
        self.assertEqual(result['dispositions'][key(scheduled)], 'eligible_root')
        self.assertEqual(result['dispositions'][key(downstream)], 'blocked_dependency')

    def test_current_pass_clears_only_explicit_dependency(self):
        upstream = row(1, None, event='push', outcome='passed')
        dependent = row(2, 1, depends_on=(key(upstream),))
        self.assertEqual(self.plan([upstream, dependent])['clusters'][0]['root_keys'],
                         [key(dependent)])

    def test_stale_missing_unknown_and_held_never_create_work(self):
        stale = row(1, 1)
        stale['current']['base_sha'] = '3' * 40
        missing = row(2, 1, current=False)
        held = row(3, 1, eligibility='held')
        unknown = row(4, 1, outcome='unknown')
        no_cause = row(5, 1)
        no_cause['cause'] = None
        missing_dep = row(6, 1, depends_on=('f' * 64,))
        r = self.plan([stale, missing, held, unknown, no_cause, missing_dep])
        self.assertEqual(r['clusters'], [])
        self.assertEqual(set(r['dispositions'].values()),
                         {'stale_or_missing_current', 'ineligible', 'unknown_outcome',
                          'missing_cause', 'blocked_dependency'})

    def test_cycle_and_dependent_of_cycle_hold(self):
        first, second = row(1, 1), row(2, 1)
        first['depends_on'] = [key(second)]
        second['depends_on'] = [key(first)]
        leaf = row(3, 1, depends_on=(key(first),))
        r = self.plan([first, second, leaf])
        self.assertEqual(r['clusters'], [])
        self.assertEqual(set(r['dispositions'].values()), {'cycle_or_blocked_by_cycle'})

    def test_replay_deduplicated_and_contradiction_rejected(self):
        item = row(1, 1)
        self.assertEqual(self.plan([item, item]), self.plan([item]))
        with self.assertRaises(PlanError):
            self.plan([item, dict(item, eligibility='held')])

    def test_different_immutable_producer_or_environment_not_clustered(self):
        rows = [row(1, 1), row(2, 1, producer='f'), row(3, 1, environment='f')]
        self.assertEqual(len(self.plan(rows)['clusters']), 3)

    def test_target_count_not_inflated_by_multiple_checks(self):
        rows = [row(1, 1), row(1, 1, check='f'), row(2, 1)]
        result = self.plan(rows)
        self.assertEqual(result['clusters'][0]['affected_targets'], 2)
        self.assertEqual(result['clusters'][1]['affected_targets'], 1)

    def test_invalid_fixture_and_live_scope_rejected(self):
        with self.assertRaises(PlanError):
            plan_failures([], policy_digest=POLICY, scope='live')
        invalid = row(1, 1)
        invalid['identity']['number'] = True
        with self.assertRaises(PlanError):
            self.plan([invalid])
        invalid = row(1, 1)
        invalid['identity']['head_sha'] = 'x' * 40
        with self.assertRaises(PlanError):
            self.plan([invalid])
        with self.assertRaises(PlanError):
            self.plan([row(1, 1)] * 257)

    def test_conflicting_current_revisions_for_one_pr_rejected(self):
        a, b = row(1, 1), row(1, 1, check='f')
        b['identity']['head_sha'] = '3' * 40
        b['current']['head_sha'] = '3' * 40
        with self.assertRaises(PlanError):
            self.plan([a, b])

    def test_held_or_stale_upstream_cannot_clear_dependency(self):
        upstream = row(1, None, event='push', outcome='passed', current=False)
        dependent = row(2, 1, depends_on=(key(upstream),))
        self.assertEqual(self.plan([upstream, dependent])['clusters'], [])
        upstream['current'] = dict(upstream['identity'])
        upstream['eligibility'] = 'held'
        self.assertEqual(self.plan([upstream, dependent])['clusters'], [])

    def test_fork_and_unrelated_current_target_are_not_eligible(self):
        fork = row(1, 1)
        fork['identity']['head_repository_id'] = 9
        fork['current'] = dict(fork['identity'])
        unrelated = row(2, 1)
        unrelated['current']['number'] = 2
        r = self.plan([fork, unrelated])
        self.assertEqual(r['clusters'], [])
        self.assertEqual(set(r['dispositions'].values()),
                         {'ineligible', 'stale_or_missing_current'})

    def test_fanout_traverses_blocked_passing_intermediate(self):
        root = row(1, 1)
        middle = row(2, 1, outcome='passed', depends_on=(key(root),))
        leaf = row(3, 1, depends_on=(key(middle),))
        independent = row(4, 1, failure='f')
        result = self.plan([independent, leaf, middle, root])
        self.assertEqual(result['clusters'][0]['root_keys'], [key(root)])
        self.assertEqual(result['clusters'][0]['affected_keys'], sorted([key(root), key(leaf)]))
        self.assertEqual(result['clusters'][0]['affected_repositories'], 2)
        self.assertEqual(result['dispositions'][key(middle)], 'blocked_dependency')
        self.assertEqual(result['dispositions'][key(leaf)], 'blocked_dependency')

    def test_fanout_stops_at_ineligible_or_unknown_intermediate(self):
        for override in ({'eligibility': 'held'}, {'current': None}, {'outcome': 'unknown'}):
            with self.subTest(override=override):
                root = row(1, 1)
                middle = row(2, 1, outcome='passed', depends_on=(key(root),))
                middle.update(override)
                leaf = row(3, 1, depends_on=(key(middle),))
                result = self.plan([leaf, middle, root])
                self.assertEqual(result['clusters'][0]['affected_keys'], [key(root)])
                self.assertEqual(result['dispositions'][key(leaf)], 'blocked_dependency')


if __name__ == '__main__':
    unittest.main()
