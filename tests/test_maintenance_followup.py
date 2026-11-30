import unittest

from maintenance_followup import FollowupError, summarize


START = '2026-01-01T00:00:00Z'
DUE = '2026-01-08T00:00:00Z'
END = '2026-01-10T00:00:00Z'


def attempt(digest='a'):
    return {'decision_sha256': digest * 64, 'decided_at': START, 'decision_actor': 'agent'}


def event(label='no_adverse_observed', through=DUE, received=DUE, **changes):
    return dict({'event_id': 'e1', 'attempt_id': 'a1', 'decision_sha256': 'a' * 64,
                 'observer': 'assessor', 'evidence_sha256': 'b' * 64,
                 'observed_through': through, 'received_at': received, 'label': label}, **changes)


def report(events=(), cutoff=END, **kw):
    return summarize({'a1': attempt()}, list(events), as_of=cutoff, followup_days=7, **kw)


class MaintenanceFollowupTests(unittest.TestCase):
    def test_no_evidence_before_and_after_deadline(self):
        self.assertEqual(report(cutoff=START)['counts']['pending'], 1)
        result = report()
        self.assertEqual(result['counts']['overdue_missing'], 1)
        self.assertIsNone(result['adverse_fraction_among_known']['rate'])

    def test_early_negative_not_a_mature_outcome(self):
        self.assertEqual(report([event(through=START, received=START)])['counts']['overdue_missing'], 1)

    def test_mature_negative_is_observed_not_certified_safe(self):
        result = report([event()])
        self.assertEqual(result['counts']['mature_no_adverse_observed'], 1)
        self.assertEqual(result['adverse_fraction_among_known'], {'numerator': 0, 'denominator': 1, 'rate': 0.0})
        self.assertFalse(result['input_provenance_verified'])
        self.assertFalse(result['independence_verified'])
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])

    def test_adverse_evidence_is_sticky_even_before_due(self):
        harm = event('adverse', START, START)
        later = event(event_id='e2', evidence_sha256='c' * 64)
        self.assertEqual(report([harm], cutoff=START)['counts']['adverse_observed'], 1)
        self.assertEqual(report([later, harm])['counts']['adverse_observed'], 1)

    def test_delayed_receipt_cannot_leak_into_past_report(self):
        late = event(received=END)
        self.assertEqual(report([late], cutoff=DUE)['counts']['overdue_missing'], 1)
        self.assertEqual(report([late])['counts']['mature_no_adverse_observed'], 1)

    def test_later_unknown_supersedes_negative_but_not_adverse(self):
        unknown = event('unknown', END, END, event_id='e2', evidence_sha256='c' * 64)
        self.assertEqual(report([event(), unknown])['counts']['mature_unknown'], 1)
        self.assertEqual(report([event('adverse'), unknown])['counts']['adverse_observed'], 1)

    def test_conflicting_same_time_nonadverse_labels_are_unknown(self):
        unknown = event('unknown', event_id='e2', evidence_sha256='c' * 64)
        self.assertEqual(report([event(), unknown])['counts']['mature_unknown'], 1)
        self.assertEqual(report([unknown, event()])['counts']['mature_unknown'], 1)

    def test_exact_replay_idempotent_and_conflicting_replay_refused(self):
        self.assertEqual(report([event()]), report([event(), event()]))
        with self.assertRaises(FollowupError):
            report([event(), event('adverse')])

    def test_wrong_decision_or_self_assessment_refused(self):
        for bad in [event(decision_sha256='c' * 64), event(observer='agent'),
                    event(attempt_id='unassigned'), event(evidence_sha256='')]:
            with self.subTest(bad=bad), self.assertRaises(FollowupError):
                report([bad])

    def test_impossible_chronology_and_extra_private_fields_refused(self):
        for bad in [event(through=END, received=DUE), event(through='2025-12-31T00:00:00Z'),
                    event(through='2026-01-08T00:00:00+00:00'), event(raw_log='private')]:
            with self.subTest(bad=bad), self.assertRaises(FollowupError):
                report([bad])

    def test_frozen_denominator_and_no_private_ids_in_report(self):
        attempts = {'a1': attempt(), 'a2': attempt('d'), 'a3': attempt('e')}
        result = summarize(attempts, [event(), event('adverse', event_id='e2', attempt_id='a2', decision_sha256='d' * 64, evidence_sha256='c' * 64)],
                           as_of=END, followup_days=7)
        self.assertEqual(sum(result['counts'].values()), 3)
        self.assertEqual(result['adverse_fraction_among_known']['denominator'], 2)
        self.assertEqual(result['known_outcome_coverage']['denominator'], 3)
        self.assertNotIn('a1', repr(result))
        self.assertNotIn('assessor', repr(result))

    def test_live_scope_future_cohort_and_bad_window_refused(self):
        with self.assertRaises(FollowupError):
            report(scope='live')
        with self.assertRaises(FollowupError):
            summarize({'a1': attempt()}, [], as_of='2025-12-31T00:00:00Z', followup_days=7)
        for days in [True, 0, 91]:
            with self.assertRaises(FollowupError):
                summarize({'a1': attempt()}, [], as_of=END, followup_days=days)

    def test_one_receipt_cannot_be_relabelled_as_multiple_attempts_or_events(self):
        with self.assertRaises(FollowupError):
            summarize({'a1': attempt(), 'a2': attempt()}, [], as_of=END, followup_days=7)
        with self.assertRaises(FollowupError):
            report([event(), event(event_id='e2')])
