"""Synthetic regression cases for bounded aggregate interval history."""

import hashlib
import json
import unittest

from inventory_coverage import STATES
import inventory_interval_history as history


START = "2026-12-06T00:00:00Z"
END = "2026-12-06T23:59:59Z"
BOUNDS = [
    (START, "2026-12-06T05:59:59Z"),
    ("2026-12-06T06:00:00Z", "2026-12-06T11:59:59Z"),
    ("2026-12-06T12:00:00Z", "2026-12-06T17:59:59Z"),
    ("2026-12-06T18:00:00Z", END),
]


def observation(slot, *, count=1, state="artifact_available", **changes):
    start, end = BOUNDS[slot]
    states = dict.fromkeys(STATES, 0)
    states[state] = count
    return {"schema_version": 2, "run_listing_scope": "target_workflow",
            "window_start": start, "window_end": end, "provider_runs": None,
            "target_runs": count, "scheduled_runs": count,
            "run_listing_complete": True, "run_listing": {"complete": True},
            "artifact_listing_complete": state != "artifact_unavailable",
            "states": states,
            "all_target_runs_have_available_artifact": bool(count) and state == "artifact_available",
            "historical_attempts_complete": False, "archive_bytes_verified": False,
            "attestation_verified": False, "write_authorized": False} | changes


def failure(slot):
    return {"schema_version": 2, "run_listing_scope": "target_workflow",
            "window_start": BOUNDS[slot][0], "window_end": BOUNDS[slot][1],
            "run_listing_complete": False, "reason": "target_run_budget",
            "write_authorized": False}


def receipt(report):
    raw = json.dumps(report, sort_keys=True).encode()
    return raw, hashlib.sha256(raw).hexdigest()


def plan(reports, **changes):
    return history.assess_intervals(reports, **({"start": START, "end": END} | changes))


class IntervalHistoryTests(unittest.TestCase):
    def test_missing_failed_empty_and_observed_remain_distinct(self):
        result = plan([receipt(observation(0)), receipt(failure(1)),
                       receipt(observation(3, count=0))])
        self.assertEqual([r["status"] for r in result["intervals"]],
                         ["observed", "incomplete", "missing", "empty"])
        self.assertEqual(result["backfill_candidates"], [
            {"start": BOUNDS[1][0], "end": BOUNDS[1][1]},
            {"start": BOUNDS[2][0], "end": BOUNDS[2][1]}])
        self.assertFalse(result["all_intervals_have_consistent_metadata"])
        self.assertFalse(result["all_intervals_have_available_artifacts"])
        self.assertFalse(result["provenance_authenticated"])
        self.assertFalse(result["write_authorized"])

    def test_repeated_identical_bytes_do_not_double_count(self):
        r = receipt(observation(0))
        result = plan([r, r, receipt(observation(1)), receipt(observation(2)),
                       receipt(observation(3))])
        self.assertEqual(result["unique_receipts"], 4)
        self.assertEqual(result["duplicate_receipts"], 1)
        self.assertEqual(result["intervals"][0]["unique_receipts"], 1)
        self.assertTrue(result["all_intervals_have_consistent_metadata"])
        self.assertTrue(result["all_intervals_have_available_artifacts"])

    def test_disagreeing_observations_are_not_silently_replaced(self):
        result = plan([receipt(observation(0)), receipt(observation(0, count=2)),
                       receipt(failure(1)), receipt(observation(1))])
        self.assertEqual([r["status"] for r in result["intervals"]],
                         ["conflict", "conflict", "missing", "missing"])
        self.assertFalse(result["all_intervals_have_consistent_metadata"])

    def test_semantically_equal_distinct_receipts_are_one_interval(self):
        result = plan([receipt(observation(0)), receipt(observation(0, run_listing={
            "complete": True, "requests": 4}))])
        self.assertEqual(result["intervals"][0]["status"], "observed")
        self.assertEqual(result["intervals"][0]["unique_receipts"], 2)

    def test_artifact_hold_is_not_missing_collection_or_qualified_artifact(self):
        result = plan([receipt(observation(0, state="run_failed"))] +
                      [receipt(observation(i)) for i in (1, 2, 3)])
        self.assertEqual(result["intervals"][0]["status"], "artifact_hold")
        self.assertEqual(result["backfill_candidates"], [])
        self.assertTrue(result["all_intervals_have_consistent_metadata"])
        self.assertFalse(result["all_intervals_have_available_artifacts"])
        blocked = plan([receipt(observation(0, state="artifact_unavailable"))])
        self.assertEqual(blocked["intervals"][0]["status"], "incomplete")

    def test_wrong_scope_authority_count_and_window_refused(self):
        for change in ({"schema_version": True}, {"schema_version": 1},
                       {"run_listing_scope": "repository"}, {"provider_runs": 1},
                       {"target_runs": 2}, {"target_runs": True},
                       {"scheduled_runs": 3}, {"write_authorized": True},
                       {"attestation_verified": True}, {"run_listing": {"complete": False}},
                       {"all_target_runs_have_available_artifact": False},
                       {"window_start": "2026-12-06T00:00:01Z"}):
            with self.subTest(change=change), self.assertRaises(history.HistoryError):
                plan([receipt(observation(0, **change))])
        with self.assertRaises(history.HistoryError):
            plan([receipt(failure(0) | {"target_runs": 1})])
        with self.assertRaises(history.HistoryError):
            plan([receipt(observation(3))], end=BOUNDS[2][1])

    def test_input_bounds_and_digest_check(self):
        raw, digest = receipt(observation(0))
        with self.assertRaises(history.HistoryError):
            plan([(raw + b" ", digest)])
        with self.assertRaises(history.HistoryError):
            plan([(raw, "0" * 64)])
        with self.assertRaises(history.HistoryError):
            plan([(raw, digest)] * 113)
        with self.assertRaises(history.HistoryError):
            plan([], start="2026-12-06T00:00:01Z")
        with self.assertRaises(history.HistoryError):
            plan([], end="2026-12-13T23:59:59Z")
        duplicate_json = b'{"schema_version":2,"schema_version":2}'
        with self.assertRaises(history.HistoryError):
            plan([(duplicate_json, hashlib.sha256(duplicate_json).hexdigest())])

    def test_output_is_aggregate_only_and_deterministic(self):
        first = receipt(observation(0, unknown_private_marker="DO_NOT_EMIT"))
        second = receipt(observation(1))
        result = plan([first, second])
        self.assertEqual(result, plan([second, first]))
        self.assertNotIn("DO_NOT_EMIT", repr(result))
        self.assertNotIn(first[1], repr(result))
        self.assertFalse(result["backfill_dispatch_authorized"])
