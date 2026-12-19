"""A smaller packet or an empty cycle is not a measured improvement."""
import unittest
from copy import deepcopy

import maintenance_capabilities as mc
import maintenance_metrics as metrics
from test_maintenance_rollout import config


def window(producer="a", seconds=90):
    return {"producer": producer*40, "modules": ["docs-ci"], "complete": True,
            "targets": [{"id": 11, "eligible": True, "adopted": True, "held": False, "drift": 0}],
            "jobs": [{"id": ord(producer), "seconds": seconds, "conclusion": "success"}],
            "prs": [{"id": ord(producer), "target": 11, "change": producer*64,
                     "accepted": True, "reverted": False}], "incorrect_closures": 0}


class MetricsTests(unittest.TestCase):
    def test_redacted_counts_failures_duplicates_and_no_division_by_zero(self):
        data = window()
        data["jobs"][0]["conclusion"] = "failure"
        data["targets"][0].update(held=True, drift=1)
        data["prs"][0]["reverted"] = True
        data["prs"].append(dict(data["prs"][0], id=12, reverted=False, accepted=False))
        out = metrics.summarize(data)
        for key in ("eligible", "adopted", "held", "drift", "failed_checks", "duplicate_prs", "reversions"):
            self.assertEqual(out[key], 1)
        self.assertEqual(out["runner_minutes"], 1.5)
        self.assertNotIn("a"*40, str(out))
        self.assertIsNone(out["prs_per_accepted_change"])
        self.assertIsNone(out["minutes_per_accepted_change"])
        for key, value in [("complete", False), ("jobs", data["jobs"]*2), ("incorrect_closures", None)]:
            with self.assertRaises(ValueError):
                metrics.summarize(dict(data, **{key: value}))

    def test_efficiency_cannot_hide_total_spend_or_lost_pilot(self):
        first, second = window(), window("b", 100)
        second["prs"].append(dict(second["prs"][0], id=22, change="f"*64))
        self.assertFalse(metrics.compare(first, second)["measured_improvement"])
        second["jobs"][0]["seconds"] = 90
        self.assertTrue(metrics.compare(first, second)["measured_improvement"])
        self.assertEqual(metrics.summarize(second)["runner_seconds"], 90)
        first["targets"].append(dict(first["targets"][0], id=12, adopted=False))
        second["targets"].append(dict(second["targets"][0], id=12))
        second["targets"][0]["adopted"] = False
        self.assertFalse(metrics.compare(first, second)["measured_improvement"])

    def test_skipped_analysis_and_malformed_samples_do_not_promote(self):
        for conclusion in ("skipped", "cancelled", "failure"):
            data = window("b", 60)
            data["jobs"][0]["conclusion"] = conclusion
            self.assertFalse(metrics.compare(window(), data)["measured_improvement"])
        for updates in ({"modules": ["docs-ci", "docs-ci"]}, {"modules": {"docs-ci": 1}},
                        {"prs": [dict(window()["prs"][0], target=11.0)]}):
            with self.assertRaises(ValueError):
                metrics.summarize(dict(window(), **updates))

    def test_promotion_compares_to_immediate_predecessor(self):
        before, latest = window(), window("c", 80)
        policy = config()
        for pin in ("b", "c"):
            policy["revisions"].append({"commit": pin*40, "pins": {"docs-ci": pin*40}})
        policy["producer"] = "c"*40
        sample = dict(baseline=before, candidate=latest)
        review = {"sample_sha256": mc.digest(sample), "reviewer_id": 33, "author_id": 34,
                  "regression_sha256": "b"*64, "conclusion": "approved"}
        record = dict(promotion=dict(sample=sample, review=review), pilots=[11])
        with self.assertRaises(ValueError):
            metrics.promotion(policy, record)
        sample["baseline"] = window("b", 85)
        review["sample_sha256"] = mc.digest(sample)
        self.assertTrue(metrics.promotion(policy, record)["measured_improvement"])

    def test_improvement_only_on_matched_measured_samples_and_independent_review(self):
        first, second = window(), window("d", 60)
        policy = config()
        policy.update(producer="d"*40)
        policy["revisions"].append({"commit": "d"*40, "pins": {"docs-ci": "d"*40}})
        sample = dict(baseline=first, candidate=second)
        review = {"sample_sha256": mc.digest(sample), "reviewer_id": 33, "author_id": 34,
                  "regression_sha256": "b"*64, "conclusion": "approved"}
        record = dict(promotion=dict(sample=sample, review=review), pilots=[11])
        out = metrics.promotion(policy, record)
        self.assertEqual(out["candidate"]["minutes_per_accepted_change"], 1)
        self.assertFalse(out["write_authorized"])
        for key, value in [("reviewer_id", 34), ("sample_sha256", "c"*64), ("conclusion", "held"),
                           ("regression_sha256", "")]:
            with self.assertRaises(ValueError):
                metrics.promotion(policy, {"pilots": [11], "promotion": dict(sample=sample, review=dict(review, **{key: value}))})
        for key, value in [("jobs", first["jobs"]), ("jobs", []), ("modules", ["coverage"]),
                           ("targets", []), ("incorrect_closures", 1)]:
            bad = deepcopy(record)
            change = bad["promotion"]
            change["sample"]["candidate"][key] = value
            change["review"]["sample_sha256"] = mc.digest(change["sample"])
            with self.assertRaises(ValueError):
                metrics.promotion(policy, bad)
