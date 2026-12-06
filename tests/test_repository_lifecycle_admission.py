"""Synthetic advisory lifecycle qualification; no provider or writer."""
from datetime import datetime, timezone, timedelta
import unittest

from repository_lifecycle_admission import assess

NOW = datetime(2026, 12, 6, 8, tzinfo=timezone.utc)


def observation(**changes):
    return dict(repository_id=101, fork=False, visibility='private',
                archived=False, disabled=False, observed_at=NOW, upstream_id=None) | changes


def decision(**changes):
    return dict(repository_id=101, disposition='reference_only',
                origin='fork', upstream_id=202, expected_fork=False,
                expected_visibility='private', review_after=NOW + timedelta(days=30),
                evidence='synthetic-receipt', owner_approved=True) | changes


class RepositoryLifecycleAdmissionTests(unittest.TestCase):
    def check(self, live, approved, expected):
        result = assess(live, approved, now=NOW)
        self.assertEqual(result.disposition, expected)
        self.assertFalse(result.write_authorized)
        self.assertFalse(result.model_authorized)
        self.assertFalse(result.security_exemption)

    def test_detached_reference_is_not_active(self):
        self.check(observation(), decision(), 'restrict')

    def test_nonfork_flag_without_approval_holds(self):
        self.check(observation(), None, 'hold')

    def test_active_development_fork_remains_candidate(self):
        self.check(observation(fork=True, visibility='public', upstream_id=202),
                   decision(disposition='active_development_fork', expected_fork=True,
                            expected_visibility='public'), 'eligible_for_review')

    def test_active_owned_product_remains_candidate(self):
        self.check(observation(), decision(disposition='active_owned_product',
                   origin='owned', upstream_id=None), 'eligible_for_review')

    def test_retirement_candidate_and_retired_hold(self):
        for status in ('retirement_candidate', 'retired'):
            with self.subTest(status=status):
                self.check(observation(), decision(disposition=status), 'restrict')

    def test_missing_or_stale_evidence_holds(self):
        for live, approved in (
            (observation(observed_at=NOW - timedelta(days=2)), decision()),
            (observation(observed_at=NOW + timedelta(seconds=1)), decision()),
            (observation(), decision(review_after=NOW)),
            (observation(), decision(owner_approved=False)),
            (observation(), decision(evidence='')),
            (observation(), decision(disposition='unknown')),
        ):
            with self.subTest(live=live, approved=approved):
                self.check(live, approved, 'hold')

    def test_conflicting_identity_or_lineage_holds(self):
        for live, approved in (
            (observation(repository_id=102), decision()),
            (observation(fork=True), decision()),
            (observation(visibility='public'), decision()),
            (observation(), decision(upstream_id=None)),
            (observation(), decision(disposition='active_owned_product')),
            (observation(), decision(disposition='active_development_fork')),
            (observation(fork=True, upstream_id=303), decision(expected_fork=True)),
            (observation(upstream_id=202), decision()),
        ):
            with self.subTest(live=live, approved=approved):
                self.check(live, approved, 'hold')

    def test_missing_upstream_field_is_not_explicit_null(self):
        live = observation()
        del live['upstream_id']
        self.check(live, decision(), 'hold')
        owned = decision(disposition='active_owned_product', origin='owned', upstream_id=None)
        self.check(live, owned, 'hold')
        del owned['upstream_id']
        self.check(observation(), owned, 'hold')

    def test_unavailable_or_malformed_observation_holds(self):
        for live in (None, observation(archived=True), observation(disabled=True),
                     observation(fork='false'), observation(repository_id=True),
                     observation(observed_at='today'), observation(visibility=None)):
            with self.subTest(live=live):
                self.check(live, decision(), 'hold')


if __name__ == '__main__':
    unittest.main()
