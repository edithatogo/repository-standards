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
